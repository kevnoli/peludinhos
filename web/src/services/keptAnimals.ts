import type { Animal, AnimalExpenses, Fundraiser, TimelineEntry } from '@/types/models'

/** What an animal's page shows besides the animal. */
export interface AnimalExtras {
  timeline: TimelineEntry[]
  fundraisers: Fundraiser[]
  spending: AnimalExpenses | null
}

/**
 * The last animals list and the last animal pages, so going back or opening an
 * animal shows at once while a new read runs. In this page's memory only: an
 * admin's has private data, so it's never stored anywhere and goes away with
 * the session.
 */
interface Kept {
  admin: boolean
  list: Animal[] | null
  pages: Map<string, { animal: Animal; extras: AnimalExtras }>
}
const empty = (admin: boolean): Kept => ({ admin, list: null, pages: new Map() })
const MAX_PAGES = 20

let kept = empty(false)
/** A read that started before the last `forgetAnimals()` is not kept when it answers. */
let generation = 0
/** Reads can answer out of order: an older one never replaces a newer one. */
let lastRead = 0
let keptRead = 0

/** After any write, and when who is logged in changes. */
export function forgetAnimals() {
  kept = empty(false)
  generation++
}

/** The copy for this role: the other role's is dropped, never shown. */
function mine(admin: boolean): Kept {
  if (kept.admin !== admin) kept = empty(admin)
  return kept
}

export const keptAnimals = (admin: boolean) => mine(admin).list

export function keptAnimal(admin: boolean, slug: string): { animal: Animal; extras?: AnimalExtras } | null {
  const { list, pages } = mine(admin)
  const page = pages.get(slug)
  // The list follows every read of an animal, so its copy is the newest.
  const animal = list ? list.find((a) => a.slug === slug) : page?.animal
  return animal ? { animal, extras: page?.extras } : null
}

/** Unchanged animals stay the same objects, so only the cards that changed render again. */
const reuse = (old: Animal | undefined, next: Animal) =>
  old && JSON.stringify(old) === JSON.stringify(next) ? old : next

export async function keepAnimals(admin: boolean, request: Promise<Animal[]>): Promise<Animal[]> {
  const started = generation
  const read = ++lastRead
  let list = await request
  if (started !== generation || read < keptRead) return list
  keptRead = read
  const before = keptAnimals(admin)
  if (before) {
    const byId = new Map(before.map((a) => [a.id, a]))
    list = list.map((a) => reuse(byId.get(a.id), a))
    if (list.length === before.length && list.every((a, i) => a === before[i])) list = before
  }
  mine(admin).list = list
  return list
}

/** One animal read again: the kept list follows, also when it's gone (null). */
export async function keepAnimal(
  admin: boolean,
  slug: string,
  request: Promise<Animal | null>,
): Promise<Animal | null> {
  const started = generation
  const animal = await request
  if (started !== generation) return animal
  const mineNow = mine(admin)
  if (!animal) mineNow.pages.delete(slug)
  const old = mineNow.list?.find((a) => a.slug === slug)
  if (!old) return animal
  const next = animal && reuse(old, animal)
  if (next !== old) mineNow.list = mineNow.list!.flatMap((a) => (a !== old ? a : (next ?? [])))
  return next
}

/** Call when a page starts to load; the result keeps the page once it's complete. */
export function pageKeeper(admin: boolean) {
  const started = generation
  return (animal: Animal, extras: AnimalExtras) => {
    if (started !== generation) return
    const { pages } = mine(admin)
    pages.delete(animal.slug) // The newest goes last; the oldest leaves.
    pages.set(animal.slug, { animal, extras })
    if (pages.size > MAX_PAGES) pages.delete(pages.keys().next().value!)
  }
}
