import { money, todayISO } from '@/lib/format'
import { sexLabel, sizeLabel, speciesFallback } from '@/lib/labels'
import { normalizeWhatsapp, whatsappDisplay } from '@/lib/people'
import type { Animal, AnimalInput, Fundraiser, FundraiserType, Settings } from '@/types/models'

export function emptyAnimalInput(): AnimalInput {
  return {
    name: '',
    species: 'dog',
    sex: 'female',
    age_estimate: '',
    size: null,
    fiv_felv: null,
    traits: [],
    found_location: '',
    current_location: '',
    description: '',
    rescued_at: todayISO(),
    private_notes: '',
  }
}

/** Sex, age and, for dogs only, porte (spec §10). */
export function basicFacts(a: Pick<Animal, 'sex' | 'age_estimate' | 'size' | 'species'>): string[] {
  return [sexLabel[a.sex], a.age_estimate, a.species === 'dog' && a.size ? sizeLabel[a.size] : ''].filter(
    Boolean,
  )
}

/** "dócil, castrada,, medrosa" → ["dócil", "castrada", "medrosa"]. The API tidies the rest. */
export const splitTraits = (text: string) =>
  text
    .split(',')
    .map((t) => t.trim())
    .filter(Boolean)

/** Whether one of the free-text traits says the animal is docile (Dócil, dócil, docil). */
export const isDocile = (a: Pick<Animal, 'traits'>) =>
  a.traits.some((t) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase() === 'docil')

export const article = (a: Pick<Animal, 'sex'>) => (a.sex === 'female' ? 'a' : 'o')

/** Cover photo (or the first one), else the per-species drawing. */
export function coverUrl(a: Pick<Animal, 'cover' | 'photos' | 'species'>, thumb = false): string {
  const p = a.cover ?? a.photos[0]
  if (!p) return speciesFallback[a.species]
  return thumb ? p.thumb_url : p.url
}

export interface Progress {
  /** 0–100, for the bar. */
  pct: number
  /** "Faltam R$ 390 de R$ 600", "Meta atingida!" or "Concluída" (spec §4). */
  label: string
  reached: boolean
}

/** Requests usually for money; transport and foster are usually for a person, car or home. */
export const moneyTypes: FundraiserType[] = ['vaquinha', 'medication', 'food']

/** Money requests get the Pix; the others, someone to talk to. */
export const isMoneyRequest = (f: Pick<Fundraiser, 'goal_cents' | 'type'>) =>
  f.goal_cents !== null || moneyTypes.includes(f.type)

export interface RequestContact {
  name: string
  /** Digits with the country code; empty if there's no number. */
  whatsapp: string
}

/** Who to talk to about a request: its own contact, else the adoption contact. */
export function requestContact(
  f: Pick<Fundraiser, 'contact_name' | 'contact_whatsapp'>,
  s: Settings | null,
): RequestContact {
  if (f.contact_name || f.contact_whatsapp)
    return { name: f.contact_name, whatsapp: f.contact_whatsapp ?? '' }
  return {
    name: s?.adoption_contact_name ?? '',
    whatsapp: normalizeWhatsapp(s?.adoption_contact_phone ?? ''),
  }
}

/** "Ana · (77) 99999-0000", "Ana" or "(77) 99999-0000". */
export const contactLine = (c: RequestContact) =>
  [c.name, c.whatsapp && whatsappDisplay(c.whatsapp)].filter(Boolean).join(' · ')

/** Help-request progress, shown as what's still missing. null = no money goal: no bar. */
export function progress(f: Pick<Fundraiser, 'goal_cents' | 'missing_cents' | 'status'>): Progress | null {
  if (!f.goal_cents) return null
  const missing = f.missing_cents ?? f.goal_cents
  const pct = Math.max(0, Math.min(100, Math.round(((f.goal_cents - missing) / f.goal_cents) * 100)))
  if (f.status === 'closed') return { pct, label: 'Concluída', reached: missing === 0 }
  if (missing === 0) return { pct: 100, label: 'Meta atingida!', reached: true }
  return { pct, label: `Faltam ${money(missing)} de ${money(f.goal_cents)}`, reached: false }
}
