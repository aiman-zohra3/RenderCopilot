import sys
from app.services.extraction.extract import extract_rows

pdf, page = sys.argv[1], int(sys.argv[2])
for r in extract_rows(pdf):
    if r["page"] == page:
        print(r["ref"], "|", r["quantity"], r["unit"], "|", r["description"][:70])