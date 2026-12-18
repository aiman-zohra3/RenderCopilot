"""Read priced-schedule tables from a tender PDF.

extract_rows(pdf_path) returns one dict per line item:
    page, category, sub_category, ref, description, item_type, quantity, unit

How it works, in plain words:
  1. pdfplumber finds each table grid on each page.
  2. A row that contains the word "Description" is a heading row. We match its
     headings to our own fixed columns (ref, description, quantity, unit).
  3. A table with no heading row (a table that continues from the page before)
     reuses the column mapping from the previous page.
  4. Rows are sorted into line items, section headings and totals.
"""
import re

import pdfplumber

# A line item reference: "2.10", "1.01", "12", "D"
REF_RE = re.compile(r"^([A-Z]|\d+(\.\d+)*[A-Za-z]?)$")
NUMBER_RE = re.compile(r"^\d[\d,]*(\.\d+)?$")
TOTAL_RE = re.compile(r"(?i)sub-?total|grand total|total cost")

# What tenders call each of our columns (lower case). Grow this list as you meet new tenders.
HEADINGS = {
    "ref": {"ref", "ref.", "reference", "item", "item no", "item no.", "item ref"},
    "description": {"description", "item description", "details", "work description"},
    "quantity": {"qty", "qty.", "quantity", "nos", "nos."},
    "unit": {"unit", "units", "uom"},
}
# "No." means quantity in some tenders and item number in others.
AMBIGUOUS = {"no", "no.", "number"}


# Some PDF fonts store letter pairs as a single hidden character, so "Description" arrives as
# "Descrip(cid:415)on". Map each hidden character back to its letters. These four are from the Headley PDF:
# 415 = "ti" (existing), 425 = "tt" (shutter), 427 = "tti" (fittings), 332 = "ft" (rafters).
# When you see a new (cid:NNN) in the output, work out the letters and add it here.
CID_MAP = {415: "ti", 425: "tt", 427: "tti", 332: "ft"}
CID_RE = re.compile(r"\(cid:(\d+)\)")


def clean(cell):
    """Join a multi-line cell into one tidy line and repair hidden characters."""
    text = CID_RE.sub(lambda m: CID_MAP.get(int(m.group(1)), ""), cell or "")
    return " ".join(text.split())


def to_number(text):
    text = text.strip()
    if not NUMBER_RE.match(text):
        return None
    value = float(text.replace(",", ""))
    return int(value) if value.is_integer() else value


def map_header(cells):
    """Match a heading row to our columns. Returns None if it has no quantity table."""
    lowered = [c.lower() for c in cells]
    mapping, ambiguous = {}, []
    for i, text in enumerate(lowered):
        if text in AMBIGUOUS:
            ambiguous.append(i)
            continue
        for field, names in HEADINGS.items():
            if text in names and field not in mapping:
                mapping[field] = i
                break
    for i in ambiguous:
        if "ref" in mapping and "quantity" not in mapping:
            mapping["quantity"] = i
        elif "quantity" in mapping and "ref" not in mapping:
            mapping["ref"] = i
        elif i == 0:
            mapping["ref"] = i
        else:
            mapping["quantity"] = i
    if {"description", "quantity", "unit"} <= mapping.keys():
        return mapping
    return None


def clean_title(text):
    """'Table 2: Car park works (refer to drawing ...)' -> 'Car park works'"""
    text = re.sub(r"^Table\s*\d+\s*:\s*", "", text, flags=re.I)
    return re.sub(r"\s*\(.*$", "", text).strip()


def classify(description, unit, quantity, sub_category):
    if "day work" in f"{description} {sub_category or ''}".lower():
        return "dayworks"
    if unit.lower() == "item" or quantity is None:
        return "lump_sum"
    return "measured"


def extract_rows(pdf_path):
    items = []
    mapping = None  # column mapping, carried across pages until a new table starts
    width = None
    category = sub_category = pending_heading = None

    with pdfplumber.open(pdf_path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            for table in page.extract_tables():
                seen_header = False
                for raw in table:
                    cells = [clean(c) for c in raw]
                    if not any(cells):
                        continue

                    # A table title: only the first cell is filled, before any heading row.
                    if not seen_header and cells[0] and not any(cells[1:]):
                        category = clean_title(cells[0])
                        sub_category = pending_heading = None
                        continue

                    # A heading row.
                    if any(c.lower() == "description" for c in cells):
                        mapping = map_header(cells)
                        width = len(cells)
                        seen_header = True
                        continue

                    if mapping is None or len(cells) != width:
                        continue
                    if TOTAL_RE.search(cells[0]):
                        continue

                    ref = cells[mapping["ref"]] if "ref" in mapping else ""
                    description = cells[mapping["description"]]
                    quantity_text = cells[mapping["quantity"]]
                    unit = cells[mapping["unit"]]

                    if "ref" in mapping:
                        is_item = bool(REF_RE.match(ref))
                    else:
                        is_item = bool(description and (quantity_text or unit))

                    if is_item:
                        if pending_heading:
                            sub_category, pending_heading = pending_heading, None
                        quantity = to_number(quantity_text)
                        items.append({
                            "page": page_no,
                            "category": category or "",
                            "sub_category": sub_category or "",
                            "ref": ref,
                            "description": description,
                            "item_type": classify(description, unit, quantity, sub_category),
                            "quantity": quantity,
                            "unit": unit,
                        })
                    elif cells[0] and not any(cells[1:]):
                        pending_heading = cells[0]  # a section heading such as "Day Works Rates"
                    elif not ref and description and not quantity_text and not unit and items:
                        items[-1]["description"] += " " + description  # wrapped description
    return items


def extract_rows_by_position(pdf_path):
    return extract_rows(pdf_path)


if __name__ == "__main__":
    import sys

    for row in extract_rows(sys.argv[1]):
        print(row)