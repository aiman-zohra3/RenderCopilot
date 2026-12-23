from io import BytesIO

from openpyxl import load_workbook
from fastapi.testclient import TestClient

from backend.app import main
from backend.app.services.export.excel_export import export_boq
from backend.app.services.rate_matching.matcher import load_rates, match_rows


def test_rates_are_loaded_into_export_and_amounts_recalculate(tmp_path):
    rates = load_rates(main.RATES_FILE)
    row = {
        "page": 1,
        "ref": "1",
        "description": "Prepare existing grass surface by removal of turf and topsoil",
        "item_type": "measured",
        "quantity": 10,
        "unit": "m2",
        "category": "Test",
        "sub_category": "",
    }
    matched = match_rows([row], rates)
    output = tmp_path / "boq.xlsx"

    export_boq(matched, output)

    worksheet = load_workbook(output, data_only=False)["BOQ"]
    assert worksheet["G3"].value == 6.5
    assert worksheet["H3"].value == '=IF(G3="","",E3*G3)'
    workbook = worksheet.parent
    assert workbook.calculation.fullCalcOnLoad

    calculated = load_workbook(output, data_only=True)["BOQ"]
    assert calculated["H3"].value == 65
    assert calculated["H4"].value == 65


def test_review_and_download_use_bundled_rates_when_store_is_empty(monkeypatch, tmp_path):
    class EmptyStore:
        def load_rates(self):
            return []

    monkeypatch.setattr(main, "STORE", EmptyStore())
    row = {
        "page": 1,
        "ref": "1",
        "description": "Prepare existing grass surface by removal of turf and topsoil",
        "item_type": "measured",
        "quantity": 10,
        "unit": "m2",
        "category": "Test",
        "sub_category": "",
    }
    matched = match_rows([row], main.all_rates())
    assert matched[0]["rate"] == 6.5

    job = "rate-regression"
    monkeypatch.setitem(main.JOBS, job, {"name": "test", "rows": matched})
    client = TestClient(main.app)
    review_response = client.get(f"/api/tenders/{job}")
    assert review_response.status_code == 200
    assert review_response.json()["rows"][0]["rate"] == 6.5

    monkeypatch.setattr(main, "STORE", None)
    monkeypatch.setattr(main, "WORK", tmp_path)
    request = {
        "rows": [{
            "id": 0,
            "category": "Test",
            "description": row["description"],
            "qty": 10,
            "unit": "m2",
            "rate": 6.5,
        }]
    }
    response = client.post(f"/api/tenders/{job}/export", json=request)
    assert response.status_code == 200

    workbook = load_workbook(BytesIO(response.content), data_only=True)
    worksheet = workbook["BOQ"]
    assert worksheet["H3"].value == 65
    assert worksheet["H4"].value == 65
