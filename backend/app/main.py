"""Tender Copilot backend: a JSON API. The web pages live in the separate frontend folder.

Run from the backend folder:
    uvicorn app.main:app --reload          (API on http://127.0.0.1:8000)

Endpoints:
    GET  /api/health
    GET  /api/tenders                      your saved tenders
    POST /api/tenders                      upload a PDF (and optionally a rates CSV)
                                           same file name as an earlier tender: it is overwritten
                                           different file name: a new entry
    GET  /api/tenders/{id}                 the rows for the review screen
    POST /api/tenders/{id}/export          your edited rows in, the Excel file out

Rates you type are remembered (database if it is set up, else sample-data/learned_rates.csv).
"""
import csv
import hashlib
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .db.store import get_store
from .services.export.excel_export import export_boq
from .services.extraction.extract import extract_with_report
from .services.rate_matching.matcher import load_rates, match_rows, norm_text, norm_unit

app = FastAPI(title="Tender Copilot API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],  # the frontend dev server
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

DATA = Path(__file__).resolve().parents[2] / "sample-data"
RATES_FILE = DATA / "tenders" / "rates.csv"
LEARNED_FILE = DATA / "learned_rates.csv"
WORK = Path(tempfile.gettempdir()) / "tendercopilot"
WORK.mkdir(exist_ok=True)
JOBS = {}  # tender id -> {"name", "summary", "rows"}: working copy in memory
STORE = get_store()  # None when Supabase is not set up; then nothing is saved between restarts


def all_rates(extra=None):
    """Your saved rates first (so your own corrections win ties), then the default rates.csv, then an uploaded file."""
    rates = STORE.load_rates() if STORE else []
    for f in (LEARNED_FILE, RATES_FILE):
        if f.exists():
            rates += load_rates(f)
    return rates + (extra or [])


def get_job(job):
    """The working copy in memory, or the saved tender from the database."""
    if job not in JOBS and STORE:
        saved = STORE.get_tender(job)
        if saved:
            JOBS[job] = saved
    return JOBS.get(job)


def memory_id(name):
    """Without a database the id comes from the name, so the same name overwrites the earlier entry."""
    return hashlib.sha1(name.lower().encode()).hexdigest()[:10]


@app.get("/api/health")
def health():
    return {"ok": True, "database": bool(STORE)}


@app.get("/api/tenders")
def list_tenders():
    if STORE:
        return [{"id": t["id"], "name": t["name"], "summary": t["summary"] or ""} for t in STORE.list_tenders()]
    return [{"id": k, "name": v["name"], "summary": v.get("summary", "")} for k, v in JOBS.items()]


@app.post("/api/tenders")
async def upload(pdf: UploadFile = File(...), rates: UploadFile | None = File(default=None)):
    path = WORK / f"{uuid.uuid4().hex[:10]}.pdf"
    path.write_bytes(await pdf.read())
    extra = []
    if rates is not None and rates.filename:
        rpath = WORK / f"{path.stem}-rates.csv"
        rpath.write_bytes(await rates.read())
        try:
            extra = load_rates(rpath)
        except ValueError as e:
            raise HTTPException(400, str(e))
    rows, info = extract_with_report(path)
    if not rows:
        raise HTTPException(422, info["summary"])
    rates_all = all_rates(extra)
    if rates_all:
        rows = match_rows(rows, rates_all)
    name = Path(pdf.filename or "tender").stem
    if STORE:
        if extra:
            STORE.save_rates(extra, "uploaded")
        job, replaced = STORE.save_tender(name, info["summary"], rows)
    else:
        job = memory_id(name)
        replaced = job in JOBS
    JOBS[job] = {"name": name, "summary": info["summary"], "rows": rows}
    return {"id": job, "name": name, "replaced": replaced}


@app.get("/api/tenders/{job}")
def get_tender(job: str):
    data = get_job(job)
    if not data:
        raise HTTPException(404, "That tender was not found. Upload it again.")
    rows = []
    for i, r in enumerate(data["rows"]):
        rows.append({"id": i, "page": r["page"], "category": r["category"] or "Uncategorised",
                     "section": r.get("sub_category") or "", "ref": r["ref"], "description": r["description"],
                     "type": r["item_type"], "qty": r["quantity"], "unit": r["unit"],
                     "rate": r.get("rate"), "suggestion": r.get("rate_suggestion"),
                     "matched": r.get("rate_match", ""), "conf": r.get("rate_confidence", "none")})
    priced = sum(1 for r in rows if r["rate"] is not None)
    note = (f"{priced} rows got a rate from your rate list." if priced else
            "No rates were filled in. Put your rates in sample-data/tenders/rates.csv "
            "(columns: description,unit,rate) or upload a rates file with the tender.")
    return {"id": job, "name": data["name"], "rate_note": note, "rows": rows}


class EditedRow(BaseModel):
    id: int
    category: str
    description: str
    qty: float | None = None
    unit: str = ""
    rate: float | None = None
    keep: bool = True
    rateTyped: bool = False


class ExportRequest(BaseModel):
    rows: list[EditedRow]


def save_learned_rates(entries):
    """Remember rates the user typed: one line per (description, unit), latest wins."""
    book = {}
    if LEARNED_FILE.exists():
        for r in load_rates(LEARNED_FILE):
            book[(norm_text(r["description"]), norm_unit(r["unit"]))] = r
    for e in entries:
        book[(norm_text(e["description"]), norm_unit(e["unit"]))] = e
    LEARNED_FILE.parent.mkdir(exist_ok=True)
    with open(LEARNED_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["description", "unit", "rate"])
        for e in book.values():
            w.writerow([e["description"], e["unit"], e["rate"]])


@app.post("/api/tenders/{job}/export")
def export(job: str, req: ExportRequest):
    data = get_job(job)
    if not data:
        raise HTTPException(404, "That tender was not found. Upload it again.")
    original = data["rows"]
    all_rows, kept, learned = [], [], []
    for e in req.rows:
        if not 0 <= e.id < len(original):
            continue
        r = dict(original[e.id], category=e.category, description=e.description, quantity=e.qty,
                 unit=e.unit, rate=e.rate)
        all_rows.append(r)
        if e.keep:
            kept.append(r)
        if e.rateTyped and e.rate is not None and e.keep and r["item_type"] == "measured":
            learned.append({"description": e.description, "unit": e.unit, "rate": e.rate})
    if not kept:
        raise HTTPException(400, "Nothing selected. Tick at least one category and keep some rows.")
    chosen = list(dict.fromkeys(r["category"] or "Uncategorised" for r in kept))
    out = WORK / f"{job}.xlsx"
    # the Summary sheet counts rows you removed, so it is built from all rows while only kept rows are written
    export_boq(kept, out, chosen, tender_name=data["name"], all_rows=all_rows)
    if STORE:
        STORE.replace_rows(job, all_rows, kept=[e.keep for e in req.rows if 0 <= e.id < len(original)])
        data["rows"] = all_rows
        if learned:
            STORE.save_rates(learned, "learned")
    elif learned:
        save_learned_rates(learned)
    return FileResponse(out, filename=f"{data['name']}-boq.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")