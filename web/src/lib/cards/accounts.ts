/**
 * The month's accounts as one image for the group (Prestação de contas): the
 * total, a tile per category with its share, and the rescues and adoptions.
 * No expense list: every expense is in the PDF and on the site. Feed 3:4 or
 * Stories 9:16; the content block grows to fill the frame (up to MAX_SCALE)
 * and is centered in its safe area.
 */
import { money, monthName } from '@/lib/format'
import { categoryLabel } from '@/lib/labels'
import type { ExpenseCategory, MonthlyReport } from '@/types/models'
import {
  C,
  FORMATS,
  W,
  ensureFonts,
  fitFont,
  loadImage,
  roundRect,
  wrapLines,
  type CardFormat,
  type G,
} from './draw'

const LOGO_URL = '/brand/logo-horizontal.png'
const M = 72
const INNER = W - 2 * M
const MUTED = '#7A6558'
const LINE = '#E8E5E4'
const LIP = '#E8DDD1'
const GAP = 50

/** Spelled out here: the image is read outside the app, where "LT" isn't known. */
const LABEL: Record<ExpenseCategory, string> = { ...categoryLabel, foster: 'Lar temporário' }

export interface AccountsCard {
  report: MonthlyReport
  /** The site without the scheme, e.g. "peludinhos.example.com". */
  site: string
}

const TILE_H = 168
const TILE_GAP = 22
/** How much the main block may grow to fill a tall frame (Stories). */
const MAX_SCALE = 1.4

function plural(n: number, one: string, many: string) {
  return `${n} ${n === 1 ? one : many}`
}

function spaced(g: G, px: number) {
  if ('letterSpacing' in g) g.letterSpacing = `${px}px`
}

/**
 * Height of the main block (header, tiles, rescues/adoptions) and the pet boxes'
 * name lines, with every size multiplied by k.
 */
function measure(g: G, card: AccountsCard, k: number) {
  const { report } = card
  const tileRows = Math.ceil(report.by_category.length / 2)
  const tiles = tileRows ? (tileRows * TILE_H + (tileRows - 1) * TILE_GAP) * k : 0
  const boxes = petBoxes(g, report, k)
  const petH = boxes.length ? (40 + 38 + 10 + Math.max(...boxes.map((b) => b.lines.length)) * 38) * k : 0
  const header = (34 + 14 + 132 + 14 + 38) * k
  return {
    boxes,
    petH,
    height: header + (tiles ? GAP * k + tiles : 0) + (petH ? GAP * k + petH : 0),
  }
}

/** The biggest k (up to MAX_SCALE) at which the main block fits the free height. */
function fit(g: G, card: AccountsCard, free: number) {
  let k = Math.max(1, Math.min(MAX_SCALE, free / measure(g, card, 1).height))
  let m = measure(g, card, k)
  while (k > 1 && m.height > free) {
    k = Math.max(1, k - 0.05)
    m = measure(g, card, k)
  }
  return { k, ...m }
}

function petBoxes(g: G, report: MonthlyReport, k: number) {
  const adopted = [...new Map(report.adoptions.map((a) => [a.id, a.name])).values()]
  const boxes = [
    report.rescues.length && {
      title: plural(report.rescues.length, 'resgate', 'resgates'),
      names: report.rescues.map((a) => a.name),
      bg: C.peach,
      fg: C.brown,
    },
    report.adoptions.length && {
      title: plural(report.adoptions.length, 'adoção', 'adoções'),
      names: adopted,
      bg: C.green,
      fg: C.white,
    },
  ].filter((b) => !!b)
  const w = boxes.length === 2 ? (INNER - TILE_GAP) / 2 : INNER
  g.font = `400 ${30 * k}px Nunito, sans-serif`
  return boxes.map((b) => {
    const text = b.names.length > 1 ? `${b.names.slice(0, -1).join(', ')} e ${b.names.at(-1)}` : b.names[0]
    return { ...b, w, lines: wrapLines(g, text, w - 72 * k, 2) }
  })
}

export async function renderAccountsCard(
  canvas: HTMLCanvasElement,
  card: AccountsCard,
  { format = 'feed' }: { format?: CardFormat } = {},
) {
  await Promise.all([ensureFonts(), document.fonts.load('400 30px Nunito').catch(() => undefined)])
  const logo = await loadImage(LOGO_URL).catch(() => null)
  const frame = FORMATS[format]
  canvas.width = W
  canvas.height = frame.h
  const g = canvas.getContext('2d')!
  const { report, site } = card

  g.fillStyle = C.cream
  g.fillRect(0, 0, W, frame.h)
  g.fillStyle = C.green
  g.fillRect(0, 0, W, 22)

  // Footer: logo on the left, the link on the right.
  const bottom = frame.h - frame.safeBottom - 58
  const logoH = 104
  const logoW = logo ? (logo.width / logo.height) * logoH : 0
  if (logo) g.drawImage(logo, M, bottom - logoH, logoW, logoH)
  const link = `${site}/prestacao-de-contas/${report.month}`
  const linkW = INNER - logoW - 36
  g.textAlign = 'right'
  g.textBaseline = 'alphabetic'
  g.fillStyle = MUTED
  g.font = '400 26px Nunito, sans-serif'
  g.fillText('Lista completa e recibos:', W - M, bottom - 56)
  g.fillStyle = C.brown
  fitFont(g, link, (px) => `700 ${px}px Nunito, sans-serif`, 27, 16, linkW)
  g.fillText(link, W - M, bottom - 18)

  // Main block, scaled up to fill a tall frame, centered between the top and the footer.
  const top = frame.safeTop + 22 + M
  const free = bottom - logoH - GAP - top
  const { k, boxes, petH, height } = fit(g, card, free)
  const z = (n: number) => n * k
  let y = top + Math.max(0, (free - height) / 2)

  g.textAlign = 'center'
  g.fillStyle = C.green
  g.font = `600 ${z(26)}px Fredoka, sans-serif`
  spaced(g, z(4))
  const year = report.month.slice(0, 4)
  g.fillText(`PRESTAÇÃO DE CONTAS · ${monthName(report.month).toUpperCase()} ${year}`, W / 2, y + z(27))
  spaced(g, 0)
  y += z(34 + 14)
  g.fillStyle = C.brown
  const total = money(report.total_cents)
  fitFont(g, total, (px) => `600 ${px}px Fredoka, sans-serif`, z(132), 60, INNER)
  g.fillText(total, W / 2, y + z(112))
  y += z(132 + 14)
  g.fillStyle = MUTED
  g.font = `400 ${z(30)}px Nunito, sans-serif`
  const n = report.expenses.length
  g.fillText(
    n ? `gastos em ${plural(n, 'lançamento', 'lançamentos')}` : 'nenhum gasto neste mês',
    W / 2,
    y + z(30),
  )
  y += z(38)

  // A tile per category, two per row, biggest first (the API's order).
  if (report.by_category.length) {
    y += z(GAP)
    const gap = z(TILE_GAP)
    const tileH = z(TILE_H)
    const half = (INNER - gap) / 2
    const count = report.by_category.length
    report.by_category.forEach((c, i) => {
      // An odd last tile takes the whole row.
      const tw = i === count - 1 && i % 2 === 0 ? INNER : half
      const x = M + (i % 2) * (half + gap)
      const ty = y + Math.floor(i / 2) * (tileH + gap)
      const share = report.total_cents ? c.total_cents / report.total_cents : 0
      roundRect(g, x, ty + z(5), tw, tileH, z(29))
      g.fillStyle = LIP
      g.fill()
      roundRect(g, x, ty, tw, tileH, z(29))
      g.fillStyle = C.white
      g.fill()
      g.strokeStyle = LINE
      g.lineWidth = 2
      g.stroke()
      const pad = z(28)
      g.textAlign = 'left'
      g.fillStyle = C.brown
      g.font = `600 ${z(32)}px Fredoka, sans-serif`
      g.fillText(LABEL[c.category], x + pad, ty + pad + z(30))
      g.textAlign = 'right'
      g.fillStyle = MUTED
      g.font = `400 ${z(25)}px Nunito, sans-serif`
      g.fillText(`${Math.round(share * 100)}%`, x + tw - pad, ty + pad + z(28))
      g.textAlign = 'left'
      g.fillStyle = C.brown
      fitFont(g, money(c.total_cents), (px) => `700 ${px}px Nunito, sans-serif`, z(42), 28, tw - 2 * pad)
      g.fillText(money(c.total_cents), x + pad, ty + pad + z(92))
      const barH = z(11)
      const barY = ty + tileH - pad - barH
      roundRect(g, x + pad, barY, tw - 2 * pad, barH, barH / 2)
      g.fillStyle = C.cream
      g.fill()
      if (share > 0) {
        roundRect(g, x + pad, barY, Math.max(barH, (tw - 2 * pad) * share), barH, barH / 2)
        g.fillStyle = C.orange
        g.fill()
      }
    })
    const rows = Math.ceil(report.by_category.length / 2)
    y += rows * tileH + (rows - 1) * gap
  }

  // Rescues and adoptions, by name.
  if (petH) {
    y += z(GAP)
    boxes.forEach((b, i) => {
      const x = M + i * (b.w + TILE_GAP)
      roundRect(g, x, y, b.w, petH, z(29))
      g.fillStyle = b.bg
      g.fill()
      g.textAlign = 'left'
      g.fillStyle = b.fg
      g.font = `600 ${z(32)}px Fredoka, sans-serif`
      g.fillText(b.title, x + z(36), y + z(20 + 32))
      g.font = `400 ${z(30)}px Nunito, sans-serif`
      b.lines.forEach((line, j) => g.fillText(line, x + z(36), y + z(20 + 38 + 10 + 30 + j * 38)))
    })
  }
  g.textAlign = 'left'
}
