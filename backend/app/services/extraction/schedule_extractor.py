"""Read lump-sum schedules: tables with only "Item" and "Price" columns (Dowell Street, for example).

There is no quantity or unit column, so each line is just a described item to be priced as a sum.

How it works:
  1. A table whose heading row has "Item" and "Price" starts a schedule.
  2. A table on the very next page(s) whose other columns are all empty continues it
     (Dowell's Dayworks sit on the following page with no heading row).
  3. "Section: Design" and "Dayworks:" lines are category headings, not items.
  4. Lines before the first heading are put in the category "General".
  5. A "SUMMARY TOTAL" line ends that table. The schedule ends at the first page with no schedule table.
  6. A count written in the text is read as a quantity: "planters (4no.)" gives 4 nr,
     "for 1 day" gives 1 day.

extract_schedule_rows(pdf_path) returns the same dicts as table_extractor.extract_rows.
"""
import re

import pdfplumber

from .table_extractor import clean

SECTION_RE = re.compile(r"(?i)^section\s*:\s*(.+)$")
HEADING_RE = re.compile(r"^(.+?)\s*:$")  # "Dayworks:"
TOTAL_RE = re.compile(r"(?i)\b(summary\s+total|grand\s+total|total)\b")
COUNT_RE = re.compile(r"(?i)\(\s*(\d+)\s*no\.?\s*\)")
DAYS_RE = re.compile(r"(?i)\bfor\s+(\d+)\s+(day|days|week|weeks|hour|hours)\b")


def _is_schedule_header(row):
    cells = [clean(c).lower() for c in row]
    return any(c == "item" for c in cells) and any(c.startswith("price") or c.startswith("rate") or c.startswith("amount") for c in cells)


def _only_first_column(table):
    rows = [r for r in table if any(clean(c) for c in r)]
    return bool(rows) and all(not any(clean(c) for c in r[1:]) or r[1:] == [] for r in rows)


def _item_type(text, category, quantity):
    low = f"{text} {category}".lower()
    if "%" in text or "percent" in text.lower():
        return "percentage"
    if "daywork" in low:
        return "dayworks"
    return "lump_sum"


def extract_schedule_rows(pdf_path):
    items = []
    with pdfplumber.open(pdf_path) as pdf:
        active = False  # True while we are inside a schedule that may continue on the next page
        category = "General"
        for page_no, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables()
            page_used = False
            for table in tables:
                if not table:
                    continue
                if _is_schedule_header(table[0]):
                    active, category = True, "General"
                    body = table[1:]
                elif active and _only_first_column(table):
                    body = table
                else:
                    continue
                page_used = True
                for raw in body:
                    text = clean(raw[0] if raw else "")
                    if not text:
                        continue
                    if TOTAL_RE.search(text):
                        break  # the rest of this table is totals; the next page may still add Dayworks
                    m = SECTION_RE.match(text) or HEADING_RE.match(text)
                    if m:
                        category = clean(m.group(1))
                        continue
                    quantity, unit = None, ""
                    c = COUNT_RE.search(text)
                    d = DAYS_RE.search(text)
                    if c:
                        quantity, unit = int(c.group(1)), "nr"
                    elif d:
                        quantity, unit = int(d.group(1)), d.group(2).lower().rstrip("s")
                    items.append({
                        "page": page_no,
                        "category": category,
                        "sub_category": "",
                        "ref": "",
                        "description": text,
                        "item_type": _item_type(text, category, quantity),
                        "quantity": quantity,
                        "unit": unit,
                    })
            if not page_used:
                active = False  # a page with no schedule table ends the schedule
    return items