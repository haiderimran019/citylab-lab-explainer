"""Comparing a report with an earlier one: facts only, same person only, same unit only."""

import re
from itertools import product

import pytest
from fastapi.testclient import TestClient

from app.compare import compare_test
from app.llm.base import LLMError
from app.main import app
from app.models import Source
from app.models import TestResult as Result  # Not named Test*, or pytest tries to collect it.
from app.ratelimit import limiter
from app.texts import COMPARE, COMPARE_REFUSED
from tests.fakes import FakeProvider

client = TestClient(app, raise_server_exceptions=False)

DIANA = "Name: Diana Prince\nAge: 41\nSex: Female\n"


def post(current: dict | str, earlier: dict | str, **params):
    """Compare two reports, each given as pasted text or as a request body part."""
    body = {k: {"report_text": v} if isinstance(v, str) else v for k, v in (("current", current), ("earlier", earlier))}
    return client.post("/api/compare", json=body, params=params)


def compare(current: dict | str, earlier: dict | str, **params) -> dict:
    response = post(current, earlier, **params)
    assert response.status_code == 200, response.text
    return response.json()


def only_test(current: str, earlier: str, **params) -> dict:
    (test,) = compare(DIANA + current, DIANA + earlier, **params)["compared"]
    return test


# --------------------------------------------------------------------------- facts


def test_stored_report_against_a_pasted_older_one() -> None:
    body = compare({"patient_id": "P004"}, DIANA + "Date: 2026-05-02\nHb: 12.4 g/dL\nPLT: 160 x10^3/uL\nTSH: 2.5 mIU/L")
    hb, platelets = body["compared"]
    assert (hb["name"], hb["earlier_value"], hb["current_value"], hb["difference"], hb["unit"]) == ("Hemoglobin", 12.4, 6.5, -5.9, "g/dL")
    assert (hb["earlier"]["status"], hb["current"]["status"]) == ("normal", "urgent")
    assert hb["change"] == "Went down by 5.9 g/dL. Moved from Normal to Urgent."
    assert (platelets["earlier_value"], platelets["difference"]) == (160000, -40000)  # 160 x10^3/uL, converted
    assert platelets["change"] == "Went down by 40,000 cells/mcL. Moved from Normal to Low."
    assert [t["name_in_report"] for t in body["only_in_earlier"]] == ["TSH"]
    assert body["only_in_current"] == [] and body["not_compared"] == []
    assert body["earlier"]["report_date"] == "2026-05-02" and body["current"]["report_date"] == "2026-11-13"
    assert body["same_person_confirmed"] is True
    assert body["urgent_banner"] and body["disclaimer"]


@pytest.mark.parametrize(
    "current, earlier, change",
    [
        ("Cholesterol: 190 mg/dL", "Cholesterol: 230 mg/dL", "Went down by 40 mg/dL. Moved from High to Normal."),
        ("FBS: 97 mg/dL", "FBS: 85 mg/dL", "Went up by 12 mg/dL. Normal in both reports."),
        ("FBS: 85 mg/dL", "FBS: 85 mg/dL", "The value did not change. Normal in both reports."),
        ("Urine pH: 5.5", "pH Level: 5.0", "Went up by 0.5. Normal in both reports."),
        ("Urine Protein: Negative", "Protein: Negative", "Negative in both reports. Normal in both reports."),
        ("Ferritin: 40 ng/mL", "Ferritin: 25 ng/mL", "Went up by 15 ng/mL. The status can't be compared, because the lab's files don't cover this result."),
    ],
)
def test_change_is_stated_as_facts(current: str, earlier: str, change: str) -> None:
    assert only_test(current, earlier)["change"] == change


def test_different_units_are_converted_before_comparing() -> None:
    test = only_test("FBS: 6.0 mmol/L", "FBS: 96.1 mg/dL")
    assert (test["earlier_value"], test["current_value"], test["difference"], test["unit"]) == (96.1, 108.1, 12.0, "mg/dL")
    assert "18.016" in test["current"]["converted"]["steps"]


def test_difference_has_no_float_noise() -> None:
    assert only_test("Hb: 15.1 g/dL", "Hb: 12.4 g/dL")["difference"] == 2.7


def test_a_shared_unit_the_lab_does_not_use_is_still_the_same_unit() -> None:
    test = only_test("Hemoglobin: 8.4 mmol/L", "Hemoglobin: 8.0 mmol/L")
    assert (test["difference"], test["unit"]) == (0.4, "mmol/L")


@pytest.mark.parametrize(
    "current, earlier, reason",
    [
        ("Hemoglobin: 13.5 g/dL", "Hemoglobin: 8.4 mmol/L", "units can't be converted"),
        ("Hemoglobin: 13.5 g/dL", "Hemoglobin: 13.5", "no unit"),
        ("Ferritin: 40 ng/mL", "Ferritin: 25 pmol/L", "units can't be converted"),
        ("TSH: 2.5 mIU/L", "TSH: <0.5 mIU/L", "not an exact number"),
        ("Urine Protein: 30 mg/dL", "Urine Protein: Negative", "not an exact number"),
        ("Hb: 13.5 g/dL\nHemoglobin: 12.9 g/dL", "Hb: 13.0 g/dL", "more than once"),
    ],
)
def test_what_cannot_be_compared_is_listed_with_the_reason(current: str, earlier: str, reason: str) -> None:
    body = compare(DIANA + current, DIANA + earlier)
    assert body["compared"] == []
    (skipped,) = body["not_compared"]
    assert reason in skipped["reason"]
    assert len(skipped["earlier"]) + len(skipped["current"]) == len(f"{current}\n{earlier}".splitlines())


def test_no_wording_ever_judges_a_change(rules) -> None:
    """Every status pair and direction, in both languages, plus every fixed sentence."""
    judging = re.compile(r"improv|better|worse|worry|good|bad|healthy|recover|deteriorat|disease|diagnos|بہتر|خراب|بیماری", re.IGNORECASE)
    statuses = ("normal", "low", "high", "urgent", "cannot_classify", "needs_info")

    def result(status: str, value: float) -> Result:
        return Result(name_in_report="ALT", canonical_name="ALT", value=value, unit="U/L", status=status, reason="", source=Source(file="f", line=1))

    for lang in ("en", "ur"):
        for before, now, value in product(statuses, statuses, (10, 20, 30)):
            assert not judging.search(compare_test("ALT", result(before, 20), result(now, value), rules, lang).change)
        assert not judging.search(" ".join(COMPARE[lang].values()))
        assert COMPARE[lang].keys() == COMPARE["en"].keys()


def test_urdu_text_keeps_numbers_and_units() -> None:
    change = only_test("FBS: 97 mg/dL", "FBS: 85 mg/dL", lang="ur")["change"]
    assert "\u206612 mg/dL\u2069" in change and "Went" not in change  # Isolated, so it is not shown as "mg/dL 12".


# --------------------------------------------------------------------------- same person only


@pytest.mark.parametrize(
    "header",
    [
        "Name: Nancy Drew\n",
        "Name: Diana Princess\n",
        "Name: Diana Prince\nMRN: CLD-P999-0001\n",
        "Name: Nancy Drew\nMRN: CLD-P004-9942\n",
        "MRN: CLD-P014-9942\n",
    ],
)
@pytest.mark.parametrize("lang", ["en", "ur"])
def test_reports_of_different_patients_are_refused(header: str, lang: str) -> None:
    response = post({"patient_id": "P004"}, header + "Hb: 12.4 g/dL", lang=lang)
    assert (response.status_code, response.json()["code"]) == (422, "different_patients")
    assert response.json()["error"] == COMPARE_REFUSED["different_patients"][lang]
    assert "Privacy" in response.json()["error"]
    assert "Nancy" not in response.text and "Diana" not in response.text and "12.4" not in response.text


def test_two_stored_patients_are_refused() -> None:
    assert post({"patient_id": "P004"}, {"patient_id": "P011"}).json()["code"] == "different_patients"


@pytest.mark.parametrize("header", ["Name: diana  PRINCE\n", "Name: Prince, Diana\n", "Name: Ms. Diana Prince\n", "MRN: cld-p004-9942\n"])
def test_the_same_person_written_differently_is_accepted(header: str) -> None:
    assert compare({"patient_id": "P004"}, header + "Hb: 12.4 g/dL")["same_person_confirmed"] is True


def test_a_report_without_a_name_is_compared_but_marked_unconfirmed() -> None:
    assert compare({"patient_id": "P004"}, "Age: 41\nSex: Female\nHb: 12.4 g/dL")["same_person_confirmed"] is False


def test_a_pasted_report_can_be_compared_with_the_stored_one() -> None:
    body = compare(DIANA + "Date: 2026-12-01\nHb: 11.0 g/dL", {"patient_id": "P004"})
    assert body["compared"][0]["change"] == "Went up by 4.5 g/dL. Moved from Urgent to Low."
    assert body["urgent_banner"] is None  # Only the older report was urgent.


def test_a_different_sex_is_refused() -> None:
    response = post({"patient_id": "P004"}, "Name: Diana Prince\nSex: Male\nHb: 12.4 g/dL")
    assert (response.status_code, response.json()["code"]) == (422, "details_conflict")


# --------------------------------------------------------------------------- order


def test_the_same_stored_report_is_refused() -> None:
    assert post({"patient_id": "P004"}, {"patient_id": "p004"}).json()["code"] == "same_report"


def test_an_earlier_report_with_a_later_date_is_refused() -> None:
    assert post({"patient_id": "P004"}, DIANA + "Date: 2026-12-01\nHb: 12.4 g/dL").json()["code"] == "wrong_order"


@pytest.mark.parametrize("written", ["13/12/2026", "03/04/2027", "[DATA CORRUPTED]", "soon"])
def test_a_date_that_could_be_misread_is_ignored(written: str) -> None:
    body = compare({"patient_id": "P004"}, DIANA + f"Date: {written}\nHb: 12.4 g/dL")
    assert body["earlier"]["report_date"] is None and len(body["compared"]) == 1


# --------------------------------------------------------------------------- missing details, AI, errors


def test_missing_sex_is_asked_for_and_never_copied_from_the_other_report() -> None:
    older = "Name: Laura Croft\nAge: 31\nSex: Female\nAST: 40 U/L"
    body = compare({"patient_id": "P012"}, older)
    assert (body["current"]["missing_info"], body["earlier"]["missing_info"]) == (["sex"], [])
    assert "Male or Female" in body["current"]["ask_message"]
    (ast,) = body["compared"]
    assert ast["difference"] == 4 and ast["change"].endswith("until the age or sex is known.")
    answered = compare({"patient_id": "P012", "sex": "Female"}, older)
    assert answered["current"]["missing_info"] == []
    assert answered["compared"][0]["change"] == "Went up by 4 U/L. Moved from Normal to High."


def test_details_can_be_given_for_the_earlier_report_too() -> None:
    older = {"report_text": "Name: Diana Prince\nHb: 12.4 g/dL", "age": 41, "sex": "Female"}
    body = compare({"patient_id": "P004"}, older)
    assert body["earlier"]["missing_info"] == [] and body["compared"][0]["earlier"]["status"] == "normal"


def test_statuses_cannot_be_sent_in() -> None:
    older = {"report_text": DIANA + "Hb: 12.4 g/dL", "results": [{"status": "urgent"}]}
    assert compare({"patient_id": "P004"}, older)["compared"][0]["earlier"]["status"] == "normal"


def test_no_ai_is_used_for_known_layouts_and_there_is_no_limit(use_provider, monkeypatch) -> None:
    fake = use_provider(FakeProvider(LLMError("server", "should not be called")))
    monkeypatch.setattr(limiter, "limit", 1)
    for _ in range(3):
        compare({"patient_id": "P004"}, DIANA + "Hb: 12.4 g/dL")
    assert fake.calls == []


def test_an_unknown_layout_is_read_by_ai_and_counts_towards_the_limit(use_provider, monkeypatch) -> None:
    use_provider(FakeProvider('{"tests": [{"name": "Hb", "value": "12.4", "unit": "g/dL"}]}'))
    monkeypatch.setattr(limiter, "limit", 1)
    older = "Her haemoglobin came back at 12.4 g/dL"
    assert compare({"patient_id": "P004"}, older)["compared"][0]["earlier"]["extracted_by"] == "llm"
    assert post({"patient_id": "P004"}, older).status_code == 429


@pytest.mark.parametrize(
    "current, earlier, status, code",
    [
        ({"patient_id": "P999"}, "Hb: 12 g/dL", 404, "not_found"),
        ({"patient_id": "P004"}, {}, 422, "invalid_input"),
        ({"patient_id": "P004"}, "nothing to see here", 422, "no_tests_found"),
        ({"patient_id": "P004"}, {"report_text": "Hb: 12 g/dL", "age": 900}, 422, "invalid_input"),
    ],
)
def test_errors_are_friendly(current, earlier, status: int, code: str) -> None:
    response = post(current, earlier)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert "Traceback" not in response.text
