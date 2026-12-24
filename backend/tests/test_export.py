"""The FHIR and CSV exports."""

import csv
import io

import pytest
from app.config import settings
from app.corpus import corpus
from app.export import CODES, LOINC, _safe
from app.main import app
from app.pipeline.rules import load_rules
from fastapi.testclient import TestClient
from fhir.resources.R4B.bundle import Bundle

client = TestClient(app, raise_server_exceptions=False)
PASTE = "Hemoglobin: 6.0 g/dL"


def export(format: str = "fhir", **body):
    response = client.post(f"/api/export?format={format}", json=body)
    assert response.status_code == 200, response.text
    return response


def observations(**body) -> dict[str, dict]:
    entries = export(**body).json()["entry"]
    return {e["resource"]["code"]["text"]: e["resource"] for e in entries if e["resource"]["resourceType"] == "Observation"}


def code(observation: dict) -> str | None:
    return next((c["code"] for c in observation["code"].get("coding", []) if c["system"] == LOINC), None)


def flag(observation: dict) -> str | None:
    return observation["interpretation"][0]["coding"][0]["code"] if "interpretation" in observation else None


@pytest.mark.parametrize("patient_id", list(corpus()))
def test_every_sample_report_is_valid_fhir_and_complete(patient_id: str) -> None:
    body = export(patient_id=patient_id).json()
    Bundle.model_validate(body)  # structure and data types of FHIR R4B, which match R4 for these resources
    urls = [e["fullUrl"] for e in body["entry"]]
    report = next(e["resource"] for e in body["entry"] if e["resource"]["resourceType"] == "DiagnosticReport")
    assert len(set(urls)) == len(urls)
    assert {r["reference"] for r in report["result"]} == set(urls[2:])
    assert len(corpus()[patient_id].parsed.tests) == sum("category" in e["resource"] for e in body["entry"][2:])


def test_flags_match_the_statuses() -> None:
    diana = observations(patient_id="P004")
    assert (flag(diana["Hemoglobin"]), flag(diana["Platelet Count"])) == ("LL", "L")
    assert flag(observations(patient_id="P013")["Fasting Blood Sugar"]) == "HH"
    assert flag(observations(patient_id="P002")["SGPT"]) == "N"
    assert flag(observations(patient_id="P009")["ALT"]) == "H"


def test_urgent_direction_is_right_even_without_a_range() -> None:
    """With no age there is no range, but the urgent limit still applies."""
    assert flag(observations(report_text=PASTE)["Hemoglobin"]) == "LL"
    assert flag(observations(report_text="Fasting Blood Sugar: 400 mg/dL")["Fasting Blood Sugar"]) == "HH"


def test_unclassified_results_get_no_flag_and_unknown_tests_no_code() -> None:
    ferritin = observations(patient_id="P006")["Serum Ferritin"]
    assert flag(ferritin) is None and code(ferritin) is None
    ast = observations(patient_id="P012")["AST"]
    assert flag(ast) is None and code(ast) == "1920-8"
    assert flag(observations(patient_id="P012", sex="Female")["AST"]) == "H"


def test_converted_value_is_exported_in_the_unit_its_code_means() -> None:
    sugar = observations(patient_id="P005")["Fasting Blood Sugar"]
    assert (code(sugar), sugar["valueQuantity"]["value"], sugar["valueQuantity"]["code"]) == ("1558-6", 108.1, "mg/dL")
    assert "6.0 mmol/L" in sugar["note"][0]["text"]


def test_no_code_when_the_unit_does_not_match() -> None:
    odd = observations(report_text="Hemoglobin: 8.4 mmol/L")["Hemoglobin"]
    assert code(odd) is None and flag(odd) is None


def test_every_test_with_a_range_has_a_code_for_the_same_unit() -> None:
    """If the lab adds a test or changes a unit, this says the code table needs a look."""
    for r in load_rules(settings.data_dir).ranges:
        assert CODES[r.test][2] == r.unit, r.test


def test_ids_are_stable_for_a_known_patient_and_never_shared_by_unnamed_ones() -> None:
    def ids(**body) -> set[str]:
        return {e["fullUrl"] for e in export(**body).json()["entry"]}

    assert ids(patient_id="P014") == ids(patient_id="P014")
    assert not ids(report_text=PASTE) & ids(report_text=PASTE)


def test_csv_has_one_row_per_test_and_says_where_it_came_from() -> None:
    response = export("csv", patient_id="P004")
    assert response.headers["content-disposition"] == 'attachment; filename="lab-results-P004.csv"'
    rows = list(csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))))
    assert [(r["test"], r["status"], r["loinc"], r["source_line"]) for r in rows] == [
        ("Hemoglobin", "urgent", "718-7", "12"), ("Platelet Count", "low", "26515-7", "13"),
    ]


def test_text_that_looks_like_a_formula_is_made_safe() -> None:
    assert _safe("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert (_safe(-5), _safe("Hemoglobin"), _safe(None)) == (-5, "Hemoglobin", None)


def test_no_ai_text_is_exported_and_statuses_cannot_be_sent_in() -> None:
    body = {"patient_id": "P009", "results": [{"status": "normal"}], "summary": "all fine"}
    text = export(**body).text
    assert "all fine" not in text and '"H"' in text


def test_errors() -> None:
    assert client.post("/api/export", json={}).status_code == 422
    assert client.post("/api/export", json={"patient_id": "P999"}).status_code == 404
    assert client.post("/api/export?format=pdf", json={"patient_id": "P004"}).status_code == 422
