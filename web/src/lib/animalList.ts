import type { Animal, AnimalStatus, Species } from '@/types/models'

export const statusOrder: AnimalStatus[] = [
  'available',
  'missing',
  'in_treatment',
  'in_foster',
  'rescued',
  'adopted',
  'deceased',
]

export type Filter = AnimalStatus | 'all' | 'help'
export const needsHelp = (a: Animal) => a.open_requests.length > 0

export function statusFilter(value: unknown): Filter {
  return value === 'help' ? 'help' : (statusOrder.find((status) => status === value) ?? 'all')
}

export function speciesFilter(value: unknown): Species | null {
  return value === 'dog' || value === 'cat' ? value : null
}

export function hasBothSpecies(list: Animal[]) {
  return list.some((a) => a.species !== list[0].species)
}

export function bySpecies(list: Animal[], species: Species | null) {
  return species && hasBothSpecies(list) ? list.filter((a) => a.species === species) : list
}

export function byStatus(list: Animal[], status: Filter) {
  if (status === 'help') return list.filter(needsHelp)
  return status === 'all' ? list : list.filter((a) => a.status === status)
}

export function orderedAnimals(list: Animal[], status: Filter) {
  return [...byStatus(list, status)].sort((a, b) => rank(a) - rank(b) || lastUpdate(b) - lastUpdate(a))
}

// Default order: needs help → up for adoption → the other statuses (statusOrder);
// within a group, most recently updated first.
function rank(a: Animal): number {
  return needsHelp(a) ? -1 : statusOrder.indexOf(a.status)
}
function lastUpdate(a: Animal): number {
  return Date.parse(a.last_entry?.occurred_at ?? a.rescued_at)
}
