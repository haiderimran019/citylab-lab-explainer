// The open report next to an earlier one. Shows the facts the API sent; it decides nothing and judges nothing.
import { Info, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { formatRange, formatValue, testName } from '../../lib/format'
import { useT } from '../../lib/i18n'
import type { ComparedTest, Comparison, Demographics, TestResult } from '../../types'
import { IconButton } from '../ui/Button'
import { StatusChip } from '../ui/StatusChip'
import { NeedsInfoCard } from './NeedsInfoCard'

const COLUMNS = 'md:grid-cols-[minmax(0,1.5fr)_minmax(0,1.1fr)_minmax(0,1.1fr)_minmax(0,1.7fr)]'

const withUnit = (value: number | string, unit: string | null) => (unit ? `${formatValue(value)} ${unit}` : formatValue(value))
const rangeText = (result: TestResult) => (result.range ? formatRange(result.range) : null)

interface CompareCardProps {
  comparison: Comparison
  profile: Demographics
  /** Age or sex the user gave for the earlier report. */
  onEarlierDetails: (values: Demographics) => void
  onRemove: () => void
}

function Side({ label, result, value, unit, range }: { label: string; result: TestResult; value: number | string; unit: string | null; range: string | null }) {
  const t = useT()
  return (
    <div className="min-w-0">
      <p className="text-xs font-semibold text-slate-500 md:hidden">{label}</p>
      <p>
        <span className="text-lg font-bold text-slate-900 tabular-nums">{formatValue(value)}</span>
        {unit && <span className="ml-1 text-sm text-slate-500">{unit}</span>}
      </p>
      <div className="mt-1">
        <StatusChip status={result.status} size="sm" />
      </div>
      {(result.value !== value || result.unit !== unit) && (
        <p className="mt-1 text-xs text-slate-500 tabular-nums">
          {t('compare.reported')} <span dir="ltr">{withUnit(result.value, result.unit)}</span>
        </p>
      )}
      {range && (
        <p className="mt-1 text-xs text-slate-500 tabular-nums">
          {t('col.range')} <span dir="ltr">{range}</span>
        </p>
      )}
    </div>
  )
}

function Row({ test }: { test: ComparedTest }) {
  const t = useT()
  const [before, now] = [rangeText(test.earlier), rangeText(test.current)]
  // The range depends on age and sex, so show it per report when the two differ.
  const ownRanges = before !== null && now !== null && before !== now
  const range = now ?? before
  return (
    <li className={`grid grid-cols-2 gap-x-4 gap-y-3 border-t border-slate-100 px-4 py-4 first:border-t-0 sm:px-6 md:items-start ${COLUMNS} break-inside-avoid`}>
      <div className="col-span-2 min-w-0 md:col-span-1">
        <h3 className="text-base font-bold text-slate-900">{test.name}</h3>
        {range && !ownRanges && (
          <p className="mt-0.5 text-[13px] text-slate-500 tabular-nums">
            {t('col.range')} <span dir="ltr">{range}</span>
          </p>
        )}
      </div>
      <Side label={t('compare.earlier')} result={test.earlier} value={test.earlier_value} unit={test.unit} range={ownRanges ? before : null} />
      <Side label={t('compare.current')} result={test.current} value={test.current_value} unit={test.unit} range={ownRanges ? now : null} />
      <p dir="auto" className="col-span-2 text-[15px] leading-relaxed text-slate-700 md:col-span-1">
        {test.change}
      </p>
    </li>
  )
}

function OnlyIn({ title, results }: { title: string; results: TestResult[] }) {
  if (results.length === 0) return null
  return (
    <div>
      <h3 className="text-sm font-bold text-slate-900">{title}</h3>
      <ul className="mt-1.5 flex flex-wrap gap-x-5 gap-y-1.5">
        {results.map((r, i) => (
          <li key={i} className="inline-flex flex-wrap items-center gap-1.5 text-sm text-slate-700">
            {testName(r)} <span className="tabular-nums">{withUnit(r.value, r.unit)}</span>
            <StatusChip status={r.status} size="sm" />
          </li>
        ))}
      </ul>
    </div>
  )
}

export function CompareCard({ comparison, profile, onEarlierDetails, onRemove }: CompareCardProps) {
  const t = useT()
  const card = useRef<HTMLElement>(null)
  const { earlier, current, compared, not_compared, only_in_earlier, only_in_current } = comparison
  const dates = [
    { label: t('compare.earlier'), date: earlier.report_date },
    { label: t('compare.current'), date: current.report_date },
  ].filter((side) => side.date !== null)
  const hasLists = not_compared.length + only_in_earlier.length + only_in_current.length > 0

  useEffect(() => {
    card.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [])

  return (
    <section
      ref={card}
      aria-labelledby="compare-heading"
      className="scroll-mt-20 overflow-hidden rounded-3xl bg-white ring-1 ring-slate-200/80 lg:scroll-mt-4"
    >
      <div className="flex items-start gap-3 px-4 pt-5 pb-3 sm:px-6">
        <div className="min-w-0 flex-1">
          <h2 id="compare-heading" className="text-lg font-bold text-slate-900">
            {t('compare.title')}
          </h2>
          <p className="mt-0.5 flex flex-wrap gap-x-4 text-sm text-slate-500 tabular-nums">
            {dates.map(({ label, date }) => (
              <span key={label}>
                {label} <span dir="ltr" className="whitespace-nowrap">{date}</span>
              </span>
            ))}
          </p>
        </div>
        <IconButton label={t('compare.remove')} onClick={onRemove} className="-mt-2 -mr-2 print:hidden">
          <X className="size-5" />
        </IconButton>
      </div>

      {!comparison.same_person_confirmed && (
        <p dir="auto" className="mx-4 mb-4 flex gap-2 rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-700 sm:mx-6">
          <Info aria-hidden className="mt-0.5 size-4 shrink-0" /> {t('compare.unconfirmed')}
        </p>
      )}
      {earlier.missing_info.length > 0 && (
        <div className="px-4 pb-4 sm:px-6">
          <NeedsInfoCard
            key={earlier.missing_info.join()}
            title={`${t('compare.earlier')}: ${t('needs.title')}`}
            missing={earlier.missing_info}
            message={earlier.ask_message}
            profile={profile}
            onSubmit={onEarlierDetails}
          />
        </div>
      )}

      {compared.length > 0 ? (
        <>
          <div aria-hidden className={`hidden gap-x-4 border-y border-slate-100 bg-slate-50/70 px-6 py-2.5 text-xs font-semibold text-slate-500 md:grid ${COLUMNS}`}>
            <span>{t('col.test')}</span>
            <span>{t('compare.earlier')}</span>
            <span>{t('compare.current')}</span>
            <span>{t('compare.change')}</span>
          </div>
          <ul className="border-t border-slate-100 md:border-t-0">
            {compared.map((test) => (
              <Row key={test.name} test={test} />
            ))}
          </ul>
        </>
      ) : (
        <p className="border-t border-slate-100 px-4 py-4 text-[15px] text-slate-600 sm:px-6">{t('compare.none')}</p>
      )}

      {hasLists && (
        <div className="space-y-4 border-t border-slate-100 px-4 py-4 sm:px-6">
          {not_compared.length > 0 && (
            <div>
              <h3 className="text-sm font-bold text-slate-900">{t('compare.not')}</h3>
              <ul className="mt-1.5 space-y-1.5">
                {not_compared.map((test) => (
                  <li key={test.name} dir="auto" className="text-sm text-slate-700">
                    <span className="font-semibold">{test.name}:</span> {test.reason}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <OnlyIn title={t('compare.only.current')} results={only_in_current} />
          <OnlyIn title={t('compare.only.earlier')} results={only_in_earlier} />
        </div>
      )}

      <p dir="auto" className="border-t border-slate-100 bg-slate-50/70 px-4 py-3 text-sm text-slate-600 sm:px-6">
        {t('compare.note')}
      </p>
    </section>
  )
}
