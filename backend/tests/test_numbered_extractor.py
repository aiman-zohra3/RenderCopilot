import csv
import sys
from pathlib import Path

import pytest

from backend.app.services.extraction.numbered_extractor import extract_numbered_rows, main

ROOT = Path(__file__).resolve().parents[2]
ADDISON_PDF = ROOT / "sample-data" / "tenders" / "addison.pdf"
EXPECTED_ROWS = ROOT / "sample-data" / "expected-rows" / "addison.csv"


def test_addison_numbered_extraction_includes_expected_status_rows():
    rows = extract_numbered_rows(ADDISON_PDF)
    actual = {
        (str(row["page"]), row["category"], row["ref"], row["description"], row["item_type"])
        for row in rows
    }

    with EXPECTED_ROWS.open(newline="", encoding="utf-8-sig") as file:
        expected = {
            (row["page"], row["category"], row["ref"], row["description"], row["item_type"])
            for row in csv.DictReader(file)
        }

    assert expected <= actual


def test_cli_explains_when_pdf_path_does_not_exist(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["numbered_extractor.py", r"..\path\to\addison.pdf"])

    with pytest.raises(SystemExit) as error:
        main()

    assert error.value.code == 2
    assert "PDF not found" in capsys.readouterr().err
