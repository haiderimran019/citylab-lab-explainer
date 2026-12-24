// Mock POST /api/compare: the open report's first test against a made-up older value, plus one of each other kind.
import type { Analysis, Comparison, ReportRef, TestResult } from '../types'

export function mockComparison(analysis: Analysis, earlier: ReportRef, urdu: boolean): Comparison {
  const [current, ...rest] = analysis.results
  const known = earlier.sex !== null || /sex:/i.test(earlier.report_text ?? '')
  const before: TestResult = {
    ...current, value: 12.4, unit: 'g/dL', status: known ? 'normal' : 'needs_info', range: known ? current.range : null,
    is_urgent: false, urgent_rule: null, reason: '', source: { file: 'pasted_report', line: 5 },
  }
  const tsh: TestResult = { ...before, name_in_report: 'TSH', canonical_name: 'TSH', value: 2.5, unit: 'mIU/L', status: 'normal', range: null }
  const wbc: TestResult = { ...before, name_in_report: 'WBC', canonical_name: 'White Blood Cell Count', value: 6, unit: 'g/L', status: 'cannot_classify', range: null }
  const status = known ? 'Moved from Normal to Urgent.' : "The status can't be compared until the age or sex is known."
  return {
    earlier: {
      patient: { ...analysis.patient, id: 'custom', mrn: null, file: 'pasted_report' },
      report_date: '2026-05-02',
      missing_info: known ? [] : ['sex'],
      ask_message: known ? null : 'Please tell me Male or Female.',
    },
    current: { patient: analysis.patient, report_date: '2026-11-13', missing_info: analysis.missing_info, ask_message: analysis.ask_message },
    same_person_confirmed: /name:/i.test(earlier.report_text ?? ''),
    compared: [
      {
        name: current.canonical_name ?? current.name_in_report, earlier: before, current, unit: 'g/dL', earlier_value: 12.4, current_value: 6.5, difference: -5.9,
        change: urdu ? 'قدر میں 5.9 g/dL کی کمی ہوئی۔ حالت نارمل سے فوری ہو گئی۔' : `Went down by 5.9 g/dL. ${status}`,
      },
    ],
    not_compared: [{ name: 'White Blood Cell Count', earlier: [wbc], current: [wbc], reason: "The units can't be converted to each other with the lab's rules (g/L and cells/mcL)." }],
    only_in_earlier: [tsh],
    only_in_current: rest,
    urgent_banner: analysis.urgent_banner,
    disclaimer: analysis.disclaimer,
  }
}
