/**
 * Card templates: each one only decides *what* goes on the image (texts, chips,
 * extras, colors). Layouts (layouts.ts) decide *how* it is drawn, so every
 * template works with every layout.
 */
import QRCode from 'qrcode'
import {
  article,
  basicFacts,
  contactLine,
  coverUrl,
  isDocile,
  isMoneyRequest,
  progress,
  requestContact,
} from '@/lib/animal'
import { dateShort } from '@/lib/format'
import { fundraiserTypeLabel } from '@/lib/labels'
import { whatsappDisplay } from '@/lib/people'
import { pixPayload } from '@/lib/pix'
import type { Animal, Fundraiser, Settings, TimelineEntry } from '@/types/models'
import { C, type PhotoCrop } from './draw'

export type TemplateId = 'adopt' | 'missing' | 'help'

export interface CardTheme {
  /** Main accent: name color on light layouts, kicker pill on photo layouts. */
  accent: string
  /** Text color on top of `accent`. */
  onAccent: string
  /** Footer band color (poster layout). */
  band: string
  chipColors: string[]
}

export interface CardContent {
  kicker: string
  name: string
  photoUrl?: string
  photoCrop?: PhotoCrop
  /** Every photo, the chosen one first (collage layout). */
  photoUrls?: string[]
  chips: string[]
  /** Short paragraph (last seen, request details…). */
  info?: string
  /** Bazar: the price ("R$ 25,00", "A combinar"), drawn as a tag by the poster and photo layouts. */
  price?: string
  /** "Faltam R$ X de R$ Y", "Meta atingida!" or "Concluída" (spec §4). */
  progress?: { label: string; pct: number }
  /** Pix QR code image (data URL) + the key printed under it. */
  qr?: { dataUrl: string; caption: string }
  contactLabel: string
  contactValue: string
  /** Collage layout: a short line under the name and the big word under it ("Adoção"). */
  headline: { lead: string; word: string }
  /** Collage layout: the one thing to call or copy (phone, Pix key), in a pill. */
  callout: string
  theme: CardTheme
}

export interface CardContext {
  animal: Animal
  settings: Settings
  timeline: TimelineEntry[]
  /** Public requests for this animal (help template). */
  requests: Fundraiser[]
  /** Which request the help card is about. */
  requestId?: string
}

/** What a template needs (`Ctx`) and checks (`Check`, a subset that's cheap to have on a list page). */
export interface CardTemplate<
  Id extends string = TemplateId,
  Ctx = CardContext,
  Check = Pick<CardContext, 'animal' | 'requests'>,
> {
  id: Id
  label: string
  appliesTo(ctx: Check): boolean
  build(ctx: Ctx): Promise<CardContent>
}

/** Name and phone; whichever is filled in (both can be empty before settings are done). */
const contact = (s: Settings) =>
  [s.adoption_contact_name, s.adoption_contact_phone].filter(Boolean).join(' · ')

const adopt: CardTemplate = {
  id: 'adopt',
  label: 'Adote',
  appliesTo: ({ animal }) => animal.status === 'available',
  async build({ animal, settings }) {
    return {
      kicker: `Adote ${article(animal)}`,
      name: animal.name,
      photoUrl: coverUrl(animal),
      // The first few traits only: a long list would push the photo off the card.
      chips: [...basicFacts(animal), ...animal.traits.slice(0, 4)],
      contactLabel: contact(settings) ? 'Interessados, falar com' : '',
      contactValue: contact(settings),
      headline: { lead: 'Disponível para', word: 'Adoção' },
      callout: settings.adoption_contact_phone || contact(settings),
      theme: {
        accent: C.orange,
        onAccent: C.white,
        band: C.green,
        chipColors: [C.green, C.orange, C.coral, C.brown],
      },
    }
  },
}

const missing: CardTemplate = {
  id: 'missing',
  label: 'Procura-se',
  appliesTo: ({ animal }) => animal.status === 'missing',
  async build({ animal, settings, timeline }) {
    const since = timeline.find((t) => t.type === 'missing')
    const seen = animal.current_location && animal.current_location !== '—' ? animal.current_location : ''
    const info = [
      seen && `Vist${article(animal)} por último: ${seen}.`,
      since && `Desaparecid${article(animal)} desde ${dateShort(since.occurred_at)}.`,
    ]
      .filter(Boolean)
      .join(' ')
    return {
      kicker: 'Procura-se',
      name: animal.name,
      photoUrl: coverUrl(animal),
      chips: [
        ...basicFacts(animal),
        ...(isDocile(animal) ? ['Dócil'] : ['Pode estar assustad' + article(animal)]),
      ],
      info: info || undefined,
      contactLabel: contact(settings) ? 'Viu? Avise' : '',
      contactValue: contact(settings),
      headline: {
        lead: since ? `Desde ${dateShort(since.occurred_at)}` : `Desaparecid${article(animal)}`,
        word: 'Procura-se',
      },
      callout: settings.adoption_contact_phone || contact(settings),
      theme: {
        accent: C.yellow,
        onAccent: C.brown,
        band: C.brown,
        chipColors: [C.brown, C.orange, C.green, C.coral],
      },
    }
  },
}

const help: CardTemplate = {
  id: 'help',
  label: 'Ajude',
  appliesTo: ({ requests }) => requests.length > 0,
  async build({ animal, settings, requests, requestId }) {
    const req = requests.find((r) => r.id === requestId) ?? requests[0]
    const closed = req.status === 'closed'
    const isMoney = isMoneyRequest(req)
    const who = requestContact(req, settings)
    const helper = contactLine(who)
    const status = progress(req)
    const qr =
      !closed && isMoney
        ? {
            dataUrl: await QRCode.toDataURL(
              pixPayload({
                key: settings.pix_key,
                name: settings.pix_holder,
                city: settings.pix_city,
                description: `Peludinhos - Ajuda para ${animal.name}`,
              }),
              { errorCorrectionLevel: 'M', margin: 1, width: 360, color: { dark: C.brown, light: C.white } },
            ),
            caption: 'Pix',
          }
        : undefined
    return {
      kicker: closed ? 'Pedido de ajuda' : `Ajude ${article(animal)}`,
      name: animal.name,
      photoUrl: coverUrl(animal),
      chips:
        closed && !status ? [fundraiserTypeLabel[req.type], 'Concluída'] : [fundraiserTypeLabel[req.type]],
      info: req.description ? `${req.title}: ${req.description}` : req.title,
      progress: status ?? undefined,
      qr,
      contactLabel: closed ? '' : isMoney ? 'Doe via Pix' : helper ? 'Pode ajudar? Fale com' : '',
      contactValue: closed ? 'Agradecemos a ajuda!' : isMoney ? settings.pix_key : helper,
      headline: { lead: req.title, word: closed ? 'Concluída' : 'Ajude' },
      callout: closed
        ? ''
        : isMoney
          ? `Pix: ${settings.pix_key}`
          : (who.whatsapp && whatsappDisplay(who.whatsapp)) || helper,
      theme: { accent: C.coral, onAccent: C.white, band: C.coral, chipColors: [C.brown] },
    }
  },
}

export const templates: CardTemplate[] = [adopt, missing, help]
