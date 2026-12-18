"""The extraction entry point: try the table method, then the word-position method.

Per page: if the table method found rows on a page, use them. Otherwise use the position method.
"""
from .position_extractor import extract_rows_by_position
from .table_extractor import extract_rows as extract_rows_from_tables


def extract_rows(pdf_path):
    table_rows = extract_rows_from_tables(pdf_path)
    table_pages = {r["page"] for r in table_rows}
    position_rows = [r for r in extract_rows_by_position(pdf_path) if r["page"] not in table_pages]
    return sorted(table_rows + position_rows, key=lambda r: r["page"])  # stable: keeps order within a page


if __name__ == "__main__":
    import sys

    for row in extract_rows(sys.argv[1]):
        print(row)