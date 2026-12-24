// Add a report: paste text, open a file, or take a photo, then check it against the lab's ranges.
import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { api } from '../../api'
import { toApiError } from '../../apiError'
import { useLang, useT } from '../../lib/i18n'
import { useReportInput } from '../../lib/useReportInput'
import type { Analysis } from '../../types'
import { Button } from '../ui/Button'
import { Sheet } from '../ui/Sheet'
import { ReportInput } from './ReportInput'

interface AddReportSheetProps {
  open: boolean
  onClose: () => void
  onAnalyzed: (reportText: string, analysis: Analysis) => void
}

export function AddReportSheet({ open, onClose, onAnalyzed }: AddReportSheetProps) {
  const lang = useLang()
  const t = useT()
  const input = useReportInput()
  const [analyzing, setAnalyzing] = useState(false)
  const busy = analyzing || input.reading

  const analyze = async () => {
    const reportText = input.text.trim()
    if (!reportText) return
    setAnalyzing(true)
    input.setError(null)
    try {
      const analysis = await api.analyze({ report_text: reportText, age: null, sex: null }, { explain: false, lang })
      onAnalyzed(reportText, analysis)
      input.reset()
    } catch (e) {
      input.setError(toApiError(e))
    } finally {
      setAnalyzing(false)
    }
  }

  return (
    <Sheet open={open} onClose={() => !busy && onClose()} title={t('add.report')} description={t('add.hint')}>
      <div className="space-y-4 pt-2">
        <ReportInput input={input} disabled={busy} />
        <Button variant="primary" className="w-full" disabled={!input.text.trim() || busy} onClick={analyze}>
          {analyzing ? (
            <>
              <LoaderCircle className="size-5 animate-spin" /> {t('add.checking')}
            </>
          ) : (
            t(input.readBy ? 'add.confirm' : 'add.analyze')
          )}
        </Button>
      </div>
    </Sheet>
  )
}
