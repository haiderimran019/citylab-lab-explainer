"""Export classified results for other systems: a FHIR R4 Bundle (the hospital data standard) or CSV.

Only what the code decided is exported. AI-written text is left out on purpose.

A LOINC code says exactly what was measured, including the kind of unit, so a code is added only when
the test is known and its unit matches. Otherwise the test keeps the name printed in the report.
"""

import csv
import io
import json
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.models import Analysis, RangeUsed, TestResult

Json = dict[str, Any]
Export = tuple[str, str, str]
"""File content, media type and file extension."""

LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
TERMINOLOGY = "http://terminology.hl7.org/CodeSystem"

CODES: dict[str, tuple[str, str, str | None]] = {
    "Hemoglobin": ("718-7", "Hemoglobin [Mass/volume] in Blood", "g/dL"),
    "White Blood Cell Count": ("26464-8", "Leukocytes [#/volume] in Blood", "cells/mcL"),
    "Red Blood Cell Count": ("26453-1", "Erythrocytes [#/volume] in Blood", "cells/mcL"),
    "Platelet Count": ("26515-7", "Platelets [#/volume] in Blood", "cells/mcL"),
    "ALT": ("1742-6", "Alanine aminotransferase [Enzymatic activity/volume] in Serum or Plasma", "U/L"),
    "AST": ("1920-8", "Aspartate aminotransferase [Enzymatic activity/volume] in Serum or Plasma", "U/L"),
    "Fasting Blood Sugar": ("1558-6", "Fasting glucose [Mass/volume] in Serum or Plasma", "mg/dL"),
    "Cholesterol": ("2093-3", "Cholesterol [Mass/volume] in Serum or Plasma", "mg/dL"),
    "TSH": ("3016-3", "Thyrotropin [Units/volume] in Serum or Plasma", "mIU/L"),
    "Urine pH": ("2756-5", "pH of Urine", None),
    "Urine Protein": ("2887-8", "Protein [Presence] in Urine", None),
}
"""Canonical name -> LOINC code, its official name, and the unit it is valid for in the lab's files."""

UCUM_UNITS = {
    "g/dL": "g/dL", "mg/dL": "mg/dL", "U/L": "U/L", "mIU/L": "m[IU]/L", "cells/mcL": "/uL", "mmol/L": "mmol/L", "ng/mL": "ng/mL",
}


def used_value(result: TestResult) -> tuple[int | float | str, str | None]:
    """The value and unit that were compared with the range (after any unit conversion)."""
    return (result.converted.value, result.converted.unit) if result.converted else (result.value, result.unit)


def loinc(result: TestResult) -> tuple[str, str] | None:
    """The LOINC code and name, or None when the test or its unit doesn't match one exactly."""
    known = CODES.get(result.canonical_name or "")
    return known[:2] if known and known[2] == used_value(result)[1] else None


def interpretation(result: TestResult) -> tuple[str, str] | None:
    """HL7 flag for a status. None when the app did not classify the result."""
    if result.status == "urgent":
        # Every urgent limit is one-sided. The range says which side when there is one, else the rule's words do.
        value, limit = used_value(result)[0], result.range
        low = value < limit.low if limit and limit.low is not None and not isinstance(value, str) else "less than" in (result.urgent_rule or "")
        return ("LL", "Critical low") if low else ("HH", "Critical high")
    if result.status == "high" and isinstance(result.value, str):
        return "A", "Abnormal"
    return {"normal": ("N", "Normal"), "low": ("L", "Low"), "high": ("H", "High")}.get(result.status)


def _coding(system: str, code: str, display: str) -> Json:
    return {"system": system, "code": code, "display": display}


def _quantity(value: int | float, unit: str | None) -> Json:
    quantity: Json = {"value": value}
    if unit:
        quantity["unit"] = unit
        if unit in UCUM_UNITS:
            quantity |= {"system": UCUM, "code": UCUM_UNITS[unit]}
    return quantity


def _reference_range(used: RangeUsed) -> Json:
    out: Json = {}
    if used.low is not None:
        out["low"] = _quantity(used.low, used.unit)
    if used.high is not None:
        out["high"] = _quantity(used.high, used.unit)
    if used.sex != "All":
        code = used.sex.lower()
        out["appliesTo"] = [{"coding": [_coding("http://hl7.org/fhir/administrative-gender", code, used.sex)], "text": used.sex}]
    years = {"unit": "years", "system": UCUM, "code": "a"}
    out["age"] = {"low": {"value": used.age_min, **years}, "high": {"value": used.age_max, **years}}
    out["text"] = f"{used.text or ''} (from {used.source_file})".strip()
    return out


def _observation(result: TestResult, subject: Json) -> Json:
    value, unit = used_value(result)
    code: Json = {"text": result.name_in_report}
    if found := loinc(result):
        code["coding"] = [_coding(LOINC, *found)]
    notes = [result.reason, f"Read from {result.source.file}" + (f", line {result.source.line}." if result.source.line else " by AI. Check it against the report.")]
    if result.converted:
        notes.insert(0, f"Reported as {result.value} {result.unit}. {result.converted.steps}")
    observation: Json = {
        "resourceType": "Observation",
        "status": "unknown",  # The reports don't say whether a result is preliminary or final.
        "category": [{"coding": [_coding(f"{TERMINOLOGY}/observation-category", "laboratory", "Laboratory")]}],
        "code": code,
        "subject": subject,
        "note": [{"text": text} for text in notes],
    }
    if isinstance(value, str):
        observation["valueString"] = value
    else:
        observation["valueQuantity"] = _quantity(value, unit)
    if flag := interpretation(result):
        observation["interpretation"] = [{"coding": [_coding(f"{TERMINOLOGY}/v3-ObservationInterpretation", *flag)]}]
    if result.range:
        observation["referenceRange"] = [_reference_range(result.range)]
    return observation


def to_fhir(analysis: Analysis) -> Export:
    """A FHIR R4 collection: the patient, a report, and one observation per test."""
    patient = analysis.patient
    # The same report always gets the same ids, so importing it twice doesn't create new records. A report with
    # no name or MRN gets random ids: two people can have the same numbers and must not be merged.
    tests = [[r.name_in_report, r.value, r.unit, r.source.line] for r in analysis.results]
    seed = json.dumps([patient.file, patient.mrn, patient.name, tests]) if patient.mrn or patient.name else str(uuid4())

    def urn(part: str) -> str:
        return f"urn:uuid:{uuid5(NAMESPACE_URL, f'citylab/{seed}/{part}')}"

    subject = {"reference": urn("patient")}
    person: Json = {"resourceType": "Patient"}
    if patient.mrn:
        person["identifier"] = [{"type": {"coding": [_coding(f"{TERMINOLOGY}/v2-0203", "MR", "Medical record number")]}, "value": patient.mrn}]
    if patient.name:
        person["name"] = [{"text": patient.name}]
    if patient.sex:
        person["gender"] = patient.sex.lower()

    observations = [_observation(r, subject) for r in analysis.results]
    if patient.age is not None:  # The ranges depend on it, and the reports give an age, not a birth date.
        observations.append({
            "resourceType": "Observation", "status": "unknown", "code": {"coding": [_coding(LOINC, "30525-0", "Age")], "text": "Age"},
            "subject": subject, "valueQuantity": {"value": patient.age, "unit": "years", "system": UCUM, "code": "a"},
        })
    urls = [urn(f"observation/{i}") for i in range(len(observations))]
    report: Json = {
        "resourceType": "DiagnosticReport",
        "status": "unknown",
        "category": [{"coding": [_coding(f"{TERMINOLOGY}/v2-0074", "LAB", "Laboratory")]}],
        "code": {"coding": [_coding(LOINC, "11502-2", "Laboratory report")]},
        "subject": subject,
        "result": [{"reference": url} for url in urls],
    }
    entries = [(urn("patient"), person), (urn("report"), report), *zip(urls, observations, strict=True)]
    bundle = {"resourceType": "Bundle", "type": "collection", "entry": [{"fullUrl": url, "resource": resource} for url, resource in entries]}
    return json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", "application/fhir+json", "fhir.json"


COLUMNS = [
    "patient_id", "test", "name_in_report", "loinc", "value", "unit", "value_compared", "unit_compared",
    "range_low", "range_high", "range_text", "status", "reason", "source_file", "source_line",
]


def _safe(value: object) -> object:
    """Text starting with = + - or @ would run as a formula when the file is opened in Excel."""
    return f"'{value}" if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def to_csv(analysis: Analysis) -> Export:
    """One row per test, in the report's order."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for r in analysis.results:
        code, (value, unit), used = loinc(r), used_value(r), r.range
        writer.writerow([_safe(cell) for cell in (
            analysis.patient.id, r.canonical_name, r.name_in_report, code and code[0], r.value, r.unit, value, unit,
            used and used.low, used and used.high, used and used.text, r.status, r.reason, r.source.file, r.source.line or None,
        )])
    return "\ufeff" + out.getvalue(), "text/csv; charset=utf-8", "csv"
