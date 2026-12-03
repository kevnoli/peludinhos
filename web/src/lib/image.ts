/**
 * Shrinks a photo in the browser before upload (2048px long edge, JPEG), so a
 * 12 MB phone photo doesn't crawl over mobile data. The server still does the
 * real work (EXIF strip, WebP and JPEG versions, spec §9). When the browser
 * can't decode the file (HEIC outside Safari), the original goes as is.
 */
export async function prepareUpload(
  file: File,
  maxEdge = 2048,
  quality = 0.88,
): Promise<{ blob: Blob; preview: string }> {
  try {
    const bitmap = await loadBitmap(file)
    const scale = Math.min(1, maxEdge / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    canvas.getContext('2d')!.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    if ('close' in bitmap) bitmap.close()
    const blob = await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('toBlob failed'))), 'image/jpeg', quality),
    )
    const name = file.name.replace(/\.[^.]+$/, '') + '.jpg'
    return { blob: new File([blob], name, { type: 'image/jpeg' }), preview: URL.createObjectURL(blob) }
  } catch {
    return { blob: file, preview: '' }
  }
}

async function loadBitmap(file: File): Promise<ImageBitmap | HTMLImageElement> {
  if ('createImageBitmap' in window) {
    try {
      return await createImageBitmap(file, { imageOrientation: 'from-image' })
    } catch {
      /* fall through */
    }
  }
  return new Promise((resolve, reject) => {
    const img = new Image()
    const url = URL.createObjectURL(file)
    img.onload = () => {
      URL.revokeObjectURL(url)
      resolve(img)
    }
    img.onerror = (e) => {
      URL.revokeObjectURL(url)
      reject(e)
    }
    img.src = url
  })
}
