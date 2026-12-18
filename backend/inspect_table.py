import sys
import pdfplumber

pdf = pdfplumber.open(sys.argv[1])
page = pdf.pages[int(sys.argv[2]) - 1]
for t in page.extract_tables():
    print("rows:", len(t))
    for r in t:
        print([(c or "").replace("\n", " ")[:40] for c in r])