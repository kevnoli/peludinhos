/**
 * Draws a cartoon dog portrait as a PNG data URL, used as placeholder
 * photos for the mock data (real photos come from uploads later).
 */
export interface PortraitStyle {
  fur: string
  ears: string
  bg: string
  /** Optional patch over one eye. */
  patch?: string
  muzzle?: string
}

const cache = new Map<string, string>()

export function dogPortrait(style: PortraitStyle, size = 640): string {
  const key = JSON.stringify(style) + size
  const hit = cache.get(key)
  if (hit) return hit

  const c = document.createElement('canvas')
  c.width = c.height = size
  const g = c.getContext('2d')!
  const s = size / 100

  // background + subtle grid
  g.fillStyle = style.bg
  g.fillRect(0, 0, size, size)
  g.strokeStyle = 'rgba(63,42,31,0.07)'
  g.lineWidth = 1
  for (let i = 0; i <= 100; i += 6) {
    g.beginPath()
    g.moveTo(i * s, 0)
    g.lineTo(i * s, size)
    g.stroke()
    g.beginPath()
    g.moveTo(0, i * s)
    g.lineTo(size, i * s)
    g.stroke()
  }

  const ellipse = (x: number, y: number, rx: number, ry: number, rot: number, fill: string) => {
    g.beginPath()
    g.ellipse(x * s, y * s, rx * s, ry * s, rot, 0, Math.PI * 2)
    g.fillStyle = fill
    g.fill()
  }

  // body hint
  ellipse(50, 102, 34, 24, 0, style.fur)
  // ears
  ellipse(26, 44, 10, 20, 0.35, style.ears)
  ellipse(74, 44, 10, 20, -0.35, style.ears)
  // head
  ellipse(50, 52, 26, 25, 0, style.fur)
  if (style.patch) ellipse(40, 46, 8, 7, 0.2, style.patch)
  // muzzle
  ellipse(50, 64, 13, 10, 0, style.muzzle ?? '#FFF3E6')
  // eyes
  ellipse(40, 47, 3, 3.4, 0, '#2a1a12')
  ellipse(60, 47, 3, 3.4, 0, '#2a1a12')
  ellipse(41, 46, 1, 1, 0, '#fff')
  ellipse(61, 46, 1, 1, 0, '#fff')
  // nose
  ellipse(50, 59.5, 4.5, 3.2, 0, '#2a1a12')
  // smile
  g.strokeStyle = '#2a1a12'
  g.lineWidth = 1.2 * s
  g.lineCap = 'round'
  g.beginPath()
  g.arc(46.5 * s, 64 * s, 3.5 * s, 0.1 * Math.PI, 0.9 * Math.PI)
  g.stroke()
  g.beginPath()
  g.arc(53.5 * s, 64 * s, 3.5 * s, 0.1 * Math.PI, 0.9 * Math.PI)
  g.stroke()
  // tongue
  ellipse(50, 70.5, 2.6, 2.2, 0, '#E8577A')

  const url = c.toDataURL('image/png')
  cache.set(key, url)
  return url
}
