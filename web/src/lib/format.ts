import type { Cents, ISODate, Timestamp } from '@/types/models'

const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })

/** Every date the UI shows is in the group's time zone, never the visitor's (spec §8). */
export const TZ = 'America/Bahia'

export function money(cents: Cents): string {
  return brl.format(cents / 100)
}

/** Parses "12,50" / "1.234,56" / "12.5" into centavos. Returns null if invalid. */
export function parseMoney(input: string): Cents | null {
  let s = input.trim().replace(/[R$\s]/g, '')
  if (!s) return null
  if (s.includes(',')) s = s.replace(/\./g, '').replace(',', '.')
  const n = Number(s)
  if (!Number.isFinite(n) || n < 0) return null
  return Math.round(n * 100)
}

const dayFmt = new Intl.DateTimeFormat('en-CA', {
  timeZone: TZ,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

/** The calendar day (`YYYY-MM-DD`) of a timestamp or date in America/Bahia. */
export function toDay(d: ISODate | Timestamp | Date): ISODate {
  if (typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d)) return d
  return dayFmt.format(typeof d === 'string' ? new Date(d) : d)
}

/** Noon UTC of that day: formatting it in Bahia (UTC−3) never shifts the day. */
function dayDate(d: ISODate | Timestamp): Date {
  return new Date(`${toDay(d)}T12:00:00Z`)
}

export function dateLong(d: ISODate | Timestamp): string {
  return dayDate(d).toLocaleDateString('pt-BR', {
    timeZone: TZ,
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

export function dateShort(d: ISODate | Timestamp): string {
  return dayDate(d).toLocaleDateString('pt-BR', {
    timeZone: TZ,
    day: '2-digit',
    month: '2-digit',
    year: '2-digit',
  })
}

export function monthName(month: string): string {
  const name = new Date(`${month}-15T12:00:00Z`).toLocaleDateString('pt-BR', { timeZone: TZ, month: 'long' })
  return name.charAt(0).toUpperCase() + name.slice(1)
}

export function monthYear(month: string): string {
  return `${monthName(month)} ${month.slice(0, 4)}`
}

/** "hoje", "ontem", "há 3 dias", "há 2 semanas", "há 4 meses". */
export function relativeDays(d: ISODate | Timestamp): string {
  const days = Math.round((dayDate(todayISO()).getTime() - dayDate(d).getTime()) / 86_400_000)
  if (days <= 0) return 'hoje'
  if (days === 1) return 'ontem'
  if (days < 14) return `há ${days} dias`
  if (days < 60) return `há ${Math.round(days / 7)} semanas`
  return `há ${Math.round(days / 30)} meses`
}

/** Today in America/Bahia. */
export function todayISO(): ISODate {
  return toDay(new Date())
}

export function shiftMonth(month: string, delta: number): string {
  const [y, m] = month.split('-').map(Number)
  const d = new Date(Date.UTC(y, m - 1 + delta, 1))
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}`
}

export function percent(part: number, total: number): number {
  if (total <= 0) return 0
  return Math.min(100, Math.round((part / total) * 100))
}
