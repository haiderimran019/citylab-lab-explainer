"""Compare a report with an earlier one of the same person. Plain code, no AI.

Only facts are given: the difference in one shared unit, and the status before and after. Nothing here says
whether a change is good or bad, because that is for a doctor to judge.

* Reports of different patients are refused (Safety Rule 1).
* Values are compared only when both can be put in the same unit with the explicit conversion table.
* Missing age or sex is asked for, never copied from the other report.
"""

import re
from decimal import Decimal

from app.analysis import classify_parsed, resolve_report
from app.config import settings
from app.errors import AppError
from app.models import Analysis, CompareRequest, ComparedReport, ComparedTest, Comparison, Lang, ReportRef, TestResult, UncomparedTest
from app.pipeline.normalize import UnitConversionError, convert, format_number, unit_key
from app.pipeline.parse import ParsedReport
from app.pipeline.rules import Rules, load_rules
from app.texts import COMPARE, COMPARE_REFUSED, STATUS_NAME

Value = int | float | str

_TITLES = {"mr", "mrs", "ms", "miss", "dr"}


# --------------------------------------------------------------------------- same person?


def _refuse(code: str, lang: Lang) -> AppError:
    return AppError(422, code, COMPARE_REFUSED[code][lang])


def _name_key(name: str | None) -> list[str]:
    """'Prince, Diana' and 'Ms Diana Prince' → the same key. Spelling differences are not forgiven."""
    return sorted(set(re.findall(r"\w+", (name or "").casefold())) - _TITLES)


def confirm_same_person(earlier: Analysis, current: Analysis, lang: Lang) -> bool:
    """Refuse reports of different patients. False when there is no shared name or MRN to check."""
    a, b = earlier.patient, current.patient
    names = (_name_key(a.name), _name_key(b.name))
    mrns = ((a.mrn or "").casefold(), (b.mrn or "").casefold())
    for left, right in (names, mrns):
        if left and right and left != right:
            raise _refuse("different_patients", lang)
    if a.sex and b.sex and a.sex != b.sex:
        raise _refuse("details_conflict", lang)
    return all(names) or all(mrns)


# --------------------------------------------------------------------------- one test


def _in_unit(result: TestResult, unit: str | None) -> Value:
    """The result's value in `unit`. Raises UnitConversionError when no listed conversion fits."""
    conversion = convert(result.value, result.unit, unit, result.canonical_name or "")
    return conversion.value if conversion else result.value


def _same_unit(earlier: TestResult, current: TestResult, rules: Rules) -> tuple[Value, Value, str | None] | None:
    """Both values in the lab's own unit for the test, else in the unit both reports share, else None."""
    ranges = rules.ranges_for(current.canonical_name) if current.canonical_name else []
    if ranges:
        try:
            return _in_unit(earlier, ranges[0].unit), _in_unit(current, ranges[0].unit), ranges[0].unit
        except UnitConversionError:
            pass
    if earlier.unit and current.unit and unit_key(earlier.unit) == unit_key(current.unit):
        return earlier.value, current.value, current.unit
    return None


def _difference(earlier: int | float, current: int | float) -> int | float:
    """Current minus earlier without float noise: 15.1 - 12.4 is 2.7, not 2.6999999999999993."""
    exact = Decimal(str(current)) - Decimal(str(earlier))
    return int(exact) if isinstance(earlier, int) and isinstance(current, int) else float(exact)


def _ltr(text: object, lang: Lang) -> str:
    """Keep '5.9 g/dL' in reading order inside Urdu, which runs right to left (Unicode isolate marks)."""
    return f"\u2066{text}\u2069" if lang == "ur" else str(text)


def _status_change(earlier: TestResult, current: TestResult, lang: Lang) -> str:
    """'Moved from High to Normal.', or why there is no status to compare."""
    words, names = COMPARE[lang], STATUS_NAME[lang]
    for undecided in ("needs_info", "cannot_classify"):
        if undecided in (earlier.status, current.status):
            return words[undecided]
    key = "status_same" if earlier.status == current.status else "moved"
    return words[key].format(earlier=names[earlier.status], current=names[current.status])


def _is_word(result: TestResult) -> bool:
    """A result such as 'Negative'. A bound such as '<0.5' is text too, but it stands for a number."""
    return isinstance(result.value, str) and result.value[:1].isalpha()


def compare_test(name: str, earlier: TestResult, current: TestResult, rules: Rules, lang: Lang = "en") -> ComparedTest | UncomparedTest:
    """The facts about one test found once in each report."""
    words = COMPARE[lang]

    def not_compared(reason: str, left: object, right: object) -> UncomparedTest:
        return UncomparedTest(name=name, earlier=[earlier], current=[current], reason=words[reason].format(earlier=_ltr(left, lang), current=_ltr(right, lang)))

    def compared(left: Value, right: Value, unit: str | None, difference: int | float | None, fact: str) -> ComparedTest:
        return ComparedTest(
            name=name, earlier=earlier, current=current, unit=unit, earlier_value=left, current_value=right,
            difference=difference, change=f"{fact} {_status_change(earlier, current, lang)}",
        )

    if _is_word(earlier) and _is_word(current):
        key = "text_same" if earlier.value == current.value else "text_changed"
        return compared(earlier.value, current.value, None, None, words[key].format(earlier=_ltr(earlier.value, lang), current=_ltr(current.value, lang)))
    if isinstance(earlier.value, str) or isinstance(current.value, str):
        return not_compared("not_exact", earlier.value, current.value)
    shared = _same_unit(earlier, current, rules)
    if shared is None:
        return not_compared("units", earlier.unit or words["no_unit"], current.unit or words["no_unit"])
    left, right, unit = shared
    difference = _difference(left, right)
    size = abs(difference)
    amount = f"{f'{size:,}' if isinstance(size, int) else format_number(size)} {unit or ''}".strip()
    key = "up" if difference > 0 else "down" if difference < 0 else "same"
    return compared(left, right, unit, difference, words[key].format(amount=_ltr(amount, lang)))


# --------------------------------------------------------------------------- whole reports


def _by_test(results: list[TestResult]) -> dict[str, list[TestResult]]:
    """Results grouped by canonical name (or the printed name when the test is unknown), in report order."""
    groups: dict[str, list[TestResult]] = {}
    for r in results:
        groups.setdefault((r.canonical_name or r.name_in_report).casefold(), []).append(r)
    return groups


def compare_analyses(
    earlier: Analysis, current: Analysis, rules: Rules, lang: Lang = "en"
) -> tuple[list[ComparedTest], list[UncomparedTest], list[TestResult], list[TestResult]]:
    """(compared, not compared, only in the earlier report, only in the current report)."""
    old, new = _by_test(earlier.results), _by_test(current.results)
    compared: list[ComparedTest] = []
    skipped: list[UncomparedTest] = []
    for key, now in new.items():
        if key not in old:
            continue
        before, name = old[key], now[0].canonical_name or now[0].name_in_report
        if len(before) > 1 or len(now) > 1:
            skipped.append(UncomparedTest(name=name, earlier=before, current=now, reason=COMPARE[lang]["repeated"]))
            continue
        outcome = compare_test(name, before[0], now[0], rules, lang)
        (compared if isinstance(outcome, ComparedTest) else skipped).append(outcome)
    return (
        compared, skipped,
        [r for key, group in old.items() if key not in new for r in group],
        [r for key, group in new.items() if key not in old for r in group],
    )


def _side(parsed: ParsedReport, analysis: Analysis) -> ComparedReport:
    return ComparedReport(
        patient=analysis.patient, report_date=parsed.report_date,
        missing_info=analysis.missing_info, ask_message=analysis.ask_message,
    )


def compare_reports(request: CompareRequest, lang: Lang = "en") -> Comparison:
    """Read and classify both reports, check they are the same person's, then compare them test by test."""

    def load(ref: ReportRef) -> tuple[ParsedReport, Analysis]:
        parsed, patient_id, file = resolve_report(ref)
        return parsed, classify_parsed(parsed, patient_id, file, ref.age, ref.sex, lang)

    (old_report, old), (new_report, new) = load(request.earlier), load(request.current)
    if request.earlier.patient_id and old.patient.id == new.patient.id:
        raise _refuse("same_report", lang)
    confirmed = confirm_same_person(old, new, lang)
    if old_report.report_date and new_report.report_date and old_report.report_date > new_report.report_date:
        raise _refuse("wrong_order", lang)
    compared, skipped, only_old, only_new = compare_analyses(old, new, load_rules(settings.data_dir), lang)
    return Comparison(
        earlier=_side(old_report, old), current=_side(new_report, new), same_person_confirmed=confirmed,
        compared=compared, not_compared=skipped, only_in_earlier=only_old, only_in_current=only_new,
        urgent_banner=new.urgent_banner, disclaimer=new.disclaimer,
    )
