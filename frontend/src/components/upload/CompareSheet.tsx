// Pick the earlier report to compare with: the stored one of the same person, or a pasted, opened or photographed one.
import { FileText, LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { toApiError } from '../../apiError'
import { useT } from '../../lib/i18n'
import { useReportInput } from '../../lib/useReportInput'
import type { PatientSummary, ReportRef } from '../../types'
import { Button } from '../ui/Button'
import { Sheet } from '../ui/Sheet'
import { ReportInput } from './ReportInput'

interface CompareSheetProps {
  open: boolean
  onClose: () => void
  /** Stored reports with the same name as the open one. */
  stored: PatientSummary[]
  /** Throws when the API refuses, for example because the reports name different patients. */
  onCompare: (earlier: ReportRef) => Promise<void>
}

export function CompareSheet({ open, onClose, stored, onCompare }: CompareSheetProps) {
  const t = useT()
  const input = useReportInput()
  const [comparing, setComparing] = useState(false)
  const busy = comparing || input.reading

  const compare = async (patientId: string | null) => {
    setComparing(true)
    input.setError(null)
    try {
      await onCompare({ patient_id: patientId, report_text: patientId ? null : input.text.trim(), age: null, sex: null })
      input.reset()
      onClose()
    } catch (e) {
      input.setError(toApiError(e))
    } finally {
      setComparing(false)
    }
  }

  return (
    <Sheet open={open} onClose={() => !busy && onClose()} title={t('compare.title')} description={t('compare.hint')}>
      <div className="space-y-4 pt-2">
        {stored.map((p) => (
          <Button key={p.id} className="w-full" disabled={busy} onClick={() => compare(p.id)}>
            <FileText className="size-5" /> {t('compare.stored')} ({p.name}, {p.id})
          </Button>
        ))}
        <ReportInput input={input} disabled={busy} />
        <Button variant="primary" className="w-full" disabled={!input.text.trim() || busy} onClick={() => compare(null)}>
          {comparing ? (
            <>
              <LoaderCircle className="size-5 animate-spin" /> {t('add.checking')}
            </>
          ) : (
            t('compare.run')
          )}
        </Button>
      </div>
    </Sheet>
  )
}
