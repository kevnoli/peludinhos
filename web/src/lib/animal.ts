import { money, todayISO } from '@/lib/format'
import { sexLabel, sizeLabel, speciesFallback, traitLabels } from '@/lib/labels'
import type { Animal, AnimalInput, Fundraiser } from '@/types/models'

export function emptyAnimalInput(): AnimalInput {
  return {
    name: '',
    species: 'dog',
    sex: 'female',
    age_estimate: '',
    size: null,
    fiv_felv: null,
    traits: { docile: false, neutered: false, dewormed: false, deparasitized: false },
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

/** Only the traits the animal has, feminine for a female (Castrada, Vermifugada). */
export function traitList(a: Pick<Animal, 'traits' | 'sex'>): string[] {
  return (Object.keys(traitLabels) as (keyof typeof traitLabels)[])
    .filter((k) => a.traits[k])
    .map((k) => (a.sex === 'female' && k !== 'docile' ? traitLabels[k].replace(/o$/, 'a') : traitLabels[k]))
}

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

/** Help-request progress, shown as what's still missing. null = no money goal: no bar. */
export function progress(f: Pick<Fundraiser, 'goal_cents' | 'missing_cents' | 'status'>): Progress | null {
  if (!f.goal_cents) return null
  const missing = f.missing_cents ?? f.goal_cents
  const pct = Math.max(0, Math.min(100, Math.round(((f.goal_cents - missing) / f.goal_cents) * 100)))
  if (f.status === 'closed') return { pct, label: 'Concluída', reached: missing === 0 }
  if (missing === 0) return { pct: 100, label: 'Meta atingida!', reached: true }
  return { pct, label: `Faltam ${money(missing)} de ${money(f.goal_cents)}`, reached: false }
}
