/**
 * Card templates: each one only decides *what* goes on the image (texts, chips,
 * extras, colors). Layouts (layouts.ts) decide *how* it is drawn, so every
 * template works with every layout.
 */
import QRCode from 'qrcode'
import { article, basicFacts, coverUrl, progress, traitList } from '@/lib/animal'
import { dateShort } from '@/lib/format'
import { fundraiserTypeLabel } from '@/lib/labels'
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
  chips: string[]
  /** Short paragraph (last seen, request details…). */
  info?: string
  /** "Faltam R$ X de R$ Y" or "Meta atingida!" (spec §4); the amount raised is never shown. */
  progress?: { label: string; pct: number }
  /** Pix QR code image (data URL) + the key printed under it. */
  qr?: { dataUrl: string; caption: string }
  contactLabel: string
  contactValue: string
  theme: CardTheme
}

export interface CardContext {
  animal: Animal
  settings: Settings
  timeline: TimelineEntry[]
  /** Open requests for this animal (help template). */
  requests: Fundraiser[]
  /** Which request the help card is about. */
  requestId?: string
}

export interface CardTemplate {
  id: TemplateId
  label: string
  appliesTo(ctx: Pick<CardContext, 'animal' | 'requests'>): boolean
  build(ctx: CardContext): Promise<CardContent>
}

const contact = (s: Settings) => `${s.adoption_contact_name} · ${s.adoption_contact_phone}`

const adopt: CardTemplate = {
  id: 'adopt',
  label: 'Adote',
  appliesTo: ({ animal }) => animal.status === 'available',
  async build({ animal, settings }) {
    return {
      kicker: `Adote ${article(animal)}`,
      name: animal.name,
      photoUrl: coverUrl(animal),
      chips: [...basicFacts(animal), ...traitList(animal)],
      contactLabel: 'Interessados, falar com',
      contactValue: contact(settings),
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
      seen && `Visto por último ${seen}.`,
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
        ...(animal.traits.docile ? ['Dócil'] : ['Pode estar assustad' + article(animal)]),
      ],
      info: info || undefined,
      contactLabel: 'Viu? Avise',
      contactValue: contact(settings),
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
    const isMoney = req.goal_cents !== null || ['vaquinha', 'medication', 'food'].includes(req.type)
    const qr = isMoney
      ? {
          dataUrl: await QRCode.toDataURL(
            pixPayload({ key: settings.pix_key, name: settings.pix_holder, city: settings.pix_city }),
            { errorCorrectionLevel: 'M', margin: 1, width: 360, color: { dark: C.brown, light: C.white } },
          ),
          caption: 'Pix',
        }
      : undefined
    return {
      kicker: `Ajude ${article(animal)}`,
      name: animal.name,
      photoUrl: coverUrl(animal),
      chips: [fundraiserTypeLabel[req.type]],
      info: req.description ? `${req.title}: ${req.description}` : req.title,
      progress: progress(req) ?? undefined,
      qr,
      contactLabel: isMoney ? 'Doe via Pix' : 'Pode ajudar? Fale com',
      contactValue: isMoney ? settings.pix_key : contact(settings),
      theme: { accent: C.coral, onAccent: C.white, band: C.coral, chipColors: [C.brown] },
    }
  },
}

export const templates: CardTemplate[] = [adopt, missing, help]
