import type { Animal, AnimalExpenses, Fundraiser, TimelineEntry } from '@/types/models'

/**
 * The last animals list and animal pages, so going back or opening an animal
 * shows at once while a new read runs. In this page's memory only, and only
 * what the public endpoints answered: never an admin's private data.
 */
export interface AnimalExtras {
  timeline: TimelineEntry[]
  fundraisers: Fundraiser[]
  spending: AnimalExpenses | null
  spendingError: string
}
const MAX_PAGES = 20

let list: Animal[] | null = null
const pages = new Map<string, AnimalExtras>()
/** A read that started before the last `forgetAnimals()` is not kept when it answers. */
let generation = 0

/** After any write: the old state must not show again. */
export function forgetAnimals() {
  list = null
  pages.clear()
  generation++
}

export const keptAnimals = () => list
export const keptAnimal = (slug: string) => list?.find((a) => a.slug === slug) ?? null
export const keptExtras = (slug: string) => pages.get(slug)

export async function keepAnimals(request: Promise<Animal[]>): Promise<Animal[]> {
  const started = generation
  const answer = await request
  if (started === generation) list = answer
  return answer
}

/** One animal read again: the kept list follows, also when it's gone (null). */
export async function keepAnimal(slug: string, request: Promise<Animal | null>): Promise<Animal | null> {
  const started = generation
  const animal = await request
  if (started === generation) {
    if (!animal) pages.delete(slug)
    list = list?.flatMap((a) => (a.slug === slug ? (animal ?? []) : a)) ?? null
  }
  return animal
}

export async function keepExtras(slug: string, request: Promise<AnimalExtras>): Promise<AnimalExtras> {
  const started = generation
  const extras = await request
  if (started === generation) {
    pages.delete(slug) // The newest goes last; the oldest leaves.
    pages.set(slug, extras)
    if (pages.size > MAX_PAGES) pages.delete(pages.keys().next().value!)
  }
  return extras
}
