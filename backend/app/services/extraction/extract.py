"""The extraction entry point: four methods, tried in this order, page by page.

1. Table method: tables with Ref / Description / Quantity / Unit columns.
2. Schedule method: lump-sum tables with only Item / Price columns.
3. Numbered method: numbered lump-sum lists (1.1, 1.2 ...) with no quantity column, e.g. a Contract Sum Analysis.
4. Position method: pages drawn as loose columns of text with no usable table.

A page is read by the first method that finds rows on it.

extract_rows(pdf)         -> list of rows
extract_with_report(pdf)  -> (rows, report). The report says which method read each page and lists
                             pages a person should look at, so nothing fails silently:
    methods:      {"table": [pages], "schedule": [pages], "numbered": [pages], "position": [pages]}
    placeholders: pages that say the bill of quantities is still "to be inserted / completed"
    check:        pages whose first lines mention a bill or schedule of prices but gave no rows
    summary:      one plain sentence about the whole tender
"""
import re

import pdfplumber

from .numbered_extractor import extract_numbered_rows
from .position_extractor import extract_rows_by_position
from .schedule_extractor import extract_schedule_rows
from .table_extractor import extract_rows as extract_rows_from_tables

BOQ_WORDS = re.compile(r"(?i)bill of quantities|schedules? of (prices|rates)|priced schedule|pricing schedule|\bBOQ\b")
PLACEHOLDER = re.compile(r"(?i)to be inserted|to be completed")


def extract_with_report(pdf_path):
    rows, methods = [], {}
    for name, method in (("table", extract_rows_from_tables), ("schedule", extract_schedule_rows),
                         ("numbered", extract_numbered_rows), ("position", extract_rows_by_position)):
        taken = {r["page"] for r in rows}
        new = [r for r in method(pdf_path) if r["page"] not in taken]
        methods[name] = sorted({r["page"] for r in new})
        rows += new
    rows.sort(key=lambda r: r["page"])  # stable: keeps order within a page

    got = {r["page"] for r in rows}
    placeholders, check = [], []
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for n, page in enumerate(pdf.pages, start=1):
            if n in got:
                continue
            text = page.extract_text() or ""
            head = " ".join(text.split("\n")[:3])
            if BOQ_WORDS.search(head) and PLACEHOLDER.search(head):
                placeholders.append(n)
            elif BOQ_WORDS.search(head):
                check.append(n)

    if rows:
        summary = f"{len(rows)} priced rows found on {len(got)} of {total_pages} pages."
    elif placeholders:
        summary = ("No priced bill of quantities in this document. Pages "
                   f"{', '.join(map(str, placeholders))} say it is still to be inserted or completed, "
                   "so this is a requirements-only tender.")
    else:
        summary = "No priced rows found. This may be a requirements-only tender, or a layout we do not read yet."
    report = {"methods": methods, "placeholders": placeholders, "check": check, "summary": summary}
    return rows, report


def extract_rows(pdf_path):
    return extract_with_report(pdf_path)[0]


if __name__ == "__main__":
    import sys

    found, info = extract_with_report(sys.argv[1])
    print(info["summary"])
    print("read by:", {k: v for k, v in info["methods"].items() if v})
    if info["placeholders"]:
        print("blank BOQ pages:", info["placeholders"])
    if info["check"]:
        print("pages to check:", info["check"])