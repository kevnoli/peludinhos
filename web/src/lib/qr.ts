import { encode } from 'uqr'

/** Draw whole pixels so adjacent modules never leave anti-aliased seams. */
export function pixQrUrl(payload: string, width: number, border: number): string {
  const { data, size } = encode(payload, { ecc: 'M', boostEcc: false, border })
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = width
  const ctx = canvas.getContext('2d')!
  ctx.fillStyle = '#fff'
  ctx.fillRect(0, 0, width, width)
  ctx.fillStyle = '#3E2A20'
  const edge = (i: number) => Math.round((i * width) / size)
  data.forEach((row, y) => {
    row.forEach((dark, x) => {
      if (dark) ctx.fillRect(edge(x), edge(y), edge(x + 1) - edge(x), edge(y + 1) - edge(y))
    })
  })
  return canvas.toDataURL()
}
