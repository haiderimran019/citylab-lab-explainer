// Three ways to give a report: paste text, open a file, or take a photo. Shared by "Add a report" and "Compare".
// Uploaded text is never used straight away: the user checks it first.
import { Camera, FileUp, LoaderCircle, Sparkles, TriangleAlert } from 'lucide-react'
import { useRef } from 'react'
import { useT } from '../../lib/i18n'
import type { ReportInputState } from '../../lib/useReportInput'
import { Button } from '../ui/Button'

export function ReportInput({ input, disabled }: { input: ReportInputState; disabled: boolean }) {
  const t = useT()
  const photoInput = useRef<HTMLInputElement>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const { readBy, error } = input

  return (
    <>
      <div className="grid grid-cols-2 gap-2">
        <Button onClick={() => photoInput.current?.click()} disabled={disabled}>
          <Camera className="size-5" /> {t('add.photo')}
        </Button>
        <Button onClick={() => fileInput.current?.click()} disabled={disabled}>
          <FileUp className="size-5" /> {t('add.file')}
        </Button>
        <input
          ref={photoInput}
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(e) => {
            void input.handleFile(e.target.files?.[0])
            e.target.value = ''
          }}
        />
        <input
          ref={fileInput}
          type="file"
          accept=".md,.txt,text/plain,text/markdown,image/*,application/pdf"
          className="sr-only"
          tabIndex={-1}
          aria-hidden
          onChange={(e) => {
            void input.handleFile(e.target.files?.[0])
            e.target.value = ''
          }}
        />
      </div>
      <p className="text-center text-xs text-slate-400">{t('add.limits')}</p>

      {input.reading ? (
        <div className="flex h-48 flex-col items-center justify-center gap-2 rounded-2xl bg-slate-50 text-sm text-slate-600 ring-1 ring-slate-200" role="status">
          <LoaderCircle className="size-6 animate-spin text-accent-600" /> {t('add.reading')}
        </div>
      ) : (
        <label className="block">
          <span className="text-sm font-medium text-slate-700">{t(readBy ? 'add.check' : 'add.paste')}</span>
          <textarea
            value={input.text}
            onChange={(e) => input.setText(e.target.value)}
            rows={9}
            placeholder={'Recorded Age: 30\nBiological Sex: Female\nHemoglobin: 13.5 g/dL'}
            className="mt-1.5 block w-full resize-y rounded-2xl border-0 bg-slate-50 p-3.5 font-mono text-[14px] leading-relaxed text-slate-800 ring-1 ring-slate-200 placeholder:text-slate-400 focus:bg-white focus:ring-2 focus:ring-accent-600 focus:outline-none"
          />
        </label>
      )}

      {readBy && (
        <div className="rounded-2xl bg-sky-50 p-3.5 text-sm text-sky-900 ring-1 ring-sky-100">
          <p className="flex items-center gap-1.5 font-medium">
            <Sparkles aria-hidden className="size-4" /> {t('add.readby')} {readBy.by}
          </p>
          <p className="mt-1">{t('add.verify')}</p>
          {readBy.warnings.length > 0 && (
            <ul className="mt-1.5 list-disc pl-5 text-sky-800">
              {readBy.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {error && (
        <div role="alert" className="flex gap-2 rounded-2xl bg-amber-50 p-3.5 text-sm text-amber-900 ring-1 ring-amber-200">
          <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
          <div>
            <p>{error.message}</p>
            {error.requestId && <p className="mt-1 font-mono text-[11px] text-amber-700/70">Ref: {error.requestId}</p>}
          </div>
        </div>
      )}
    </>
  )
}
