// The comparison shown under the open report. Every fact in it comes from POST /api/compare.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { toApiError, type ApiError } from '../apiError'
import type { Comparison, ReportRef } from '../types'
import type { OpenReport } from './useReport'

interface Shown {
  /** The open report, its age/sex answers and the language this comparison was made for. */
  requestKey: string
  earlier: ReportRef
  comparison: Comparison
}

export function useCompare(report: OpenReport | null, onError: (error: ApiError) => void) {
  const reportKey = report?.key ?? null
  const requestKey = report ? `${report.key}|${report.ref.age ?? ''}|${report.ref.sex ?? ''}|${report.lang}` : null
  const [shown, setShown] = useState<Shown | null>(null)
  const [shownFor, setShownFor] = useState(reportKey)
  const latest = useRef(requestKey)

  useEffect(() => {
    latest.current = requestKey
  })

  // A different report was opened: the old comparison no longer applies.
  if (shownFor !== reportKey) {
    setShownFor(reportKey)
    setShown(null)
  }

  /** Compare the open report with `earlier`. Throws when the API refuses. */
  const compare = useCallback(
    async (earlier: ReportRef) => {
      if (!report || !requestKey) return
      const comparison = await api.compare({ current: report.ref, earlier }, report.lang)
      if (latest.current === requestKey) setShown({ requestKey, earlier, comparison })
    },
    // `report` is fully captured by `requestKey`.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [requestKey],
  )

  // The age, sex or language changed: ask again, so the comparison always matches the page.
  useEffect(() => {
    if (!shown || !requestKey || shown.requestKey === requestKey) return
    compare(shown.earlier).catch((error: unknown) => {
      if (latest.current !== requestKey) return
      setShown(null)
      onError(toApiError(error))
    })
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [requestKey])

  const clear = useCallback(() => setShown(null), [])

  return { comparison: shown?.comparison ?? null, earlier: shown?.earlier ?? null, compare, clear }
}
