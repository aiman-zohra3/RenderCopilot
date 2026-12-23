"""Save and load tenders, rows and rates in Supabase.

get_store() returns a Store when backend/.env has SUPABASE_URL, SUPABASE_SECRET_KEY and DEV_USER_ID,
and None otherwise (the app then keeps working in memory, as before).

Until real sign-in exists, everything is saved under DEV_USER_ID. Later the signed-in user's id
replaces it, and nothing else here has to change.
"""
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
CHUNK = 200


def _num(v):
    return None if v is None else float(v)


class Store:
    def __init__(self, client, user_id):
        self.db = client
        self.user_id = user_id

    # ---- tenders and rows -------------------------------------------------
    def find_tender(self, name):
        """The id of this user's tender with the same name (ignoring capitals), or None."""
        pattern = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        found = self.db.table("tenders").select("id").eq("user_id", self.user_id).ilike("name", pattern).execute().data
        return found[0]["id"] if found else None

    def save_tender(self, name, summary, rows):
        """Save a tender. A tender with the same name is overwritten; a new name makes a new entry.
        Returns (tender_id, replaced)."""
        existing = self.find_tender(name)
        if existing:
            self.db.table("tenders").update({"summary": summary, "created_at": datetime.now(timezone.utc).isoformat()}) \
                .eq("id", existing).execute()
            self.replace_rows(existing, rows)
            return existing, True
        res = self.db.table("tenders").insert({"user_id": self.user_id, "name": name, "summary": summary}).execute()
        tender_id = res.data[0]["id"]
        self.replace_rows(tender_id, rows)
        return tender_id, False

    def replace_rows(self, tender_id, rows, kept=None):
        """Store all rows of a tender (replacing earlier ones). kept: optional list of booleans."""
        self.db.table("tender_rows").delete().eq("tender_id", tender_id).execute()
        records = []
        for i, r in enumerate(rows):
            records.append({
                "tender_id": tender_id, "user_id": self.user_id, "position": i, "page": r["page"],
                "category": r["category"], "section": r.get("sub_category") or "", "ref": r["ref"],
                "description": r["description"], "item_type": r["item_type"], "quantity": r["quantity"],
                "unit": r["unit"], "rate": r.get("rate"), "rate_match": r.get("rate_match", ""),
                "rate_confidence": r.get("rate_confidence", "none"),
                "kept": True if kept is None else bool(kept[i]),
            })
        for start in range(0, len(records), CHUNK):
            self.db.table("tender_rows").insert(records[start:start + CHUNK]).execute()

    def get_tender(self, tender_id):
        t = self.db.table("tenders").select("*").eq("id", tender_id).eq("user_id", self.user_id).execute().data
        if not t:
            return None
        rows = self.db.table("tender_rows").select("*").eq("tender_id", tender_id).order("position").execute().data
        return {"name": t[0]["name"], "rows": [{
            "page": r["page"], "category": r["category"], "sub_category": r["section"] or "", "ref": r["ref"] or "",
            "description": r["description"], "item_type": r["item_type"], "quantity": _num(r["quantity"]),
            "unit": r["unit"] or "", "rate": _num(r["rate"]), "rate_suggestion": None,
            "rate_match": r["rate_match"] or "", "rate_confidence": r["rate_confidence"] or "none",
        } for r in rows]}

    def list_tenders(self, limit=15):
        return (self.db.table("tenders").select("id,name,summary,created_at").eq("user_id", self.user_id)
                .order("created_at", desc=True).limit(limit).execute().data)

    # ---- rates ----------------------------------------------------------------
    def load_rates(self):
        data = self.db.table("rates").select("description,unit,rate,source").eq("user_id", self.user_id).execute().data
        data.sort(key=lambda r: r["source"] != "learned")  # your own corrections first, so they win ties
        return [{"description": r["description"], "unit": r["unit"] or "", "rate": float(r["rate"])} for r in data]

    def save_rates(self, entries, source):
        records = [{"user_id": self.user_id, "description": e["description"], "unit": e["unit"] or "",
                    "rate": e["rate"], "source": source} for e in entries]
        for start in range(0, len(records), CHUNK):
            self.db.table("rates").upsert(records[start:start + CHUNK], on_conflict="user_id,description,unit").execute()


def get_store():
    url, key = os.getenv("SUPABASE_URL", "").strip(), os.getenv("SUPABASE_SECRET_KEY", "").strip()
    user = os.getenv("DEV_USER_ID", "").strip()
    if not (url and key and user):
        return None
    try:
        uuid.UUID(user)
    except ValueError:
        print(f"WARNING: DEV_USER_ID in backend/.env is not a real user id ({user!r}). "
              "Paste the UID from Supabase > Authentication > Users. Running without the database.")
        return None
    from supabase import create_client
    return Store(create_client(url, key), user)