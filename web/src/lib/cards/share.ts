export function download(file: File | null) {
  if (!file) return
  const url = URL.createObjectURL(file)
  const a = document.createElement('a')
  a.href = url
  a.download = file.name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// Call synchronously during the tap. On iOS, sending text with a file can drop
// the image, so put the caption on the clipboard when sharing a file.
export function shareCard(file: File, canShareFile: boolean, title: string, caption: string, url: string) {
  if (!canShareFile) return navigator.share({ title, text: caption, url })
  navigator.clipboard?.writeText(caption).catch(() => undefined)
  return navigator.share({ files: [file], title })
}
