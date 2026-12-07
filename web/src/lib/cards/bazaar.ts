/** Bazar card template (spec §6): an item, its price and the WhatsApp to call. */
import { itemWhatsapp, priceLabel } from '@/lib/bazaar'
import { whatsappDisplay } from '@/lib/people'
import type { BazaarItem, Settings } from '@/types/models'
import { C } from './draw'
import type { CardTemplate } from './templates'

export type BazaarTemplateId = 'bazaar'

export interface BazaarCardContext {
  item: BazaarItem
  settings: Settings
}

/** Longest bit of "details" that still reads as a chip; longer text goes in the paragraph. */
const CHIP_MAX = 28

/** "Tamanho M, seminovo" → ["Tamanho M", "Seminovo"]; null when it doesn't split into short bits. */
function detailChips(details: string): string[] | null {
  const parts = details
    .split(/[\n,;·•|]+/)
    .map((p) => p.trim())
    .filter(Boolean)
  if (!parts.length || parts.length > 4 || parts.some((p) => p.length > CHIP_MAX)) return null
  return parts.map((p) => p[0].toLocaleUpperCase('pt-BR') + p.slice(1))
}

const item: CardTemplate<BazaarTemplateId, BazaarCardContext, Pick<BazaarCardContext, 'item'>> = {
  id: 'bazaar',
  label: 'Bazar',
  // Reserved and sold items aren't for sale: nothing to post.
  appliesTo: ({ item }) => item.status === 'available',
  async build({ item, settings }) {
    const price = item.price_cents ? priceLabel(item) : 'A combinar'
    const chips = detailChips(item.details)
    const phone = itemWhatsapp(settings, item)
    const contact = phone ? whatsappDisplay(phone) : ''
    return {
      kicker: 'Bazar solidário',
      name: item.name,
      photoUrl: item.cover?.url ?? item.photos[0]?.url,
      chips: chips ?? [],
      info: (chips ? '' : item.details.replace(/\s+/g, ' ').trim()) || item.description || undefined,
      price,
      contactLabel: contact ? 'Interessados, chamar no WhatsApp' : '',
      contactValue: contact,
      headline: item.price_cents
        ? { lead: 'Bazar solidário', word: price }
        : { lead: 'Preço a combinar', word: 'Bazar' },
      callout: contact,
      theme: {
        accent: C.green,
        onAccent: C.white,
        band: C.brown,
        chipColors: [C.green, C.orange, C.coral, C.brown],
      },
    }
  },
}

export const bazaarTemplates = [item]
