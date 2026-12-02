/**
 * Client-side "Adote o/a <nome>" card, 1080×1350 (Instagram portrait),
 * styled after the group's posts. Server-side rendering is planned for the
 * API (so WhatsApp/OG previews can use it); this mirrors that layout.
 */
import logoUrl from '@/assets/logo.png'
import { sexLabel, sizeLabel, traitLabels } from '@/lib/labels'
import type { Dog, Settings } from '@/types/models'

export const CARD_W = 1080
export const CARD_H = 1350

const C = {
  green: '#4F7F52',
  orange: '#F28C28',
  brown: '#3F2A1F',
  cream: '#FFF3E6',
  patch: '#F8D2A8',
  pink: '#E8577A',
}

export function adoptionChips(dog: Dog): string[] {
  const chips = [sexLabel[dog.sex], dog.age_estimate, sizeLabel[dog.size]]
  for (const [k, label] of Object.entries(traitLabels)) {
    if (dog.traits[k as keyof typeof traitLabels]) {
      chips.push(dog.sex === 'female' && label === 'Castrado' ? 'Castrada' : label)
    }
  }
  return chips
}

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.onload = () => resolve(img)
    img.onerror = reject
    img.src = src
  })
}

function roundRect(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  g.beginPath()
  g.moveTo(x + r, y)
  g.arcTo(x + w, y, x + w, y + h, r)
  g.arcTo(x + w, y + h, x, y + h, r)
  g.arcTo(x, y + h, x, y, r)
  g.arcTo(x, y, x + w, y, r)
  g.closePath()
}

function drawCover(
  g: CanvasRenderingContext2D,
  img: HTMLImageElement,
  x: number,
  y: number,
  w: number,
  h: number,
) {
  const scale = Math.max(w / img.width, h / img.height)
  const sw = w / scale
  const sh = h / scale
  g.drawImage(img, (img.width - sw) / 2, (img.height - sh) / 2, sw, sh, x, y, w, h)
}

function heart(g: CanvasRenderingContext2D, x: number, y: number, size: number, color: string) {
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

function paw(g: CanvasRenderingContext2D, x: number, y: number, size: number, color: string, rot = 0) {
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

export async function ensureCardFonts() {
  await Promise.all([
    document.fonts.load('700 90px Fredoka'),
    document.fonts.load('600 40px Fredoka'),
    document.fonts.load('400 150px Pacifico'),
    document.fonts.load('700 34px Nunito'),
  ]).catch(() => undefined)
}

export async function renderAdoptionCard(canvas: HTMLCanvasElement, dog: Dog, settings: Settings) {
  await ensureCardFonts()
  canvas.width = CARD_W
  canvas.height = CARD_H
  const g = canvas.getContext('2d')!

  // paper background with grid
  g.fillStyle = C.cream
  g.fillRect(0, 0, CARD_W, CARD_H)
  g.strokeStyle = 'rgba(79,127,82,0.10)'
  g.lineWidth = 2
  for (let i = 0; i <= CARD_W; i += 54) {
    g.beginPath()
    g.moveTo(i, 0)
    g.lineTo(i, CARD_H)
    g.stroke()
  }
  for (let i = 0; i <= CARD_H; i += 54) {
    g.beginPath()
    g.moveTo(0, i)
    g.lineTo(CARD_W, i)
    g.stroke()
  }

  // decorative paws
  paw(g, 90, 120, 90, 'rgba(242,140,40,0.25)', -0.4)
  paw(g, 990, 300, 70, 'rgba(79,127,82,0.22)', 0.5)
  paw(g, 70, 760, 60, 'rgba(232,87,122,0.22)', 0.2)

  // title
  g.textAlign = 'center'
  g.textBaseline = 'alphabetic'
  g.fillStyle = C.brown
  g.font = '700 84px Fredoka, sans-serif'
  g.fillText(dog.sex === 'female' ? 'Adote a' : 'Adote o', CARD_W / 2, 125)

  g.fillStyle = C.orange
  g.font = '400 138px Pacifico, cursive'
  let nameSize = 138
  while (g.measureText(dog.name).width > CARD_W - 140 && nameSize > 70) {
    nameSize -= 6
    g.font = `400 ${nameSize}px Pacifico, cursive`
  }
  g.save()
  g.lineWidth = 14
  g.strokeStyle = '#fff'
  g.lineJoin = 'round'
  g.strokeText(dog.name, CARD_W / 2, 270)
  g.fillText(dog.name, CARD_W / 2, 270)
  g.restore()

  // photo
  const pw = 760
  const ph = 600
  const px = (CARD_W - pw) / 2
  const py = 320
  g.save()
  g.translate(CARD_W / 2, py + ph / 2)
  g.rotate(-0.025)
  g.translate(-CARD_W / 2, -(py + ph / 2))
  g.shadowColor = 'rgba(63,42,31,0.25)'
  g.shadowBlur = 30
  g.shadowOffsetY = 10
  roundRect(g, px - 16, py - 16, pw + 32, ph + 32, 48)
  g.fillStyle = C.green
  g.fill()
  g.shadowColor = 'transparent'
  roundRect(g, px, py, pw, ph, 36)
  g.save()
  g.clip()
  const photoUrl = dog.photos[0]?.url
  if (photoUrl) {
    try {
      drawCover(g, await loadImage(photoUrl), px, py, pw, ph)
    } catch {
      g.fillStyle = C.patch
      g.fillRect(px, py, pw, ph)
    }
  }
  g.restore()
  g.restore()
  heart(g, px + pw - 10, py + 10, 120, C.pink)
  heart(g, px + pw + 40, py + 90, 60, C.orange)

  // chips
  const chips = adoptionChips(dog)
  const colors = [C.green, C.orange, C.pink, C.brown]
  g.font = '600 38px Fredoka, sans-serif'
  const padX = 28
  const chipH = 64
  const gap = 14
  const maxW = CARD_W - 100
  const rows: { text: string; w: number }[][] = [[]]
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
  let cy = py + ph + 60
  let ci = 0
  g.textBaseline = 'middle'
  for (const row of rows) {
    const total = row.reduce((s, c) => s + c.w, 0) + gap * (row.length - 1)
    let cx = (CARD_W - total) / 2
    for (const chip of row) {
      roundRect(g, cx, cy, chip.w, chipH, chipH / 2)
      g.fillStyle = colors[ci++ % colors.length]
      g.fill()
      g.fillStyle = '#fff'
      g.fillText(chip.text, cx + chip.w / 2, cy + chipH / 2 + 2)
      cx += chip.w + gap
    }
    cy += chipH + gap
  }

  // footer band
  const fh = 150
  const fy = CARD_H - fh - 30
  roundRect(g, 40, fy, CARD_W - 80, fh, 40)
  g.fillStyle = C.green
  g.fill()
  try {
    const logo = await loadImage(logoUrl)
    g.drawImage(logo, 60, fy + 10, 130, 130)
  } catch {
    /* ignore */
  }
  g.textAlign = 'left'
  g.fillStyle = '#fff'
  g.font = '700 36px Nunito, sans-serif'
  g.fillText(`Interessados: fale com ${settings.adoption_contact_name}`, 215, fy + 48)
  g.font = '700 40px Fredoka, sans-serif'
  g.fillStyle = C.patch
  g.fillText(`📱 ${settings.adoption_contact_phone}`, 215, fy + 98)
  g.font = '600 26px Nunito, sans-serif'
  g.fillStyle = 'rgba(255,255,255,0.85)'
  g.fillText(`Peludinhos | Causa Animal · ${settings.instagram}`, 215, fy + 132)
}

export function canvasToBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('toBlob failed'))), 'image/png'),
  )
}
