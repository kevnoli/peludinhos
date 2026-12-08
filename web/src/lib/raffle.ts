import { money } from '@/lib/format'
import type { Raffle } from '@/types/models'

/** The draw happened once any prize has its winning number. */
export const raffleDrawn = (r: Raffle) => r.prizes.some((p) => p.winning_number !== null)

export const availableCount = (r: Raffle) => r.number_count - r.sold_numbers.length

/** "6", "6 e 20", "6, 20 e 24". */
export function listNumbers(numbers: number[]): string {
  const labels = [...numbers].sort((a, b) => a - b).map(String)
  return labels.length < 2 ? (labels[0] ?? '') : `${labels.slice(0, -1).join(', ')} e ${labels.at(-1)}`
}

/** wa.me message asking for the chosen numbers, with the total to pay. */
export function raffleLink(phone: string, title: string, r: Raffle, numbers: number[]): string {
  const one = numbers.length === 1
  const total = one
    ? money(r.price_cents)
    : `${numbers.length} × ${money(r.price_cents)} = ${money(numbers.length * r.price_cents)}`
  const text = `Oi! Quero ${one ? 'o número' : 'os números'} ${listNumbers(numbers)} da rifa *${title}* dos Peludinhos (${total}).`
  return `https://wa.me/${phone}?text=${encodeURIComponent(text)}`
}
