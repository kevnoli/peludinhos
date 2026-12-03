/**
 * Card layouts, 1080×1350 (Instagram portrait). Each draws any CardContent.
 */
import {
  C,
  H,
  W,
  drawChips,
  drawCover,
  drawLogo,
  fitFont,
  bone,
  fish,
  heart,
  layoutChips,
  loadImage,
  paperBackground,
  paw,
  progressBar,
  roundRect,
  star,
  wrapLines,
  type G,
} from './draw'
import type { CardContent } from './templates'
import type { StickerKind, Variation } from './variation'

export type LayoutId = 'poster' | 'photo'

/** Generated from docs/brand by scripts/brand.mjs. */
const LOGO_URL = '/brand/logo-512.png'

export interface CardLayout {
  id: LayoutId
  label: string
  draw(g: G, c: CardContent, brand: string, v: Variation): Promise<void>
}

function rgba(hex: string, alpha: number) {
  const n = parseInt(hex.slice(1), 16)
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${alpha})`
}

function sticker(g: G, kind: StickerKind, x: number, y: number, size: number, color: string, rot: number) {
  if (kind === 'paw') paw(g, x, y, size, color, rot)
  else if (kind === 'heart') heart(g, x, y, size, color)
  else if (kind === 'bone') bone(g, x, y, size, color, rot)
  else if (kind === 'fish') fish(g, x, y, size, color, rot)
  else star(g, x, y, size, color, rot)
}

/** Drops a few stickers on some of the given free spots (with a little jitter). */
function scatter(
  g: G,
  v: Variation,
  spots: [number, number][],
  count: number,
  color: (base: string) => string,
) {
  const free = [...spots]
  for (let i = 0; i < count && free.length; i++) {
    const [x, y] = free.splice(Math.floor(v.rand() * free.length), 1)[0]
    sticker(
      g,
      v.pick(v.stickerKinds),
      x + v.between(-22, 22),
      y + v.between(-22, 22),
      v.between(48, 96),
      color(v.pick(v.stickerColors)),
      v.between(-0.6, 0.6),
    )
  }
}

const rotate = <T>(arr: T[], by: number) => arr.map((_, i) => arr[(i + by) % arr.length])

async function tryImage(src?: string) {
  if (!src) return null
  try {
    return await loadImage(src)
  } catch {
    return null
  }
}

/* ------------------------------------------------------------------ */
/* Pôster: paper background, framed photo, chips, colored footer band  */
/* ------------------------------------------------------------------ */
const poster: CardLayout = {
  id: 'poster',
  label: 'Pôster',
  async draw(g, c, brand, v) {
    const [photo, logo, qr] = await Promise.all([
      tryImage(c.photoUrl),
      tryImage(LOGO_URL),
      tryImage(c.qr?.dataUrl),
    ])
    paperBackground(g, v.paper, v.pattern, v.patternSize)
    // stickers only in the margins: corners and the gutters beside the photo
    scatter(
      g,
      v,
      [
        [90, 110],
        [990, 110],
        [80, 300],
        [1000, 290],
        [70, 560],
        [1010, 540],
        [70, 820],
        [1010, 800],
      ],
      Math.round(v.between(3, 6)),
      (col) => rgba(col, v.between(0.2, 0.34)),
    )

    // kicker + name
    g.textAlign = 'center'
    g.fillStyle = C.brown
    g.font = '600 84px Fredoka, sans-serif'
    if (c.theme.accent === C.yellow) {
      // highlighter stroke behind urgent kickers ("Procura-se")
      const kw = g.measureText(c.kicker).width
      g.save()
      g.translate(W / 2, 100)
      g.rotate(-0.02)
      roundRect(g, -kw / 2 - 30, -38, kw + 60, 70, 14)
      g.fillStyle = C.yellow
      g.fill()
      g.restore()
      g.fillStyle = C.brown
    }
    g.fillText(c.kicker, W / 2, 125)
    fitFont(g, c.name, (px) => `400 ${px}px Pacifico, cursive`, 138, 70, W - 140)
    g.lineWidth = 14
    g.strokeStyle = C.white
    g.lineJoin = 'round'
    g.strokeText(c.name, W / 2, 270)
    g.fillStyle = c.theme.accent === C.yellow ? C.brown : c.theme.accent
    g.fillText(c.name, W / 2, 270)

    // measure everything below the photo first, then give the photo the rest
    const fh = qr ? 240 : 150
    const fy = H - fh - 30
    const chipFont = '600 38px Fredoka, sans-serif'
    const chips = layoutChips(g, c.chips, W - 100, chipFont, 64, 14)
    g.font = '700 34px Nunito, sans-serif'
    const info = c.info ? wrapLines(g, c.info, W - 140, 2) : []
    const contentH =
      chips.height + (info.length ? 24 + info.length * 44 : 0) + (c.progress ? 30 + 26 + 50 : 0)
    const photoTop = 320
    const polaroid = v.frame === 'polaroid'
    const below = polaroid ? 60 : 0 // polaroid's thick bottom edge
    const ph = Math.max(340, Math.min(600, fy - 40 - contentH - 56 - photoTop - below))
    const pw = Math.min(760, Math.round(ph * 1.27))
    const px = (W - pw) / 2

    g.save()
    g.translate(W / 2, photoTop + ph / 2)
    g.rotate(v.tilt)
    g.translate(-W / 2, -(photoTop + ph / 2))
    g.shadowColor = 'rgba(62, 42, 32,0.25)'
    g.shadowBlur = 30
    g.shadowOffsetY = 10
    if (polaroid) {
      g.fillStyle = C.white
      g.fillRect(px - 22, photoTop - 22, pw + 44, ph + 44 + below)
    } else {
      roundRect(g, px - 16, photoTop - 16, pw + 32, ph + 32, 48)
      g.fillStyle = c.theme.band
      g.fill()
    }
    g.shadowColor = 'transparent'
    if (polaroid) g.rect(px, photoTop, pw, ph)
    else roundRect(g, px, photoTop, pw, ph, 36)
    g.save()
    g.clip()
    if (photo) drawCover(g, photo, px, photoTop, pw, ph, c.photoCrop)
    else {
      g.fillStyle = C.peach
      g.fillRect(px, photoTop, pw, ph)
    }
    g.restore()
    if (polaroid) {
      // a strip of tape holding the photo
      g.save()
      g.translate(W / 2 + v.between(-120, 120), photoTop - 22)
      g.rotate(v.between(-0.12, 0.12))
      g.fillStyle = 'rgba(255,255,255,0.65)'
      g.fillRect(-95, -24, 190, 48)
      g.strokeStyle = 'rgba(62, 42, 32,0.08)'
      g.lineWidth = 2
      g.strokeRect(-95, -24, 190, 48)
      g.restore()
    }
    g.restore()
    // the two hearts on a top corner of the photo
    const right = v.rand() < 0.7
    const hx = right ? px + pw - 10 : px + 10
    heart(g, hx, photoTop + 10, 120, v.pick([C.coral, C.orange, C.coral]))
    heart(g, hx + (right ? 50 : -50), photoTop + 90, 60, v.pick([C.orange, C.green, C.coral]))

    let y = photoTop + ph + 56
    drawChips(g, chips.rows, {
      x: 50,
      y,
      maxW: W - 100,
      align: 'center',
      font: chipFont,
      chipH: 64,
      gap: 14,
      colors: rotate(c.theme.chipColors, v.chipOffset),
    })
    y += chips.height
    if (info.length) {
      y += 24
      g.textAlign = 'center'
      g.fillStyle = C.brown
      g.font = '700 34px Nunito, sans-serif'
      for (const line of info) {
        g.fillText(line, W / 2, y + 34)
        y += 44
      }
    }
    if (c.progress) {
      y += 30
      progressBar(g, 120, y, W - 240, 26, c.progress.pct, 'rgba(62, 42, 32,0.12)')
      y += 26
      g.textAlign = 'center'
      g.fillStyle = C.brown
      g.font = '700 34px Nunito, sans-serif'
      g.fillText(c.progress.label, W / 2, y + 42)
    }

    // footer band
    roundRect(g, 40, fy, W - 80, fh, 40)
    g.fillStyle = c.theme.band
    g.fill()
    if (logo) drawLogo(g, logo, 60, fy + (fh - 130) / 2, 130)
    const qrBox = qr ? 200 : 0
    const textX = 215
    const textW = W - 80 - textX + 40 - (qr ? qrBox + 40 : 40)
    const midY = fy + fh / 2
    g.textAlign = 'left'
    if (c.contactValue) {
      g.fillStyle = C.white
      g.font = '700 32px Nunito, sans-serif'
      g.fillText(c.contactLabel, textX, midY - 22)
      fitFont(g, c.contactValue, (px) => `600 ${px}px Fredoka, sans-serif`, 42, 26, textW)
      g.fillStyle = C.peach
      g.fillText(c.contactValue, textX, midY + 26)
      g.font = '600 24px Nunito, sans-serif'
      g.fillStyle = 'rgba(255,255,255,0.85)'
      g.fillText(brand, textX, midY + 66, textW)
    } else {
      // No contact configured: the brand alone, centered in the band.
      g.font = '700 34px Nunito, sans-serif'
      g.fillStyle = C.white
      g.fillText(brand, textX, midY + 12, textW)
    }
    if (qr) {
      const bx = W - 40 - 20 - qrBox
      const by = fy + (fh - qrBox) / 2
      roundRect(g, bx, by, qrBox, qrBox, 20)
      g.fillStyle = C.white
      g.fill()
      g.drawImage(qr, bx + 10, by + 10, qrBox - 20, qrBox - 20)
    }
  },
}

/* ------------------------------------------------------------------ */
/* Foto inteira: full-bleed photo, text over a dark gradient           */
/* ------------------------------------------------------------------ */
const photoLayout: CardLayout = {
  id: 'photo',
  label: 'Foto inteira',
  async draw(g, c, brand, v) {
    const [photo, logo, qr] = await Promise.all([
      tryImage(c.photoUrl),
      tryImage(LOGO_URL),
      tryImage(c.qr?.dataUrl),
    ])
    const shade = (a: number) => `rgba(${v.shade},${a})`
    g.fillStyle = photo ? `rgb(${v.shade})` : C.brown
    g.fillRect(0, 0, W, H)
    if (photo) {
      // ↕ can lift the photo up to half the card, clearing the text block for dogs
      // that sit low in the frame; the photo then fades into the shade below it.
      const edge = drawCover(g, photo, 0, 0, W, H, c.photoCrop, H * 0.5)
      if (edge < H) {
        const fade = g.createLinearGradient(0, edge - 160, 0, edge)
        fade.addColorStop(0, shade(0))
        fade.addColorStop(1, shade(1))
        g.fillStyle = fade
        g.fillRect(0, edge - 160, W, 161)
      }
    }

    const pad = 60
    // Kicker + name top-left; brand pill top-right with a short chip row (e.g. "Medicação")
    // under it, so the bottom block only carries details and contact. sideW keeps the
    // name clear of the pill and the stickers.
    const sideW = W - pad * 2 - 360
    const kickerH = 58
    const kickerY = 40
    const nameSize = fitFont(g, c.name, (px) => `400 ${px}px Pacifico, cursive`, 124, 72, sideW)
    const nameH = Math.round(nameSize * 1.42) // Pacifico descenders (p, g, j) are deep
    const chipFont = '600 30px Fredoka, sans-serif'
    const chipH = 50
    const chipColors = rotate(c.theme.chipColors, v.chipOffset).map((col) =>
      col === C.brown ? 'rgba(255,255,255,0.92)' : col,
    )
    const chipText = (bg: string) => (bg.startsWith('rgba(255') ? C.brown : C.white)
    const chips = layoutChips(g, c.chips, W - pad * 2, chipFont, chipH, 10)
    // the chip row under the pill must stop short of the name beside it
    g.font = `400 ${nameSize}px Pacifico, cursive`
    const topChipsW = W - pad * 2 - g.measureText(c.name).width - 40
    const chipsOnTop =
      c.chips.length > 0 && layoutChips(g, c.chips, topChipsW, chipFont, chipH, 10).rows.length === 1
    const topChipsY = 148
    const nameBottom = kickerY + kickerH + nameH

    // soft shade behind the brand pill and the name, for light photos
    const top = g.createLinearGradient(0, 0, 0, nameBottom + 140)
    top.addColorStop(0, shade(0.55))
    top.addColorStop(nameBottom / (nameBottom + 140), shade(0.3))
    top.addColorStop(1, shade(0))
    g.fillStyle = top
    g.fillRect(0, 0, W, nameBottom + 140)
    g.font = '600 36px Fredoka, sans-serif'
    const brandW = 96 + g.measureText('Peludinhos').width + 36
    const bx0 = W - 40 - brandW
    roundRect(g, bx0, 40, brandW, 88, 44)
    g.fillStyle = 'rgba(255,255,255,0.94)'
    g.fill()
    if (logo) drawLogo(g, logo, bx0 + 8, 48, 72)
    g.fillStyle = C.brown
    g.textAlign = 'left'
    g.fillText('Peludinhos', bx0 + 96, 97)
    // a couple of small white stickers under the brand pill
    scatter(
      g,
      v,
      [
        [W - 120, chipsOnTop ? 260 : 200],
        [W - 230, chipsOnTop ? 320 : 260],
        [W - 120, chipsOnTop ? 380 : 320],
      ],
      Math.round(v.between(1, 3)),
      () => 'rgba(255,255,255,0.8)',
    )

    // kicker pill
    g.font = '600 38px Fredoka, sans-serif'
    const kw = g.measureText(c.kicker).width + 48
    const kx = pad
    roundRect(g, kx, kickerY, kw, kickerH, kickerH / 2)
    g.fillStyle = c.theme.accent
    g.fill()
    g.fillStyle = c.theme.onAccent
    g.textAlign = 'left'
    g.textBaseline = 'middle'
    g.fillText(c.kicker, kx + 24, kickerY + kickerH / 2 + 2)
    g.textBaseline = 'alphabetic'

    // name
    g.font = `400 ${nameSize}px Pacifico, cursive`
    g.fillStyle = C.white
    g.textAlign = 'left'
    g.fillText(c.name, pad, kickerY + kickerH + nameSize * 0.98)
    if (chipsOnTop)
      drawChips(g, chips.rows, {
        x: 40, // right edge flush with the brand pill's
        y: topChipsY,
        maxW: W - 80,
        align: 'right',
        font: chipFont,
        chipH,
        gap: 10,
        colors: chipColors,
        textColor: chipText,
      })

    // Bottom stack: chips (when not on top), then a text column (description, progress,
    // contact) with the QR beside it. Both are bottom-aligned, so a QR taller than the
    // text never leaves a gap inside the column.
    const qrSize = qr ? 200 : 0
    const textW = W - pad * 2 - (qr ? qrSize + 40 : 0)
    g.font = '700 28px Nunito, sans-serif'
    const info = c.info ? wrapLines(g, c.info, textW, 3) : []
    const contactH = 98 // label, value and the brand line; the QR's bottom meets the brand line's baseline
    const colH =
      info.length * 37 +
      (c.progress ? (info.length ? 20 : 0) + 18 + 40 : 0) +
      (info.length || c.progress ? 22 : 0) +
      contactH
    const rowH = Math.max(colH, qrSize)
    const chipsH = chipsOnTop ? 0 : chips.height + 16
    let y = H - pad - chipsH - rowH

    const bottom = g.createLinearGradient(0, y - 220, 0, H)
    bottom.addColorStop(0, shade(0))
    bottom.addColorStop(0.35, shade(0.7))
    bottom.addColorStop(1, shade(0.94))
    g.fillStyle = bottom
    g.fillRect(0, y - 220, W, H - y + 220)

    if (!chipsOnTop) {
      drawChips(g, chips.rows, {
        x: pad,
        y,
        maxW: W - pad * 2,
        align: 'left',
        font: chipFont,
        chipH,
        gap: 10,
        colors: chipColors,
        textColor: chipText,
      })
      y += chipsH
    }
    const rowTop = y

    // text column
    y = rowTop + rowH - colH
    g.textAlign = 'left'
    if (info.length) {
      g.fillStyle = 'rgba(255,255,255,0.92)'
      g.font = '700 28px Nunito, sans-serif'
      for (const line of info) {
        g.fillText(line, pad, y + 28)
        y += 37
      }
    }
    if (c.progress) {
      if (info.length) y += 20
      progressBar(g, pad, y, textW, 18, c.progress.pct, 'rgba(255,255,255,0.25)')
      y += 18
      g.fillStyle = C.white
      g.font = '700 28px Nunito, sans-serif'
      g.fillText(c.progress.label, pad, y + 35, textW)
      y += 40
    }
    if (info.length || c.progress) y += 22
    if (c.contactValue) {
      g.fillStyle = C.peach
      g.font = '700 26px Nunito, sans-serif'
      g.fillText(c.contactLabel, pad, y + 24)
      fitFont(g, c.contactValue, (px) => `600 ${px}px Fredoka, sans-serif`, 38, 24, textW)
      g.fillStyle = C.white
      g.fillText(c.contactValue, pad, y + 66)
    } else y -= 66 // no contact configured: the brand line moves up
    g.font = '600 22px Nunito, sans-serif'
    g.fillStyle = 'rgba(255,255,255,0.7)'
    g.fillText(brand, pad, y + 98, textW)

    if (qr) {
      const bx = W - pad - qrSize
      const by = rowTop + rowH - qrSize
      roundRect(g, bx, by, qrSize, qrSize, 20)
      g.fillStyle = C.white
      g.fill()
      g.drawImage(qr, bx + 10, by + 10, qrSize - 20, qrSize - 20)
    }
  },
}

export const layouts: CardLayout[] = [poster, photoLayout]
