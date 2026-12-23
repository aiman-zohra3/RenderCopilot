"""Check that the backend can reach Supabase.  Run from the backend folder:
    pip install supabase python-dotenv
    python check_supabase.py

It reads backend\\.env, never prints your keys, and tries each table once.
"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()
url = os.getenv("SUPABASE_URL", "").strip()
key = os.getenv("SUPABASE_SECRET_KEY", "").strip()
dev_user = os.getenv("DEV_USER_ID", "").strip()

print("SUPABASE_URL        :", "found" if url else "MISSING")
print("SUPABASE_SECRET_KEY :", "found" if key else "MISSING")
print("DEV_USER_ID         :", "found" if dev_user else "not set yet (see the steps I gave you)")
if not (url and key):
    sys.exit("\nFix backend\\.env first. It should have lines like SUPABASE_URL=... with no quotes or spaces.")
if not url.startswith("https://"):
    sys.exit("\nSUPABASE_URL should start with https:// (the Project URL, not the database password).")

from supabase import create_client  # noqa: E402

client = create_client(url, key)
bad = False
for table in ("tenders", "tender_rows", "rates"):
    try:
        res = client.table(table).select("*", count="exact").limit(1).execute()
        print(f"table {table:<12}: ok ({res.count} rows)")
    except Exception as e:  # noqa: BLE001
        bad = True
        print(f"table {table:<12}: FAILED - {str(e)[:150]}")
print("\nAll good." if not bad else "\nSomething failed. Send me the lines above (they contain no keys).")