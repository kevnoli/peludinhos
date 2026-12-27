import { bySpecies, orderedAnimals, speciesFilter, statusFilter } from '@/lib/animalList'
import type { Animal } from '@/types/models'
import { http } from './http'
import { keepAnimals } from './keptAnimals'

// This module can run before Vue. Only the first homepage mount consumes this
// public request. Later visits, reconnects and admin reads use the normal API.
let initial: Promise<Animal[]> | undefined
if (location.pathname === '/') {
  const query = new URLSearchParams(location.search)
  initial = keepAnimals(false, http<Animal[]>('GET', '/api/animals'))
  void initial
    .then((list) => {
      if (!initial) return // The mounted grid already prioritizes these images.
      const filtered = bySpecies(list, speciesFilter(query.get('species')))
      const ordered = orderedAnimals(filtered, statusFilter(query.get('status')))
      for (const animal of ordered.slice(0, 2)) {
        const photo = animal.cover ?? animal.photos[0]
        if (!photo) continue
        const link = document.createElement('link')
        link.rel = 'preload'
        link.as = 'image'
        link.fetchPriority = 'high'
        link.href = photo.thumb_url
        document.head.append(link)
      }
    })
    .catch(() => {}) // The view handles the original rejection, including offline starts.
}

export function takeInitialAnimals() {
  const request = initial
  initial = undefined
  return request
}
