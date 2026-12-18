"""Dump every word on one page with its position.  Usage (from backend folder):
    python inspect_words.py ..\\sample-data\\tenders\\headly.pdf 58 | Out-File -Encoding utf8 words58.txt
"""
import sys
import pdfplumber

with pdfplumber.open(sys.argv[1]) as pdf:
    page = pdf.pages[int(sys.argv[2]) - 1]
    print("page size", page.width, page.height)
    for w in page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False):
        print(f"top={w['top']:.1f} x0={w['x0']:.1f} x1={w['x1']:.1f} {w['fontname'][-20:]} {w['size']:.1f} | {w['text']}")