"""Read priced-schedule rows from word positions, for PDFs with no usable table grid.

Some tenders (Headley, for example) are drawn as loose columns of text. pdfplumber then finds
no real rows, so we rebuild them ourselves:

  1. Find the heading line (Ref. / Description / Quantity / Unit). Its x positions give the columns.
  2. Every word is put into a column by its x position.
  3. A row starts at each reference (A, B, C ... or 1.01 ...) in the Ref column.
  4. A quantity or unit belongs to the last reference above it.
  5. A row's description is the text from the end of the previous row down to this row's
     quantity/unit line (quantities sit on the last line of the cell).
  6. Bold lines in the description column are section headings, not descriptions.
  7. The page's category comes from a footer such as "SPORTS PAVILION - ESSENTIAL WORKS/1".

extract_rows_by_position(pdf_path) returns the same dicts as table_extractor.extract_rows.
"""
import re

import pdfplumber

from .table_extractor import REF_RE, classify, clean, to_number

LINE_TOL = 3  # words whose tops differ by less than this are on the same line
FOOTER_RE = re.compile(r"(?i)^(to collection|carried (forward|to)|brought forward|collection\b|page total)")
PAGE_LABEL_RE = re.compile(r"^(.*[A-Za-z].*?)\s*/\s*\d+$")  # "SPORTS PAVILION - ESSENTIAL WORKS/1"


def read_words(page):
    words = page.extract_words(x_tolerance=2, y_tolerance=2, extra_attrs=["fontname"])
    for w in words:
        w["text"] = clean(w["text"])
    return [w for w in words if w["text"]]


def find_header(words):
    """Find the Ref / Description / Quantity / Unit heading line and work out the column edges."""
    for w in words:
        if w["text"].lower() != "description":
            continue
        line = {v["text"].lower().rstrip("."): v for v in words if abs(v["top"] - w["top"]) < LINE_TOL}
        qty = line.get("quantity") or line.get("qty")
        unit = line.get("unit") or line.get("uni")
        if not (qty and unit):
            continue
        ref, rate = line.get("ref"), line.get("rate")
        # The Description heading is often centred over a column whose text starts much further left
        # (Headley: heading at x=160, text from x=79). When there is a Ref heading, the Ref column
        # ends just after it, and everything else up to Quantity is description.
        desc_edge = (ref["x1"] + 8) if ref else (w["x0"] - 3)
        return {
            "bottom": w["bottom"],
            "desc": desc_edge,
            "qty": qty["x0"] - 4,
            "unit": unit["x0"] - 4,
            "end": (rate["x0"] - 4) if rate else unit["x1"] + 60,
        }
    return None


def zone(word, edges):
    x = word["x0"]
    if x < edges["desc"]:
        return "ref"
    if x < edges["qty"]:
        return "desc"
    if x < edges["unit"]:
        return "qty"
    if x < edges["end"]:
        return "unit"
    return "other"


def group_lines(words):
    lines = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if lines and abs(lines[-1]["top"] - w["top"]) < LINE_TOL:
            lines[-1]["words"].append(w)
        else:
            lines.append({"top": w["top"], "words": [w]})
    for line in lines:
        line["words"].sort(key=lambda w: w["x0"])
        line["text"] = " ".join(w["text"] for w in line["words"])
    return lines


def is_bold(line):
    return all("bold" in (w.get("fontname") or "").lower() for w in line["words"])


def extract_rows_by_position(pdf_path):
    items = []
    edges = None
    category = sub_category = ""

    with pdfplumber.open(pdf_path) as pdf:
        for page_no, page in enumerate(pdf.pages, start=1):
            words = read_words(page)
            found = find_header(words)
            if found:
                edges = found
            if not edges:
                continue
            start = found["bottom"] if found else 0
            body = [w for w in words if w["top"] > start]
            lines = group_lines(body)

            # The page label sits in the footer; the first footer line ends the body.
            label = None
            cut = float("inf")
            for line in lines:
                if cut == float("inf") and FOOTER_RE.match(line["text"]):
                    cut = line["top"]
                m = PAGE_LABEL_RE.match(line["text"])
                if m:
                    label = m.group(1)
            if label:
                category = label
            body = [w for w in body if w["top"] < cut]
            if not found and not any(w["text"].lower() == "description" for w in words):
                pass  # a continuation page without its own heading line reuses the last columns

            refs = sorted(
                (w for w in body if zone(w, edges) == "ref" and REF_RE.match(w["text"])),
                key=lambda w: w["top"],
            )
            # Numbers inside descriptions (100, 102.5) can look like refs. If the page has letter refs
            # (A, B, C ...), trust only those.
            letter_refs = [r for r in refs if len(r["text"]) == 1 and r["text"].isalpha()]
            if letter_refs:
                refs = letter_refs
            if not refs:
                continue

            # A quantity or unit belongs to the last reference at or above it.
            owned = [{"qty": [], "unit": []} for _ in refs]
            for w in body:
                z = zone(w, edges)
                if z not in ("qty", "unit"):
                    continue
                above = [i for i, r in enumerate(refs) if r["top"] <= w["top"] + LINE_TOL]
                if above:
                    owned[above[-1]][z].append(w)

            desc_lines = [
                line for line in group_lines([w for w in body if zone(w, edges) == "desc"])
            ]
            previous_end = start
            used = set()
            for i, ref in enumerate(refs):
                marks = owned[i]["qty"] + owned[i]["unit"]
                end = max([m["top"] for m in marks] + [ref["top"]])
                parts, heading = [], []
                for n, line in enumerate(desc_lines):
                    if n in used or not (previous_end < line["top"] <= end + LINE_TOL):
                        continue
                    used.add(n)
                    if is_bold(line):
                        sub_category = line["text"]
                    elif line["top"] < ref["top"] - LINE_TOL:
                        heading.append(line["text"])  # text above the ref line is a section heading
                    else:
                        parts.append(line["text"])
                if heading:
                    sub_category = clean(" | ".join(heading))
                previous_end = end + LINE_TOL

                quantity = next((to_number(w["text"]) for w in owned[i]["qty"] if to_number(w["text"]) is not None), None)
                unit = " ".join(w["text"] for w in sorted(owned[i]["unit"], key=lambda w: w["x0"]))
                if quantity is None and not unit:
                    continue
                description = clean(" ".join(parts))
                items.append({
                    "page": page_no,
                    "category": category,
                    "sub_category": sub_category,
                    "ref": ref["text"],
                    "description": description,
                    "item_type": classify(description, unit, quantity, sub_category),
                    "quantity": quantity,
                    "unit": unit,
                })
    return items