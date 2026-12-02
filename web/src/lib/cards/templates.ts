/**
 * Card templates: each one only decides *what* goes on the image (texts, chips,
 * extras, colors). Layouts (layouts.ts) decide *how* it is drawn, so every
 * template works with every layout.
 */
import QRCode from 'qrcode'
import { dateShort, money, percent } from '@/lib/format'
import { fundraiserTypeLabel, sexLabel, sizeLabel, traitLabels } from '@/lib/labels'
import { pixPayload } from '@/lib/pix'
import type { Dog, Fundraiser, Settings, TimelineEntry } from '@/types/models'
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
  progress?: { raised: string; goal: string; pct: number }
  /** Pix QR code image (data URL) + the key printed under it. */
  qr?: { dataUrl: string; caption: string }
  contactLabel: string
  contactValue: string
  theme: CardTheme
}

export interface CardContext {
  dog: Dog
  settings: Settings
  timeline: TimelineEntry[]
  /** Open requests for this dog (help template). */
  requests: Fundraiser[]
  /** Which request the help card is about. */
  requestId?: string
}

export interface CardTemplate {
  id: TemplateId
  label: string
  appliesTo(ctx: Pick<CardContext, 'dog' | 'requests'>): boolean
  build(ctx: CardContext): Promise<CardContent>
}

const article = (dog: Dog) => (dog.sex === 'female' ? 'a' : 'o')

function basicChips(dog: Dog): string[] {
  return [sexLabel[dog.sex], dog.age_estimate, sizeLabel[dog.size]]
}

function traitChips(dog: Dog): string[] {
  return (Object.keys(traitLabels) as (keyof typeof traitLabels)[])
    .filter((k) => dog.traits[k])
    .map((k) => (k === 'neutered' && dog.sex === 'female' ? 'Castrada' : traitLabels[k]))
}

const contact = (s: Settings) => `${s.adoption_contact_name} · ${s.adoption_contact_phone}`

const adopt: CardTemplate = {
  id: 'adopt',
  label: 'Adote',
  appliesTo: ({ dog }) => dog.status === 'available',
  async build({ dog, settings }) {
    return {
      kicker: `Adote ${article(dog)}`,
      name: dog.name,
      photoUrl: dog.photos[0]?.url,
      chips: [...basicChips(dog), ...traitChips(dog)],
      contactLabel: 'Interessados, falar com',
      contactValue: contact(settings),
      theme: {
        accent: C.orange,
        onAccent: C.white,
        band: C.green,
        chipColors: [C.green, C.orange, C.pink, C.brown],
      },
    }
  },
}

const missing: CardTemplate = {
  id: 'missing',
  label: 'Procura-se',
  appliesTo: ({ dog }) => dog.status === 'missing',
  async build({ dog, settings, timeline }) {
    const since = timeline.find((t) => t.type === 'missing')
    const seen = dog.current_location && dog.current_location !== '—' ? dog.current_location : ''
    const info = [
      seen && `Visto por último ${seen}.`,
      since && `Desaparecid${article(dog)} desde ${dateShort(since.date)}.`,
    ]
      .filter(Boolean)
      .join(' ')
    return {
      kicker: 'Procura-se',
      name: dog.name,
      photoUrl: dog.photos[0]?.url,
      chips: [
        ...basicChips(dog),
        ...(dog.traits.docile ? ['Dócil'] : ['Pode estar assustad' + article(dog)]),
      ],
      info: info || undefined,
      contactLabel: 'Viu? Avise',
      contactValue: contact(settings),
      theme: {
        accent: C.yellow,
        onAccent: C.brown,
        band: C.brown,
        chipColors: [C.brown, C.orange, C.green, C.pink],
      },
    }
  },
}

const help: CardTemplate = {
  id: 'help',
  label: 'Ajude',
  appliesTo: ({ requests }) => requests.length > 0,
  async build({ dog, settings, requests, requestId }) {
    const req = requests.find((r) => r.id === requestId) ?? requests[0]
    const isMoney = req.goal_cents > 0 || ['vaquinha', 'medication', 'food'].includes(req.type)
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
      kicker: `Ajude ${article(dog)}`,
      name: dog.name,
      photoUrl: dog.photos[0]?.url,
      chips: [fundraiserTypeLabel[req.type]],
      info: req.description ? `${req.title}: ${req.description}` : req.title,
      progress:
        req.goal_cents > 0
          ? {
              raised: money(req.raised_cents),
              goal: money(req.goal_cents),
              pct: percent(req.raised_cents, req.goal_cents),
            }
          : undefined,
      qr,
      contactLabel: isMoney ? 'Doe via Pix' : 'Pode ajudar? Fale com',
      contactValue: isMoney ? settings.pix_key : contact(settings),
      theme: { accent: C.pink, onAccent: C.white, band: C.pink, chipColors: [C.brown] },
    }
  },
}

export const templates: CardTemplate[] = [adopt, missing, help]
