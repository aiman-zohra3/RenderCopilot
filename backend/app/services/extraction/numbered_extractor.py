"""Read numbered lump-sum schedules, such as a "Contract Sum Analysis".

Run from the backend folder:
    python app/services/extraction/numbered_extractor.py ..\\sample-data\\tenders\\addison.pdf

Layout this reads (Addison Hunt, Anstey Community Centre):
    page title      "Anstey Community Centre (Area 3 - Refurb Works)"     -> category = the part in brackets
    group heading   "2 FACILITATING WORKS/SUBSTRUCTURES"                  -> start of the sub_category
    section heading "Demolition/Alteration Works"                          -> end of the sub_category
    item            "2.8 Remove 140mm wide internal walls; dispose off site;"
                    "make good walls, ceilings and floor as required"      -> wrapped lines join the item
    status          "Not Applicable" or "Excluded" at the right            -> added to the end of the description
    total           "Total ... Carried Forward" / "Carried to Summary"
There is no quantity or unit and the price column is empty, so every row is a lump sum for the estimator to price.

How wrapped lines are told apart from section headings: both start at the same indent. A line that
follows a full-width line (one that could not have fitted the next word) is a continuation; anything
else is a heading.

extract_numbered_rows(pdf_path) returns the same dicts as table_extractor.extract_rows.
"""
import argparse
import re
from pathlib import Path

import pdfplumber

ITEM_RE = re.compile(r"^(\d{1,2}\.\d{1,3})\s*(.*)$")
GROUP_RE = re.compile(r"^(\d{1,2})\s+([A-Z][A-Z0-9 /&'’,().%\-]*[A-Z0-9%)])$")
STATUS_WORDS = {"not", "applicable", "excluded"}
STATUS_RE = re.compile(r"(?i)^(not applicable|excluded)$")
REF_X_MAX = 75       # item numbers sit in the left column, text that wraps starts further right
STATUS_X_MIN = 480   # status words sit in the price column
LINE_TOL = 3
PRICE_X_MIN = 325    # the description column ends near x=319; wider text is price-column notes or intro paragraphs


def _lines(page):
    words = page.extract_words()
    words.sort(key=lambda w: (round(w["top"]), w["x0"]))
    grouped = []
    for w in words:
        if grouped and abs(grouped[-1][0]["top"] - w["top"]) <= LINE_TOL:
            grouped[-1].append(w)
        else:
            grouped.append([w])
    out = []
    for g in grouped:
        g.sort(key=lambda w: w["x0"])
        right = [w for w in g if w["x0"] >= STATUS_X_MIN - 40 and w["text"].lower() in STATUS_WORDS]
        status = " ".join(w["text"] for w in right)
        body = [w for w in g if w not in right]
        if not body:
            continue
        out.append({"text": " ".join(w["text"] for w in body), "x0": body[0]["x0"], "x1": body[-1]["x1"],
                    "first_w": body[0]["x1"] - body[0]["x0"], "status": status.title() if status else ""})
    return out


def _area(first_line):
    inside = re.findall(r"\(([^()]*)\)", first_line)
    return inside[-1].strip() if inside else first_line.strip()


def _tidy(text):
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([;,.)])", r"\1", text)


def extract_numbered_rows(pdf_path):
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        pages = [_lines(p) for p in pdf.pages]
        # the right edge of the description column: the longest item line in the whole document
        item_edges = [l["x1"] for lines in pages for l in lines
                      if l["x0"] < REF_X_MAX and ITEM_RE.match(l["text"]) and l["x1"] < PRICE_X_MIN]
        if not item_edges:
            return rows
        limit = max(item_edges)

        area, section, last_area = "Schedule", "", None
        for page_no, lines in enumerate(pages, start=1):
            # a priced schedule page always has a "Total ... Carried ..." line; requirements text does not
            has_total = any(l["text"].startswith("Total") and "Carried" in l["text"] for l in lines)
            if not has_total:
                continue
            if lines:
                area = _area(lines[0]["text"])
            if area != last_area:
                section, last_area = "", area
            group, cur, prev, last_was_heading, prev_section = "", None, None, False, ""
            section_heading_text = ""
            group_row, group_items = None, 0

            def finish():
                nonlocal cur
                if cur is not None and not cur["is_group"]:
                    text = _tidy(" ".join(cur["lines"]))
                    if cur["status"]:
                        text += f" ({cur['status']})"
                    if text:
                        rows.append({"page": cur["page"], "category": area, "sub_category": cur["sub"], "ref": cur["ref"],
                                     "description": text, "item_type": "lump_sum", "quantity": None, "unit": ""})
                cur_ = cur
                cur = None
                return cur_

            def sub():
                return f"{group}: {section}" if section else group

            for line in lines[1:]:
                text = line["text"]
                if text.startswith("Contract Sum Analysis") or re.fullmatch(r"\d+", text) or text.startswith("Total Brought Forward"):
                    continue
                if text.startswith("Total"):
                    old = finish()
                    prev = None
                    if "Carried to Summary" in text and group_row is not None and group_items == 0 and not line["status"]:
                        wanted = _tidy(" ".join(group_row["lines"]))
                        if wanted:
                            pct = "%" in wanted
                            rows.append({"page": group_row["page"], "category": area, "sub_category": "", "ref": group_row["ref"],
                                         "description": wanted, "item_type": "percentage" if pct else "lump_sum",
                                         "quantity": None, "unit": ""})
                    last_was_heading = False
                    continue
                item = ITEM_RE.match(text) if line["x0"] < REF_X_MAX else None
                if item:
                    finish()
                    body = item.group(2)
                    lines_ = [body] if body else []
                    if body[:1].islower() and last_was_heading and prev_section is not None:
                        lines_ = [section_heading_text, body]  # the heading line was really the start of this item
                        section = prev_section
                    cur = {"ref": item.group(1), "lines": lines_, "page": page_no, "sub": sub(), "status": line["status"],
                           "is_group": False}
                    prev, last_was_heading = line, False
                    group_items += 1
                    continue
                g = GROUP_RE.match(text) if line["x0"] < REF_X_MAX + 10 else None
                if g:
                    finish()
                    group = re.sub(r"\s*\(CONT'D\)\s*$", "", text).strip()
                    section = ""
                    cur = group_row = {"ref": g.group(1), "lines": [re.sub(r"^\d+\s+", "", group)], "page": page_no,
                                       "sub": "", "status": line["status"], "is_group": True}
                    group_items = 0
                    prev, last_was_heading = line, False
                    continue
                # a line that is neither an item, group nor total: wrapped text or a section heading
                wraps = prev is not None and (prev["x1"] + 3 + line["first_w"] > limit)
                if cur is not None and (not cur["lines"] or wraps):
                    cur["lines"].append(text)
                    if line["status"] and not cur["status"]:
                        cur["status"] = line["status"]
                    prev, last_was_heading = line, False
                else:
                    finish()
                    prev_section, section_heading_text = section, text
                    section = text
                    prev, last_was_heading = line, True
            finish()
    return rows


def main():
    parser = argparse.ArgumentParser(description="Extract numbered schedule rows from a tender PDF.")
    parser.add_argument("pdf", type=Path, help="path to an existing tender PDF")
    pdf_path = parser.parse_args().pdf
    if not pdf_path.is_file():
        parser.error(
            f"PDF not found: {pdf_path.resolve()}. "
            r"From the backend folder, the sample is ..\sample-data\tenders\addison.pdf"
        )
    for row in extract_numbered_rows(pdf_path):
        print(row)


if __name__ == "__main__":
    main()