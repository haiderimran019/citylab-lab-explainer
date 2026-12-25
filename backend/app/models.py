"""Pydantic models shared by the pipeline and the API (see documents/CONTRACT.md)."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

Status = Literal["normal", "low", "high", "urgent", "cannot_classify", "needs_info"]
Sex = Literal["Male", "Female"]
MissingField = Literal["age", "sex"]
Lang = Literal["en", "ur"]
ExportFormat = Literal["fhir", "csv"]


def normalize_sex(value: str | None) -> Sex | None:
    """Map 'male'/'M'/'female'/'F' (any case) to 'Male'/'Female'; anything else to None."""
    lowered = (value or "").strip().lower()
    if lowered in {"male", "m"}:
        return "Male"
    if lowered in {"female", "f"}:
        return "Female"
    return None


def _sex_input(value: object) -> Sex | None:
    """Accept 'female', 'F', 'Male'… from clients; reject anything else with a clear message."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    sex = normalize_sex(value) if isinstance(value, str) else None
    if sex is None:
        raise ValueError("sex must be Male or Female")
    return sex


SexInput = Annotated[Sex | None, BeforeValidator(_sex_input)]
"""A user-supplied sex override: case-insensitive, 'M'/'F' allowed, blank = not given."""


class Source(BaseModel):
    """Where a fact came from: a file name and a 1-based line number (0 = not line-based)."""

    file: str
    line: int


class Conversion(BaseModel):
    """A unit conversion applied before comparing, with the math spelled out."""

    value: int | float
    unit: str
    steps: str


class RangeUsed(BaseModel):
    """The reference range a result was compared against."""

    low: int | float | None
    high: int | float | None
    text: str | None = None
    unit: str | None
    sex: str
    age_min: int
    age_max: int
    source_file: str


class TestResult(BaseModel):
    """One test line from a report, fully classified."""

    name_in_report: str
    canonical_name: str | None
    alias_note: str | None = None
    value: int | float | str
    unit: str | None
    converted: Conversion | None = None
    range: RangeUsed | None = None
    status: Status
    is_urgent: bool = False
    urgent_rule: str | None = None
    reason: str
    explanation: str | None = None
    source: Source
    extracted_by: Literal["regex", "llm"] = "regex"


class Patient(BaseModel):
    """Demographics of the patient a report belongs to. Unknown values are None."""

    id: str
    name: str | None
    age: int | None
    sex: Sex | None
    mrn: str | None
    file: str


class PatientSummary(Patient):
    """A row in the patient list."""

    test_count: int


class GeneratedBy(BaseModel):
    """Which provider and model actually wrote the explanation text."""

    provider: str
    model: str


class Analysis(BaseModel):
    """Full analysis of one report.

    `summary`, `doctor_questions`, `generated_by` and each result's `explanation` are null
    when the analysis was requested with `explain=false` (statuses only).
    """

    patient: Patient
    results: list[TestResult]
    missing_info: list[MissingField] = Field(default_factory=list)
    ask_message: str | None = None
    urgent_banner: str | None = None
    doctor_questions: list[str] | None = None
    summary: str | None = None
    disclaimer: str
    generated_by: GeneratedBy | None = None


class AnalyzeRequest(BaseModel):
    """Body of POST /api/analyze."""

    report_text: str = Field(min_length=1, max_length=200_000)
    age: int | None = Field(default=None, ge=0, le=130)
    sex: SexInput = None


class ReportRef(BaseModel):
    """Points at one report: a stored patient or pasted text, plus any age/sex the user filled in."""

    patient_id: str | None = None
    report_text: str | None = Field(default=None, max_length=200_000)
    age: int | None = Field(default=None, ge=0, le=130)
    sex: SexInput = None


class ExportRequest(ReportRef):
    """Body of POST /api/export. The report is classified again, so statuses can't be sent in."""


class CompareRequest(BaseModel):
    """Body of POST /api/compare. Both reports are classified again, so statuses can't be sent in."""

    current: ReportRef
    earlier: ReportRef


class ComparedReport(BaseModel):
    """One side of a comparison: whose report it is, its date, and the age/sex it still needs."""

    patient: Patient
    report_date: date | None
    missing_info: list[MissingField]
    ask_message: str | None


class ComparedTest(BaseModel):
    """A test found in both reports. Both values and the difference are in `unit`.

    `difference` is current minus earlier, or null for results in words such as 'Negative'.
    """

    name: str
    earlier: TestResult
    current: TestResult
    unit: str | None
    earlier_value: int | float | str
    current_value: int | float | str
    difference: int | float | None
    change: str


class UncomparedTest(BaseModel):
    """A test found in both reports whose values can't be compared, with the reason."""

    name: str
    earlier: list[TestResult]
    current: list[TestResult]
    reason: str


class Comparison(BaseModel):
    """Reply of POST /api/compare. `same_person_confirmed` is false when the reports share no name or MRN to check."""

    earlier: ComparedReport
    current: ComparedReport
    same_person_confirmed: bool
    compared: list[ComparedTest]
    not_compared: list[UncomparedTest]
    only_in_earlier: list[TestResult]
    only_in_current: list[TestResult]
    urgent_banner: str | None
    disclaimer: str


class ChatRequest(ReportRef):
    """Body of POST /api/chat."""

    message: str = Field(min_length=1, max_length=2_000)


class ChatResponse(BaseModel):
    """Reply of POST /api/chat."""

    reply: str
    refused: bool
    sources: list[Source]
    generated_by: GeneratedBy | None = None


class ExplainRequest(BaseModel):
    """Body of POST /api/explain: an Analysis previously returned with `explain=false`."""

    analysis: Analysis


class ExplainResponse(BaseModel):
    """Plain-language text for an Analysis. Keys of `explanations` are canonical names
    (or the report's own name when a test has no canonical name)."""

    summary: str
    explanations: dict[str, str]
    doctor_questions: list[str]
    generated_by: GeneratedBy


class UploadResponse(BaseModel):
    """Reply of POST /api/upload. The text is NOT classified yet: the user confirms it first."""

    report_text: str
    extracted_by: str
    warnings: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Reply of GET /api/health. Never contains keys. Stats are computed from today's usage log (UTC)."""

    status: Literal["ok"]
    provider: str
    model: str
    rules_loaded: bool
    patients: int
    cache_size: int = 0
    llm_calls_today: int = 0
    fallbacks_today: int = 0
    avg_latency_ms: int | None = None


class RuleRange(BaseModel):
    """A reference range as shown in GET /api/rules."""

    test: str
    sex: str
    age_min: int
    age_max: int
    low: int | float | None
    high: int | float | None
    text: str | None = None
    unit: str | None
    source_file: str


class RuleUrgent(BaseModel):
    """An urgent threshold as shown in GET /api/rules."""

    test: str
    op: Literal["<=", ">="]
    value: int | float
    unit: str


class RulesResponse(BaseModel):
    """Reply of GET /api/rules."""

    aliases: dict[str, str]
    ranges: list[RuleRange]
    urgent: list[RuleUrgent]
    edge_rule: str


class ErrorResponse(BaseModel):
    """Every error the API returns has this shape."""

    error: str
    code: str
    request_id: str | None = None
    retry_after: int | None = None
