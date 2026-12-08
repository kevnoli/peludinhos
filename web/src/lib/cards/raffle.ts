/**
 * The raffle flyer: the number grid with the sold ones crossed out, the prizes,
 * the Pix and who sells the numbers. Drawn from the raffle as it is now, so a
 * new image always matches the site. Fits Feed 3:4 or Stories 9:16: text and
 * cells shrink until everything fits; a seed picks the colors (?v, like the
 * other cards).
 */
import { requestContact } from '@/lib/animal'
import { dateShort, money } from '@/lib/format'
import { whatsappDisplay } from '@/lib/people'
import { raffleDrawn } from '@/lib/raffle'
import type { Fundraiser, Raffle, Settings } from '@/types/models'
import {
  C,
  FORMATS,
  W,
  drawLogo,
  ensureFonts,
  fitFont,
  loadImage,
  paperBackground,
  roundRect,
  wrapLines,
  type CardFormat,
  type G,
} from './draw'
import { hashSeed, makeVariation, type Variation } from './variation'

const LOGO_URL = '/brand/logo-512.png'
const M = 44
/** Space kept clear at the top and bottom of the frame (inside stories' safe areas). */
const PAD = 28

export interface RaffleCard {
  fundraiser: Fundraiser & { raffle: Raffle }
  settings: Settings
  /** Where people pick their numbers, e.g. "peludinhos.example.com/ajude". */
  site: string
}

/** Colors picked by the seed. Cells always carry white numbers. */
interface Theme {
  cell: string
  sold: string
  cross: string
  band: string
  accent: string
  prizeColors: [string, string]
  prizeBg: string
}

const THEMES: Theme[] = [
  {
    cell: C.green,
    sold: '#2F4A30',
    cross: C.coral,
    band: C.brown,
    accent: C.coral,
    prizeColors: [C.green, C.coral],
    prizeBg: 'rgba(251, 211, 168, 0.55)',
  },
  {
    cell: C.brown,
    sold: '#1E140F',
    cross: C.coral,
    band: C.green,
    accent: C.coral,
    prizeColors: [C.brown, C.green],
    prizeBg: 'rgba(78, 125, 79, 0.14)',
  },
  {
    cell: '#C94A5C',
    sold: '#5A1F2A',
    cross: C.yellow,
    band: C.brown,
    accent: C.green,
    prizeColors: [C.coral, C.brown],
    prizeBg: 'rgba(232, 87, 106, 0.13)',
  },
  {
    cell: '#C96A12',
    sold: C.brown,
    cross: C.coral,
    band: C.green,
    accent: C.coral,
    prizeColors: [C.green, '#C96A12'],
    prizeBg: 'rgba(242, 140, 40, 0.16)',
  },
]

export const defaultRaffleSeed = (fundraiserId: string) => hashSeed(`${fundraiserId}:raffle`)

const head = (px: number) => `600 ${px}px Fredoka`
const body = (px: number) => `700 ${px}px Nunito`

/** Sizes for one attempt: `k` scales all text, the grid has `cols` columns of `ch`-tall cells. */
interface Fit {
  k: number
  cols: number
  /** Cell width and height: about square, so the grid comes out about square too. */
  cw: number
  ch: number
}

const gridGap = (cols: number) => (cols > 20 ? 4 : cols > 15 ? 6 : 8)
/** The widest a cell can be with `cols` columns across the page. */
const cellW = (cols: number) => (W - 2 * M - gridGap(cols) * (cols - 1)) / cols
/** As many columns as rows, or one more: 100 → 10×10, 300 → 18×17. */
const gridCols = (n: number) => Math.ceil(Math.sqrt(n))
/** Cells a little wider than tall, so three digits still fit. */
const CELL_RATIO = 1.2
const gridHeight = (n: number, f: Fit) => {
  const rows = Math.ceil(n / f.cols)
  return rows * f.ch + (rows - 1) * gridGap(f.cols)
}

function centered(g: G, text: string, y: number) {
  g.textAlign = 'center'
  g.fillText(text, W / 2, y)
}

/**
 * Draws everything from `y0` and returns the height used. With `measure`,
 * nothing is painted (the grid is skipped too): only the height counts.
 */
function draw(
  g: G,
  card: RaffleCard,
  logo: HTMLImageElement | null,
  t: Theme,
  fit: Fit,
  y0: number,
  measure: boolean,
): number {
  const { fundraiser: f, settings: s } = card
  const r = f.raffle
  const { k } = fit
  const drawn = raffleDrawn(r)
  const paint = (fn: () => void) => {
    if (!measure) fn()
  }
  g.textBaseline = 'alphabetic'
  let y = y0

  // Brand on the left, "Rifa" on the right.
  const logoSize = Math.round(104 * k)
  paint(() => {
    if (logo) drawLogo(g, logo, M, y, logoSize)
    g.textAlign = 'left'
    g.fillStyle = C.green
    g.font = head(42 * k)
    g.fillText('Peludinhos', M + logoSize + 16, y + logoSize * 0.48)
    g.font = head(30 * k)
    g.fillText('Causa Animal', M + logoSize + 16, y + logoSize * 0.82)
    if (s.instagram) {
      g.font = body(24 * k)
      g.fillText(
        s.instagram.startsWith('@') ? s.instagram : `@${s.instagram}`,
        M + logoSize + 16,
        y + logoSize * 1.12,
      )
    }
    g.textAlign = 'right'
    g.fillStyle = t.accent
    g.font = `400 ${Math.round(124 * k)}px Pacifico`
    // The script's capitals rise well above the baseline: keep them inside the frame.
    g.fillText('Rifa', W - M, y + logoSize * 1.05)
  })
  y += logoSize + (s.instagram ? 84 : 64) * k

  // The request, the price, the draw date.
  g.font = head(54 * k)
  for (const line of wrapLines(g, f.title, W - 2 * M, 2)) {
    paint(() => {
      g.fillStyle = C.brown
      centered(g, line, y)
    })
    y += 62 * k
  }

  const pills = [`1 número = ${money(r.price_cents)}`]
  if (r.draw_at && !drawn) pills.push(`Sorteio ${dateShort(r.draw_at)}`)
  if (r.sales_closed_at && !drawn) pills.push('Vendas encerradas')
  const pillH = 58 * k
  g.font = body(30 * k)
  const widths = pills.map((p) => g.measureText(p).width + 48 * k)
  paint(() => {
    let x = (W - widths.reduce((a, b) => a + b, 0) - 14 * (pills.length - 1)) / 2
    pills.forEach((p, i) => {
      roundRect(g, x, y - 18 * k, widths[i], pillH, pillH / 2)
      g.fillStyle = i === 0 ? C.brown : t.cell
      g.fill()
      g.fillStyle = C.white
      g.textAlign = 'center'
      g.fillText(p, x + widths[i] / 2, y - 18 * k + pillH / 2 + 11 * k)
      x += widths[i] + 14
    })
  })
  y += pillH + 36 * k

  // "Serão 13 ganhadores!" / "Sorteio realizado!"
  g.font = head(44 * k)
  if (drawn || r.prizes.length > 1) {
    paint(() => {
      if (drawn) {
        g.fillStyle = C.green
        centered(g, 'Sorteio realizado!', y)
        return
      }
      const parts = ['Serão ', `${r.prizes.length}`, ' ganhadores!']
      let px = (W - parts.reduce((a, p) => a + g.measureText(p).width, 0)) / 2
      g.textAlign = 'left'
      parts.forEach((p, i) => {
        g.fillStyle = i === 1 ? t.accent : C.brown
        g.fillText(p, px, y)
        px += g.measureText(p).width
      })
    })
    y += 26 * k
  } else y -= 24 * k

  // Band: Pix and who sells the numbers.
  const contact = requestContact(f, s)
  const lines = [
    s.pix_key ? `Pix: ${s.pix_key}${s.pix_holder ? ` (${s.pix_holder})` : ''}` : '',
    contact.whatsapp
      ? `Números com ${[contact.name, whatsappDisplay(contact.whatsapp)].filter(Boolean).join(' · ')}`
      : '',
  ].filter(Boolean)
  if (lines.length) {
    y += 14 * k
    const lineH = 44 * k
    const bandH = 28 * k + lines.length * lineH
    paint(() => {
      g.fillStyle = t.band
      g.fillRect(0, y, W, bandH)
      g.fillStyle = C.white
      lines.forEach((line, i) => {
        fitFont(g, line, body, Math.round(30 * k), 16, W - 2 * M)
        centered(g, line, y + 14 * k + (i + 0.78) * lineH)
      })
    })
    y += bandH
  }

  // The grid.
  y += 22 * k
  paint(() => drawGrid(g, r, t, fit, y))
  y += gridHeight(r.number_count, fit) + 22 * k

  // Prizes in up to three columns, colors alternating like the flyers.
  if (r.prizes.length) {
    const top = y
    const cols = r.prizes.length <= 4 ? 1 : r.prizes.length <= 12 ? 2 : 3
    const colGap = 28
    const colW = (W - 2 * M - colGap * (cols - 1)) / cols
    const px = Math.round((cols === 3 ? 26 : 30) * k)
    const lineH = px * 1.22
    g.font = body(px)
    const items = r.prizes.map((p, i) => ({
      lines: wrapLines(g, p.winning_number ? `Nº ${p.winning_number}: ${p.name}` : p.name, colW - px, 2),
      color: t.prizeColors[i % 2],
    }))
    const perCol = Math.ceil(items.length / cols)
    const itemH = (it: (typeof items)[number]) => it.lines.length * lineH + 6 * k
    const colH = (c: number) => items.slice(c * perCol, (c + 1) * perCol).reduce((a, it) => a + itemH(it), 0)
    const listH = Math.max(...Array.from({ length: cols }, (_, c) => colH(c)))
    const titleH = 58 * k
    const blockH = 18 * k + titleH + listH + 16 * k
    paint(() => {
      g.fillStyle = t.prizeBg
      g.fillRect(0, top, W, blockH)
      g.fillStyle = C.brown
      g.font = head(46 * k)
      centered(g, drawn ? 'Prêmios e ganhadores' : 'Prêmios', top + 18 * k + titleH * 0.72)
      g.font = body(px)
      g.textAlign = 'left'
      items.forEach((it, i) => {
        const c = Math.floor(i / perCol)
        const before = items.slice(c * perCol, i).reduce((a, x) => a + itemH(x), 0)
        const ix = M + c * (colW + colGap)
        const iy = top + 18 * k + titleH + before
        g.fillStyle = it.color
        g.fillText('•', ix, iy + lineH * 0.8)
        it.lines.forEach((line, j) => g.fillText(line, ix + px * 0.8, iy + (j + 0.8) * lineH))
      })
    })
    y += blockH
  }

  // Where to pick a number.
  if (!drawn && f.status === 'open' && !r.sales_closed_at) {
    y += 44 * k
    paint(() => {
      g.fillStyle = C.green
      const text = `Escolha seus números em ${card.site}`
      fitFont(g, text, body, Math.round(28 * k), 16, W - 2 * M)
      centered(g, text, y)
    })
    y += 8 * k
  }
  return y - y0
}

function drawGrid(g: G, r: Raffle, t: Theme, fit: Fit, top: number) {
  const winners = new Set(r.prizes.map((p) => p.winning_number).filter((n) => n !== null))
  const sold = new Set(r.sold_numbers)
  const { cols, cw, ch } = fit
  const gap = gridGap(cols)
  // Narrower than the page when the height runs out first: keep it centered.
  const left = (W - cols * cw - (cols - 1) * gap) / 2
  const numPx = fitFont(g, String(r.number_count), head, Math.round(ch * 0.58), 10, cw * 0.84)
  g.font = head(numPx)
  g.textAlign = 'center'
  g.lineCap = 'round'
  for (let n = 1; n <= r.number_count; n++) {
    const x = left + ((n - 1) % cols) * (cw + gap)
    const y = top + Math.floor((n - 1) / cols) * (ch + gap)
    const won = winners.has(n)
    const isSold = sold.has(n) && !won
    roundRect(g, x, y, cw, ch, Math.min(12, cw / 5))
    g.fillStyle = won ? C.yellow : isSold ? t.sold : t.cell
    g.fill()
    g.fillStyle = won ? C.brown : isSold ? 'rgba(255,255,255,0.45)' : C.white
    g.fillText(String(n), x + cw / 2, y + ch / 2 + numPx * 0.36)
    if (isSold) {
      const p = Math.min(cw, ch) * 0.18
      g.strokeStyle = t.cross
      g.lineWidth = Math.max(2.5, cw / 14)
      g.beginPath()
      g.moveTo(x + p, y + p)
      g.lineTo(x + cw - p, y + ch - p)
      g.moveTo(x + cw - p, y + p)
      g.lineTo(x + p, y + ch - p)
      g.stroke()
    }
  }
}

/** The biggest text and cells that fit the frame: text shrinks only when the cells get too small to read. */
function bestFit(g: G, card: RaffleCard, logo: HTMLImageElement | null, t: Theme, avail: number): Fit {
  const n = card.fundraiser.raffle.number_count
  const cols = gridCols(n)
  const rows = Math.ceil(n / cols)
  const sized = (k: number): Fit => {
    const empty = { k, cols, cw: 0, ch: 0 }
    const fixed = draw(g, card, logo, t, empty, 0, true) - gridHeight(n, empty)
    const room = (avail - fixed - gridGap(cols) * (rows - 1)) / rows
    const ch = Math.max(10, Math.min(room, cellW(cols) / CELL_RATIO))
    return { k, cols, cw: Math.min(cellW(cols), ch * CELL_RATIO), ch }
  }
  for (let k = 1; k > 0.6; k -= 0.05) {
    const fit = sized(k)
    // Numbers at least ~20px tall before giving up text size.
    if (fit.ch >= 34) return fit
  }
  // Hundreds of numbers and prizes in a feed post: the cells get small.
  return sized(0.6)
}

export async function renderRaffleCard(
  canvas: HTMLCanvasElement,
  card: RaffleCard,
  { seed, format = 'feed' }: { seed?: number; format?: CardFormat } = {},
) {
  await ensureFonts()
  const logo = await loadImage(LOGO_URL).catch(() => null)
  const v: Variation = makeVariation(seed ?? defaultRaffleSeed(card.fundraiser.id))
  const t = THEMES[Math.floor(v.rand() * THEMES.length)]
  const frame = FORMATS[format]
  canvas.width = W
  canvas.height = frame.h
  const g = canvas.getContext('2d')!
  const top = frame.safeTop + PAD
  const avail = frame.h - frame.safeBottom - PAD - top
  const fit = bestFit(g, card, logo, t, avail)
  const used = draw(g, card, logo, t, fit, 0, true)
  paperBackground(g, v.paper, v.pattern, v.patternSize)
  draw(g, card, logo, t, fit, top + Math.max(0, (avail - used) / 2), false)
}
