"""Tests for the API. Run from the project folder (the one that contains backend and frontend):
    python -m pytest -q
"""
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from backend.app import main
from backend.app.services.export.excel_export import export_boq
from backend.app.services.rate_matching.matcher import load_rates, match_rows

TENDERS = Path(__file__).resolve().parents[2] / "sample-data" / "tenders"
ROW = {"page": 1, "ref": "1", "description": "Prepare existing grass surface by removal of turf and topsoil",
       "item_type": "measured", "quantity": 10, "unit": "m2", "category": "Test", "sub_category": ""}


def test_rates_are_loaded_into_export_and_amounts_are_saved(tmp_path):
    matched = match_rows([ROW], load_rates(main.RATES_FILE))
    out = tmp_path / "boq.xlsx"
    export_boq(matched, out)
    ws = load_workbook(out)["BOQ"]
    assert ws["G3"].value == 6.5
    assert ws["H3"].value == '=IF(G3="","",E3*G3)'
    calculated = load_workbook(out, data_only=True)["BOQ"]
    assert calculated["H3"].value == 65  # the saved result, visible even where formulas never run
    assert calculated["H4"].value == 65  # subtotal


def test_review_data_and_download_use_default_rates_when_database_is_empty(monkeypatch, tmp_path):
    class EmptyStore:
        def load_rates(self):
            return []

    monkeypatch.setattr(main, "STORE", EmptyStore())
    matched = match_rows([ROW], main.all_rates())
    assert matched[0]["rate"] == 6.5

    monkeypatch.setitem(main.JOBS, "j1", {"name": "test", "rows": matched})
    monkeypatch.setattr(main, "STORE", None)
    monkeypatch.setattr(main, "WORK", tmp_path)
    client = TestClient(main.app)

    data = client.get("/api/tenders/j1").json()
    assert data["rows"][0]["rate"] == 6.5

    body = {"rows": [{"id": 0, "category": "Test", "description": ROW["description"], "qty": 10, "unit": "m2", "rate": 6.5}]}
    response = client.post("/api/tenders/j1/export", json=body)
    assert response.status_code == 200
    ws = load_workbook(BytesIO(response.content), data_only=True)["BOQ"]
    assert ws["H3"].value == 65 and ws["H4"].value == 65


@pytest.mark.skipif(not (TENDERS / "tachbrook.pdf").exists() or not (TENDERS / "dowell.pdf").exists(),
                    reason="sample PDFs are not in sample-data/tenders")
def test_same_file_name_overwrites_and_new_name_adds_an_entry(monkeypatch):
    monkeypatch.setattr(main, "STORE", None)
    monkeypatch.setattr(main, "JOBS", {})
    client = TestClient(main.app)

    def upload(file_name, source):
        with open(TENDERS / source, "rb") as f:
            return client.post("/api/tenders", files={"pdf": (file_name, f, "application/pdf")}).json()

    first = upload("tachbrook.pdf", "tachbrook.pdf")
    again = upload("Tachbrook.pdf", "tachbrook.pdf")  # same name, different capitals
    assert first["id"] == again["id"] and again["replaced"] is True
    assert len(client.get("/api/tenders").json()) == 1

    other = upload("dowell.pdf", "dowell.pdf")
    assert other["id"] != first["id"] and other["replaced"] is False
    assert len(client.get("/api/tenders").json()) == 2