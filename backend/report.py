"""Say what we found in a tender PDF.  Usage (from the backend folder):
    python report.py ..\\sample-data\\tenders\\todmorden.pdf
"""
import sys

from app.services.extraction.extract import extract_with_report

rows, info = extract_with_report(sys.argv[1])
print(info["summary"])
for name, pages in info["methods"].items():
    if pages:
        print(f"  read by {name} method: pages {pages[0]}-{pages[-1]} ({len(pages)} pages)")
if info["placeholders"]:
    print("  blank bill of quantities on pages:", info["placeholders"])
if info["check"]:
    print("  pages to check (mention a bill or schedule but no rows):", info["check"])