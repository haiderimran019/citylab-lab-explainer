// The text of a report being added: pasted, opened from a file, or read from a photo or PDF by POST /api/upload.
import { useState } from 'react'
import { api } from '../api'
import { toApiError, type ApiError } from '../apiError'

const MAX_IMAGE_SIDE = 1600
const TEXT_FILE = /\.(md|txt|markdown)$/i

/** Shrink a photo to at most 1600px on its long side, as JPEG, before uploading. */
async function shrinkImage(file: File): Promise<Blob> {
  const bitmap = await createImageBitmap(file)
  const scale = Math.min(1, MAX_IMAGE_SIDE / Math.max(bitmap.width, bitmap.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(bitmap.width * scale)
  canvas.height = Math.round(bitmap.height * scale)
  canvas.getContext('2d')?.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('encode failed'))), 'image/jpeg', 0.85),
  )
}

export interface ReportInputState {
  text: string
  setText: (text: string) => void
  /** Set when the text was read from a photo or PDF, so the user is asked to check it. */
  readBy: { by: string; warnings: string[] } | null
  reading: boolean
  error: ApiError | null
  setError: (error: ApiError | null) => void
  handleFile: (file: File | undefined) => Promise<void>
  reset: () => void
}

export function useReportInput(): ReportInputState {
  const [text, setText] = useState('')
  const [readBy, setReadBy] = useState<ReportInputState['readBy']>(null)
  const [reading, setReading] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)

  const reset = () => {
    setText('')
    setReadBy(null)
    setError(null)
  }

  const handleFile = async (file: File | undefined) => {
    if (!file) return
    setError(null)
    setReadBy(null)
    if (TEXT_FILE.test(file.name) || file.type === 'text/plain' || file.type === 'text/markdown') {
      setText(await file.text())
      return
    }
    setReading(true)
    try {
      const isImage = file.type.startsWith('image/')
      const blob = isImage ? await shrinkImage(file).catch(() => file) : file
      const name = isImage ? file.name.replace(/\.\w+$/, '') + '.jpg' : file.name
      const result = await api.upload(blob, name)
      setText(result.report_text)
      setReadBy({ by: result.extracted_by, warnings: result.warnings })
    } catch (e) {
      setError(toApiError(e))
    } finally {
      setReading(false)
    }
  }

  return { text, setText, readBy, reading, error, setError, handleFile, reset }
}
