// Hands a file to the browser's own download.
import type { DownloadFile } from '../types'

export function saveFile({ name, content }: DownloadFile): void {
  const url = URL.createObjectURL(content)
  Object.assign(document.createElement('a'), { href: url, download: name }).click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
