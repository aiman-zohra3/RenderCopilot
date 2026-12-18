import sys
import pdfplumber

page = pdfplumber.open(sys.argv[1]).pages[int(sys.argv[2]) - 1]
print("tables found:", len(page.extract_tables()))
print(page.extract_text())