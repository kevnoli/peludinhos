import { money } from '@/lib/format'
import { normalizeWhatsapp } from '@/lib/people'
import type { BazaarItem, BazaarStatus, Settings } from '@/types/models'

export const bazaarStatusLabel: Record<BazaarStatus, string> = {
  available: 'Disponível',
  reserved: 'Reservado',
  sold: 'Vendido',
}

export const bazaarStatuses: BazaarStatus[] = ['available', 'reserved', 'sold']

/** "R$ 25,00" or "A combinar" (spec §6). */
export const priceLabel = (item: Pick<BazaarItem, 'price_cents'>) =>
  item.price_cents ? money(item.price_cents) : 'A combinar'

/** The bazar's WhatsApp: its own number, else the adoption contact's. Empty if neither is set. */
export function bazaarWhatsapp(s: Settings | null): string {
  if (!s) return ''
  return s.bazar_whatsapp || normalizeWhatsapp(s.adoption_contact_phone)
}

/** Who answers for this item: its own number, else the bazar's default. */
export const itemWhatsapp = (s: Settings | null, item: Pick<BazaarItem, 'whatsapp'>) =>
  item.whatsapp || bazaarWhatsapp(s)

export const bazaarItemUrl = (item: Pick<BazaarItem, 'slug'>) => `${location.origin}/bazar/${item.slug}`

/** wa.me link with a ready message naming the item, so the admin knows which one it is. */
export function interestLink(phone: string, item: Pick<BazaarItem, 'name' | 'slug' | 'price_cents'>): string {
  const price = item.price_cents ? money(item.price_cents) : 'preço a combinar'
  const text = `Oi! Tenho interesse no item *${item.name}* (${price}) do bazar dos Peludinhos:\n${bazaarItemUrl(item)}`
  return `https://wa.me/${phone}?text=${encodeURIComponent(text)}`
}

/** One wa.me message listing every item in the bag, with the total of the priced ones. */
export function cartLink(phone: string, items: Pick<BazaarItem, 'name' | 'slug' | 'price_cents'>[]): string {
  // The address on its own line, under the name: WhatsApp turns it into a link.
  const blocks = items.map(
    (i) =>
      `• *${i.name}* (${i.price_cents ? money(i.price_cents) : 'preço a combinar'})\n${bazaarItemUrl(i)}`,
  )
  const total = items.reduce((sum, i) => sum + (i.price_cents ?? 0), 0)
  const open = items.some((i) => !i.price_cents)
  const totalLine = total ? `Total: ${money(total)}${open ? ' + itens a combinar' : ''}` : 'Total: a combinar'
  const text = ['Oi! Tenho interesse nestes itens do bazar dos Peludinhos:', ...blocks, totalLine].join(
    '\n\n',
  )
  return `https://wa.me/${phone}?text=${encodeURIComponent(text)}`
}
