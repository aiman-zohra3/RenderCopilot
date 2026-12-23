"""Write extracted rows to an Excel file, grouped by category, using only the categories chosen.

list_categories(rows)                        -> [(category, row_count), ...] for the tick-boxes
filter_rows(rows, categories)                -> only the rows in those categories
export_boq(rows, path, categories=None, ...) -> writes the .xlsx and returns the path

The workbook has two sheets:
  "BOQ"      one band per category (its name written once, as a heading), a smaller heading each time
             the section changes, then the rows. Each category ends with its own subtotal.
             Rate is filled where the match was clear; Amount = Qty x Rate.
  "Summary"  what was included and what was left out, so nobody mistakes a partial BOQ for a full one

Amount, Subtotal and Total are real Excel formulas (edit a Rate and they update), and each one also
carries its calculated value, so previews that never run formulas (Excel Protected View, phone and
browser previews, Python) still show the numbers.

categories=None means every category.
"""
from collections import Counter

import xlsxwriter
from xlsxwriter.utility import xl_rowcol_to_cell

COLUMNS = [("Page", 7), ("Ref", 7), ("Description", 70), ("Type", 12), ("Qty", 9), ("Unit", 8),
           ("Rate", 11), ("Amount", 13), ("Suggested rate", 14), ("Matched to", 45), ("Match", 9)]
QTY, RATE, AMOUNT = 4, 6, 7  # zero-based column numbers


def list_categories(rows):
    counts = Counter(r["category"] or "Uncategorised" for r in rows)
    return sorted(counts.items(), key=lambda kv: kv[0])


def filter_rows(rows, categories=None):
    if categories is None:
        return list(rows)
    wanted = {c.lower() for c in categories}
    return [r for r in rows if (r["category"] or "Uncategorised").lower() in wanted]


def export_boq(rows, path, categories=None, tender_name="", all_rows=None):
    """all_rows (optional) is every row in the tender, used only for the Summary sheet."""
    chosen = filter_rows(rows, categories)
    everything = all_rows if all_rows is not None else rows
    all_cats = list_categories(everything)
    chosen_cats = dict(list_categories(chosen))

    wb = xlsxwriter.Workbook(str(path))
    wb.set_calc_mode("auto")
    ws = wb.add_worksheet("BOQ")
    f_head = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#1F3A5F"})
    f_cat = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#2F6DB5", "font_size": 12})
    f_sec = wb.add_format({"bold": True, "bg_color": "#DCE6F2"})
    f_wrap = wb.add_format({"text_wrap": True, "valign": "top"})
    f_rate = wb.add_format({"bg_color": "#FFF4CC", "num_format": "#,##0.00"})
    f_amount = wb.add_format({"num_format": "#,##0.00"})
    f_amount_in = wb.add_format({"bg_color": "#FFF4CC", "num_format": "#,##0.00"})
    f_bold = wb.add_format({"bold": True})
    f_bold_money = wb.add_format({"bold": True, "num_format": "#,##0.00"})
    last_col = len(COLUMNS) - 1

    for col, (name, width) in enumerate(COLUMNS):
        ws.write(0, col, name, f_head)
        ws.set_column(col, col, width)
    ws.freeze_panes(1, 0)

    def band(row, text, fmt):
        for col in range(last_col + 1):
            ws.write_blank(row, col, None, fmt)
        ws.write(row, 0, text, fmt)

    row = 1
    subtotals = []  # (cell, value)
    order = list(dict.fromkeys((r["category"] or "Uncategorised") for r in chosen))
    for cat in order:
        band(row, cat, f_cat)
        row += 1
        first, section, cat_total = row, None, 0.0
        for r in (x for x in chosen if (x["category"] or "Uncategorised") == cat):
            sec = r.get("sub_category") or ""
            if sec and sec != section:
                band(row, sec, f_sec)
                row += 1
            section = sec or section
            ws.write(row, 0, r["page"])
            ws.write(row, 1, r["ref"])
            ws.write(row, 2, r["description"], f_wrap)
            ws.write(row, 3, r["item_type"])
            if r["quantity"] is not None:
                ws.write_number(row, QTY, r["quantity"])
            ws.write(row, 5, r["unit"])
            rate = r.get("rate")
            if rate is not None:
                ws.write_number(row, RATE, rate, f_rate)
            else:
                ws.write_blank(row, RATE, None, f_rate)  # the estimator types a rate here
            if r["quantity"] is not None:
                q, rt = xl_rowcol_to_cell(row, QTY), xl_rowcol_to_cell(row, RATE)
                value = r["quantity"] * rate if rate is not None else ""
                ws.write_formula(row, AMOUNT, f'=IF({rt}="","",{q}*{rt})', f_amount, value)
                cat_total += value or 0
            else:
                ws.write_blank(row, AMOUNT, None, f_amount_in)  # lump sums: type the sum here
            if r.get("rate_suggestion") is not None:
                ws.write_number(row, 8, r["rate_suggestion"])
            ws.write(row, 9, r.get("rate_match", ""))
            ws.write(row, 10, r.get("rate_confidence", ""))
            row += 1
        ws.write(row, RATE, "Subtotal", f_bold)
        a = lambda r_: xl_rowcol_to_cell(r_, AMOUNT)
        ws.write_formula(row, AMOUNT, f"=SUM({a(first)}:{a(row - 1)})", f_bold_money, cat_total)
        subtotals.append((a(row), cat_total))
        row += 2
    if len(subtotals) > 1:
        ws.write(row, RATE, "Total", f_bold)
        ws.write_formula(row, AMOUNT, "=" + "+".join(c for c, _ in subtotals), f_bold_money,
                         sum(v for _, v in subtotals))

    s = wb.add_worksheet("Summary")
    s.set_column(0, 0, 45)
    s.set_column(2, 2, 16)
    s.write(0, 0, f"Bill of quantities: {tender_name}".strip(": "), wb.add_format({"bold": True, "font_size": 13}))
    s.write(2, 0, "Rows in this file")
    s.write(2, 1, len(chosen))
    s.write(3, 0, "Rows in the whole tender")
    s.write(3, 1, len(everything))
    for col, name in enumerate(("Category", "Rows", "Status")):
        s.write(5, col, name, f_bold)
    for k, (cat, n) in enumerate(all_cats, start=6):
        s.write(k, 0, cat)
        s.write(k, 1, n)
        s.write(k, 2, "Included" if cat in chosen_cats else "NOT included")
    wb.close()
    return path