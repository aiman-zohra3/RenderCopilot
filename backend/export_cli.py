"""A small web app: upload a tender PDF, tick the categories you want, download the Excel.

Run from the backend folder:
    uvicorn app.main:app --reload
then open http://127.0.0.1:8000

This is the first version of the real backend. The page is plain HTML for now; the Next.js
frontend will replace it later and call the same two endpoints.
"""
import html
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from .services.export.excel_export import export_boq, list_categories
from .services.extraction.extract import extract_with_report
from .services.rate_matching.matcher import load_rates, match_rows

app = FastAPI(title="Tender Copilot")
RATES_FILE = Path(__file__).resolve().parents[1] / "sample-data" / "tenders" / "rates.csv"
WORK = Path(tempfile.gettempdir()) / "tendercopilot"
WORK.mkdir(exist_ok=True)
JOBS = {}  # job id -> {"name": ..., "rows": [...]}  (kept in memory; the database comes later)

PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Tender Copilot</title>
<style>
 body{{font-family:system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 16px;color:#1a1a1a}}
 h1{{font-size:22px}} .box{{border:1px solid #ccd;border-radius:10px;padding:18px;margin-top:16px}}
 label.cat{{display:flex;gap:10px;align-items:center;padding:8px 4px;border-bottom:1px solid #eee;cursor:pointer}}
 .n{{color:#667;margin-left:auto;font-size:13px}} button{{background:#1f3a5f;color:#fff;border:0;border-radius:8px;padding:10px 18px;font-size:15px;cursor:pointer;margin-top:14px}}
 .note{{color:#556;font-size:14px}} .all{{font-weight:600;background:#f3f6fb;border-radius:6px}}
</style></head><body><h1>Tender Copilot</h1>{body}</body></html>"""


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE.format(body="""<div class="box"><form action="/upload" method="post" enctype="multipart/form-data">
<p>Choose a tender PDF:</p><input type="file" name="pdf" accept=".pdf" required>
<br><button type="submit">Read tender</button></form></div>""")


@app.post("/upload", response_class=HTMLResponse)
async def upload(pdf: UploadFile = File(...)):
    job = uuid.uuid4().hex[:10]
    path = WORK / f"{job}.pdf"
    path.write_bytes(await pdf.read())
    rows, info = extract_with_report(path)
    if not rows:
        return PAGE.format(body=f'<div class="box"><p>{html.escape(info["summary"])}</p><p><a href="/">Try another PDF</a></p></div>')
    rates = load_rates(RATES_FILE) if RATES_FILE.exists() else []
    if rates:
        rows = match_rows(rows, rates)
    name = Path(pdf.filename or "tender").stem
    JOBS[job] = {"name": name, "rows": rows}

    boxes = "".join(
        f'<label class="cat"><input type="checkbox" name="cat" value="{html.escape(c)}" checked> '
        f'{html.escape(c)}<span class="n">{n} rows</span></label>'
        for c, n in list_categories(rows)
    )
    body = f"""<div class="box"><p><b>{html.escape(name)}</b>: {len(rows)} rows found. Tick the categories to include.</p>
<form action="/export" method="post"><input type="hidden" name="job" value="{job}">
<label class="cat all"><input type="checkbox" id="all" checked> All categories</label>
{boxes}
<button type="submit">Download Excel</button></form>
<p class="note">Rows from categories you leave unticked are left out, and the Summary sheet says so.</p></div>
<script>
const all=document.getElementById('all'), cats=[...document.querySelectorAll('input[name=cat]')];
all.onchange=()=>cats.forEach(c=>c.checked=all.checked);
cats.forEach(c=>c.onchange=()=>all.checked=cats.every(x=>x.checked));
</script>"""
    return PAGE.format(body=body)


@app.post("/export")
def export(job: str = Form(...), cat: list[str] = Form(default=[])):
    data = JOBS.get(job)
    if not data:
        return HTMLResponse(PAGE.format(body='<div class="box"><p>That upload has expired. <a href="/">Start again</a></p></div>'), status_code=404)
    if not cat:
        return HTMLResponse(PAGE.format(body='<div class="box"><p>Tick at least one category. Press Back and try again.</p></div>'), status_code=400)
    all_cats = {c for c, _ in list_categories(data["rows"])}
    chosen = None if set(cat) >= all_cats else cat
    out = WORK / f"{job}.xlsx"
    export_boq(data["rows"], out, chosen, tender_name=data["name"])
    return FileResponse(out, filename=f"{data['name']}-boq.xlsx",
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")