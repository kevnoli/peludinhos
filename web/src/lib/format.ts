import type { Cents, ISODate } from '@/types/models'

const brl = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })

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

function fromISO(d: ISODate): Date {
  const [y, m, day] = d.split('-').map(Number)
  return new Date(y, m - 1, day)
}

export function dateLong(d: ISODate): string {
  return fromISO(d).toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' })
}

export function dateShort(d: ISODate): string {
  return fromISO(d).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: '2-digit' })
}

export function monthName(month: string): string {
  const [y, m] = month.split('-').map(Number)
  const name = new Date(y, m - 1, 1).toLocaleDateString('pt-BR', { month: 'long' })
  return name.charAt(0).toUpperCase() + name.slice(1)
}

export function monthYear(month: string): string {
  return `${monthName(month)} ${month.slice(0, 4)}`
}

/** "hoje", "ontem", "há 3 dias", "há 2 semanas", "há 4 meses". */
export function relativeDays(d: ISODate): string {
  const days = Math.round((fromISO(todayISO()).getTime() - fromISO(d).getTime()) / 86_400_000)
  if (days <= 0) return 'hoje'
  if (days === 1) return 'ontem'
  if (days < 14) return `há ${days} dias`
  if (days < 60) return `há ${Math.round(days / 7)} semanas`
  return `há ${Math.round(days / 30)} meses`
}

export function todayISO(): ISODate {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function shiftMonth(month: string, delta: number): string {
  const [y, m] = month.split('-').map(Number)
  const d = new Date(y, m - 1 + delta, 1)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

export function percent(part: number, total: number): number {
  if (total <= 0) return 0
  return Math.min(100, Math.round((part / total) * 100))
}
