/** Canvas drawing primitives shared by all card layouts. */

export const W = 1080

export type CardFormat = 'feed' | 'story'

/**
 * Canvas height per format (the width is always 1080). `safeTop`/`safeBottom` keep
 * text and photos clear of what Instagram draws over stories. The profile bar covers
 * the top; on today's tall phones the reply box sits below the image, so the bottom
 * only needs a small margin.
 */
export const FORMATS: Record<CardFormat, { label: string; h: number; safeTop: number; safeBottom: number }> =
  {
    feed: { label: 'Feed 3:4', h: 1440, safeTop: 0, safeBottom: 0 },
    story: { label: 'Stories 9:16', h: 1920, safeTop: 160, safeBottom: 100 },
  }

/** Same values as the app's tokens (styles.css, spec §11). */
export const C = {
  green: '#4E7D4F',
  orange: '#F28C28',
  brown: '#3E2A20',
  cream: '#FFF6E9',
  peach: '#FBD3A8',
  coral: '#E8576A',
  /** Desaparecido alert, deliberately outside the palette. */
  yellow: '#FFD23F',
  white: '#FFFFFF',
}

export type G = CanvasRenderingContext2D

const imageCache = new Map<string, Promise<HTMLImageElement>>()
export function loadImage(src: string): Promise<HTMLImageElement> {
  let p = imageCache.get(src)
  if (!p) {
    p = new Promise((resolve, reject) => {
      const img = new Image()
      img.crossOrigin = 'anonymous'
      img.onload = () => resolve(img)
      img.onerror = reject
      img.src = src
    })
    imageCache.set(src, p)
    p.catch(() => imageCache.delete(src))
  }
  return p
}

export async function ensureFonts() {
  await Promise.all([
    document.fonts.load('600 90px Fredoka'),
    document.fonts.load('600 40px Fredoka'),
    document.fonts.load('400 150px Pacifico'),
    document.fonts.load('700 34px Nunito'),
    document.fonts.load('700 34px Nunito'),
  ]).catch(() => undefined)
}

export function roundRect(g: G, x: number, y: number, w: number, h: number, r: number) {
  const rr = Math.min(r, w / 2, h / 2)
  g.beginPath()
  g.moveTo(x + rr, y)
  g.arcTo(x + w, y, x + w, y + h, rr)
  g.arcTo(x + w, y + h, x, y + h, rr)
  g.arcTo(x, y + h, x, y, rr)
  g.arcTo(x, y, x + w, y, rr)
  g.closePath()
}

/** How the photo sits in its frame: x/y from -1 (left/top edge) to 1 (right/bottom), zoom ≥ 1. */
export interface PhotoCrop {
  x: number
  y: number
  zoom: number
}

export const CENTERED: PhotoCrop = { x: 0, y: 0, zoom: 1 }

/**
 * Fills the frame with the photo (like CSS object-fit: cover), positioned by `crop`.
 * `liftPastEdge` (px): pushing y towards 1 may slide the photo up past the frame's top
 * by up to this much instead of zooming in, leaving a gap at the bottom for the caller
 * to fill. Returns where the photo's bottom edge landed.
 */
export function drawCover(
  g: G,
  img: HTMLImageElement,
  x: number,
  y: number,
  w: number,
  h: number,
  crop: PhotoCrop = CENTERED,
  liftPastEdge = 0,
): number {
  const lifting = liftPastEdge > 0 && crop.y > 0
  // A frame shaped like the photo leaves no room to slide, so pushing x/y also zooms in
  // just enough to move up to ~15% of the frame each way.
  const room = (k: number) => 1 + 0.3 * Math.abs(k)
  const scale = Math.max(
    Math.max(w / img.width, h / img.height) * Math.max(1, crop.zoom),
    (w * room(crop.x)) / img.width,
    lifting ? 0 : (h * room(crop.y)) / img.height,
  )
  const dw = img.width * scale
  const dh = img.height * scale
  const slackX = dw - w
  const slackY = dh - h
  const dx = x - (slackX * (1 + crop.x)) / 2
  const dy = lifting ? y - slackY / 2 - crop.y * (slackY / 2 + liftPastEdge) : y - (slackY * (1 + crop.y)) / 2
  g.save()
  g.beginPath()
  g.rect(x, y, w, h)
  g.clip()
  g.drawImage(img, dx, dy, dw, dh)
  g.restore()
  return dy + dh
}

/**
 * The logo is the circle cut out of its square (scripts/brand.mjs); clipping a
 * hair inside the circle still avoids any anti-aliased rim.
 */
export function drawLogo(g: G, img: HTMLImageElement, x: number, y: number, size: number) {
  g.save()
  g.beginPath()
  g.arc(x + size / 2, y + size / 2, (size / 2) * 0.985, 0, Math.PI * 2)
  g.clip()
  g.drawImage(img, x, y, size, size)
  g.restore()
}

export function heart(g: G, x: number, y: number, size: number, color: string) {
  g.save()
  g.translate(x, y)
  g.scale(size / 100, size / 100)
  g.beginPath()
  g.moveTo(0, 30)
  g.bezierCurveTo(-50, -10, -30, -60, 0, -30)
  g.bezierCurveTo(30, -60, 50, -10, 0, 30)
  g.fillStyle = color
  g.fill()
  g.restore()
}

export function paw(g: G, x: number, y: number, size: number, color: string, rot = 0) {
  g.save()
  g.translate(x, y)
  g.rotate(rot)
  g.fillStyle = color
  const s = size / 10
  g.beginPath()
  g.ellipse(0, 2 * s, 3.2 * s, 2.6 * s, 0, 0, Math.PI * 2)
  g.fill()
  for (const [dx, dy] of [
    [-3.4, -1.6],
    [-1.2, -3.6],
    [1.2, -3.6],
    [3.4, -1.6],
  ]) {
    g.beginPath()
    g.ellipse(dx * s, dy * s, 1.2 * s, 1.5 * s, 0, 0, Math.PI * 2)
    g.fill()
  }
  g.restore()
}

/** Cartoon fish (the cats' sticker): round body, forked tail, one eye. */
export function fish(g: G, x: number, y: number, size: number, color: string, rot = 0) {
  g.save()
  g.translate(x, y)
  g.rotate(rot)
  const s = size / 100
  g.scale(s, s)
  g.beginPath()
  g.ellipse(-8, 0, 34, 22, 0, 0, Math.PI * 2)
  g.moveTo(20, 0)
  g.lineTo(46, -20)
  g.quadraticCurveTo(38, 0, 46, 20)
  g.closePath()
  g.fillStyle = color
  g.fill()
  g.beginPath()
  g.arc(-26, -5, 4.5, 0, Math.PI * 2)
  g.fillStyle = 'rgba(255,255,255,0.85)'
  g.fill()
  g.restore()
}

/**
 * Cartoon dog bone: slim, slightly pinched shaft with two round knobs per end.
 * Built as ONE path filled once, so translucent stickers don't get darker
 * where the knobs overlap the shaft.
 */
export function bone(g: G, x: number, y: number, size: number, color: string, rot = 0) {
  g.save()
  g.translate(x, y)
  g.rotate(rot)
  const s = size / 10
  const L = 3.0 * s // half shaft length
  const h = 0.8 * s // shaft half-thickness at the ends
  const pinch = 0.6 * s // shaft half-thickness in the middle
  const r = 1.2 * s // knob radius
  const oy = 0.95 * s // knob offset from the axis
  g.beginPath()
  g.moveTo(-L, -h)
  g.quadraticCurveTo(0, -pinch, L, -h)
  g.lineTo(L, h)
  g.quadraticCurveTo(0, pinch, -L, h)
  g.closePath()
  for (const sx of [-1, 1])
    for (const sy of [-1, 1]) {
      const cx = sx * (L + 0.2 * s)
      const cy = sy * oy
      g.moveTo(cx + r, cy)
      g.arc(cx, cy, r, 0, Math.PI * 2)
    }
  g.fillStyle = color
  g.fill('nonzero')
  g.restore()
}

export function star(g: G, x: number, y: number, size: number, color: string, rot = 0) {
  g.save()
  g.translate(x, y)
  g.rotate(rot)
  g.beginPath()
  for (let i = 0; i < 10; i++) {
    const r = i % 2 === 0 ? size / 2 : size / 4.4
    const a = (Math.PI / 5) * i - Math.PI / 2
    g.lineTo(Math.cos(a) * r, Math.sin(a) * r)
  }
  g.closePath()
  g.fillStyle = color
  g.lineJoin = 'round'
  g.fill()
  g.restore()
}

/** Size of a price tag (priceTag) for this text, at `px` font size. */
export function priceTagSize(g: G, text: string, px: number) {
  g.font = `600 ${px}px Fredoka, sans-serif`
  const h = Math.round(px * 1.5)
  // the pointed end (h/2), the hole, the text and the padding on the right
  return { w: Math.round(h / 2 + px * 0.55 + g.measureText(text).width + px * 0.5), h }
}

/**
 * A shop price tag: pointed on the left with a hole, the text on the body. (x, y) is the
 * top-left of its box; it turns `rot` radians around its center.
 */
export function priceTag(
  g: G,
  text: string,
  x: number,
  y: number,
  px: number,
  colors: { bg: string; fg: string },
  rot = 0,
) {
  const { w, h } = priceTagSize(g, text, px)
  const tip = h / 2
  const r = h * 0.18
  g.save()
  g.translate(x + w / 2, y + h / 2)
  g.rotate(rot)
  g.translate(-w / 2, -h / 2)
  g.shadowColor = 'rgba(0,0,0,0.25)'
  g.shadowBlur = 16
  g.shadowOffsetY = 4
  g.beginPath()
  g.moveTo(0, h / 2)
  g.lineTo(tip, 0)
  g.arcTo(w, 0, w, h, r)
  g.arcTo(w, h, tip, h, r)
  g.lineTo(tip, h)
  g.closePath()
  g.fillStyle = colors.bg
  g.fill()
  g.shadowColor = 'transparent'
  g.beginPath()
  g.arc(tip * 0.62, h / 2, h * 0.09, 0, Math.PI * 2)
  g.fillStyle = 'rgba(255,255,255,0.9)'
  g.fill()
  g.fillStyle = colors.fg
  g.textAlign = 'left'
  g.textBaseline = 'middle'
  g.font = `600 ${px}px Fredoka, sans-serif`
  g.fillText(text, tip + px * 0.55, h / 2 + px * 0.06)
  g.textBaseline = 'alphabetic'
  g.restore()
  return { w, h }
}

/** Paper background: solid color plus an optional light pattern. */
export function paperBackground(
  g: G,
  paper: string = C.cream,
  pattern: 'grid' | 'dots' | 'stripes' | 'plain' = 'grid',
  size = 54,
) {
  const H = g.canvas.height
  g.fillStyle = paper
  g.fillRect(0, 0, W, H)
  g.strokeStyle = 'rgba(78, 125, 79,0.10)'
  g.fillStyle = 'rgba(78, 125, 79,0.13)'
  g.lineWidth = 2
  if (pattern === 'grid') {
    for (let i = 0; i <= W; i += size) {
      g.beginPath()
      g.moveTo(i, 0)
      g.lineTo(i, H)
      g.stroke()
    }
    for (let i = 0; i <= H; i += size) {
      g.beginPath()
      g.moveTo(0, i)
      g.lineTo(W, i)
      g.stroke()
    }
  } else if (pattern === 'dots') {
    for (let y = size / 2; y < H; y += size)
      for (let x = (y / size) % 2 ? size : size / 2; x < W; x += size) {
        g.beginPath()
        g.arc(x, y, 4, 0, Math.PI * 2)
        g.fill()
      }
  } else if (pattern === 'stripes') {
    g.lineWidth = size / 3
    g.strokeStyle = 'rgba(255,255,255,0.55)'
    for (let i = -H; i < W + H; i += size) {
      g.beginPath()
      g.moveTo(i, 0)
      g.lineTo(i + H, H)
      g.stroke()
    }
  }
}

/** Shrinks the font size until `text` fits in `maxWidth`; returns the size used. */
export function fitFont(
  g: G,
  text: string,
  font: (px: number) => string,
  start: number,
  min: number,
  maxWidth: number,
) {
  let px = start
  g.font = font(px)
  while (g.measureText(text).width > maxWidth && px > min) {
    px -= 4
    g.font = font(px)
  }
  return px
}

/**
 * Fits a title in `maxWidth`: one line, shrinking from `start` down to `oneLineMin`; then
 * word-wrapped to the fewest lines (up to `maxLines`) that fit without shrinking much
 * further, the last allowed line count shrinking on down to `min`; at `min`, whatever
 * still doesn't fit is ellipsized. Leaves the font set to the size used.
 */
export function fitTitle(
  g: G,
  text: string,
  font: (px: number) => string,
  opts: { start: number; oneLineMin: number; min: number; maxWidth: number; maxLines: number },
): { px: number; lines: string[] } {
  const { start, oneLineMin, min, maxWidth, maxLines } = opts
  const fits = (lines: string[]) => lines.every((l) => g.measureText(l).width <= maxWidth)
  for (let px = start; px >= oneLineMin; px -= 4) {
    g.font = font(px)
    if (fits([text])) return { px, lines: [text] }
  }
  // a dash between words stays at the end of a line ("Título -" / "Autor"), never starts one
  const JOIN = '\u2060'
  const glued = text.replace(/ ([-–—]) /g, `${JOIN}$1 `)
  const wrap = (n: number) => wrapLines(g, glued, maxWidth, n).map((l) => l.replaceAll(JOIN, ' '))
  for (let n = 2; n <= maxLines; n++) {
    const floor = n === maxLines ? min : Math.max(min, oneLineMin - 20)
    for (let px = oneLineMin; px >= floor; px -= 4) {
      g.font = font(px)
      const lines = wrap(n + 1)
      if (lines.length <= n && fits(lines)) return { px, lines }
    }
  }
  g.font = font(min)
  const lines = wrap(maxLines).map((l) => {
    // a single word wider than the line
    while (g.measureText(l).width > maxWidth && l.length > 1) l = `${l.slice(0, -2)}…`
    return l
  })
  return { px: min, lines }
}

/** Word-wraps `text` to at most `maxLines` lines (last one ellipsized). Uses the current font. */
export function wrapLines(g: G, text: string, maxWidth: number, maxLines: number): string[] {
  const words = text.split(/\s+/).filter(Boolean)
  const lines: string[] = []
  let line = ''
  for (const w of words) {
    const test = line ? `${line} ${w}` : w
    if (g.measureText(test).width <= maxWidth || !line) {
      line = test
    } else {
      lines.push(line)
      line = w
      if (lines.length === maxLines) break
    }
  }
  if (lines.length < maxLines && line) lines.push(line)
  else if (line && lines.length === maxLines) {
    let last = lines[maxLines - 1]
    while (g.measureText(`${last}…`).width > maxWidth && last.length > 1) last = last.slice(0, -1)
    lines[maxLines - 1] = `${last.trimEnd()}…`
  }
  return lines.slice(0, maxLines)
}

export interface ChipRow {
  text: string
  w: number
}

/** Lays chips out in centered (or left-aligned) rows; returns rows and total height. */
export function layoutChips(g: G, chips: string[], maxW: number, font: string, chipH: number, gap: number) {
  g.font = font
  const padX = chipH * 0.42
  const rows: ChipRow[][] = [[]]
  let rowW = 0
  for (const text of chips) {
    const w = g.measureText(text).width + padX * 2
    if (rowW + w > maxW && rows[rows.length - 1].length) {
      rows.push([])
      rowW = 0
    }
    rows[rows.length - 1].push({ text, w })
    rowW += w + gap
  }
  const filled = rows.filter((r) => r.length)
  return { rows: filled, height: filled.length ? filled.length * chipH + (filled.length - 1) * gap : 0 }
}

export function drawChips(
  g: G,
  rows: ChipRow[][],
  opts: {
    x: number
    y: number
    maxW: number
    align: 'center' | 'left' | 'right'
    font: string
    chipH: number
    gap: number
    colors: string[]
    textColor?: (bg: string) => string
  },
) {
  g.font = opts.font
  g.textBaseline = 'middle'
  g.textAlign = 'center'
  let y = opts.y
  let ci = 0
  for (const row of rows) {
    const total = row.reduce((s, c) => s + c.w, 0) + opts.gap * (row.length - 1)
    const free = opts.maxW - total
    let x = opts.x + (opts.align === 'center' ? free / 2 : opts.align === 'right' ? free : 0)
    for (const chip of row) {
      const bg = opts.colors[ci++ % opts.colors.length]
      roundRect(g, x, y, chip.w, opts.chipH, opts.chipH / 2)
      g.fillStyle = bg
      g.fill()
      g.fillStyle = opts.textColor?.(bg) ?? C.white
      g.fillText(chip.text, x + chip.w / 2, y + opts.chipH / 2 + 2)
      x += chip.w + opts.gap
    }
    y += opts.chipH + opts.gap
  }
  g.textBaseline = 'alphabetic'
}

export function progressBar(g: G, x: number, y: number, w: number, h: number, pct: number, track: string) {
  roundRect(g, x, y, w, h, h / 2)
  g.fillStyle = track
  g.fill()
  if (pct > 0) {
    const grad = g.createLinearGradient(x, 0, x + w, 0)
    grad.addColorStop(0, C.green)
    grad.addColorStop(1, C.orange)
    roundRect(g, x, y, Math.max(h, (w * pct) / 100), h, h / 2)
    g.fillStyle = grad
    g.fill()
  }
}

export function canvasToBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('toBlob failed'))), 'image/png'),
  )
}
