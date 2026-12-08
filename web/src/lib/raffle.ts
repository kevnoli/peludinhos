import { money } from '@/lib/format'
import type { Fundraiser, Raffle, RaffleBuyer } from '@/types/models'

/** The draw happened once any prize has its winning number. */
export const raffleDrawn = (r: Raffle) => r.prizes.some((p) => p.winning_number !== null)

/** The public can still pick numbers. */
export const salesOpen = (f: Fundraiser & { raffle: Raffle }) =>
  f.status === 'open' && !f.raffle.sales_closed_at && !raffleDrawn(f.raffle)

/** Every prize has its number. */
export const drawFinished = (r: Raffle) =>
  r.prizes.length > 0 && r.prizes.every((p) => p.winning_number !== null)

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

/** Admin: who bought number `n`, if a name was kept. */
export const buyerOf = (r: Raffle, n: number) => r.buyers?.find((b) => b.numbers.includes(n))

/** The prizes this buyer's numbers won. */
export const prizesWon = (r: Raffle, b: RaffleBuyer) =>
  r.prizes.filter((p) => p.winning_number !== null && b.numbers.includes(p.winning_number))

/** Admin: wa.me message to a buyer. After the draw it tells the winners;
 * before, it confirms their numbers and the total. */
export function buyerLink(title: string, r: Raffle, b: RaffleBuyer): string {
  const first = b.name.split(/\s+/)[0]
  const won = prizesWon(r, b)
  const one = b.numbers.length === 1
  const text = won.length
    ? `Oi, ${first}! ${won
        .map((p) => `O número ${p.winning_number} ganhou *${p.name}*`)
        .join('; ')} na rifa *${title}* dos Peludinhos! Parabéns! 🎉`
    : `Oi, ${first}! ${one ? 'Seu número' : 'Seus números'} da rifa *${title}* dos Peludinhos: ${listNumbers(b.numbers)} (${money(b.numbers.length * r.price_cents)}). Obrigada pela ajuda!`
  return `https://wa.me/${b.whatsapp}?text=${encodeURIComponent(text)}`
}
