import pdfplumber

pdf = pdfplumber.open(r"..\sample-data\tenders\tachbrook.pdf")
page = pdf.pages[9]
print("pages:", len(pdf.pages))
print(page.extract_text()[:600])
print("tables found:", len(page.extract_tables()))