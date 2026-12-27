import { beforeEach, expect, test } from 'vite-plus/test'
import type { Animal } from '@/types/models'
import type { AnimalExtras } from './keptAnimals'
import {
  forgetAnimals,
  keepAnimal,
  keepAnimals,
  keepExtras,
  keptAnimal,
  keptAnimals,
  keptExtras,
} from './keptAnimals'

const animal = (slug: string, name = slug) => ({ id: slug, slug, name }) as Animal
const extras: AnimalExtras = { timeline: [], fundraisers: [], spending: null, spendingError: '' }

beforeEach(forgetAnimals)

test('keeps the last list and pages', async () => {
  await keepAnimals(Promise.resolve([animal('a'), animal('b')]))
  await keepExtras('a', Promise.resolve(extras))
  expect(keptAnimals()).toHaveLength(2)
  expect(keptAnimal('b')?.name).toBe('b')
  expect(keptExtras('a')).toEqual(extras)
})

test('a write drops everything, and reads that started before it are not kept', async () => {
  await keepAnimals(Promise.resolve([animal('a')]))
  const reads = [
    keepAnimals(Promise.resolve([animal('a', 'old')])),
    keepAnimal('a', Promise.resolve(animal('a', 'old'))),
    keepExtras('a', Promise.resolve(extras)),
  ]
  forgetAnimals()
  await Promise.all(reads)
  expect(keptAnimals()).toBeNull()
  expect(keptExtras('a')).toBeUndefined()
})

test('the list follows an animal read again, also when it is gone', async () => {
  await keepAnimals(Promise.resolve([animal('a'), animal('b')]))
  await keepExtras('a', Promise.resolve(extras))
  await keepAnimal('b', Promise.resolve(animal('b', 'new')))
  expect(keptAnimals()?.map((a) => a.name)).toEqual(['a', 'new'])
  await keepAnimal('a', Promise.resolve(null))
  expect(keptAnimals()?.map((a) => a.slug)).toEqual(['b'])
  expect(keptExtras('a')).toBeUndefined()
})

test('a failed read keeps what was there', async () => {
  await keepAnimals(Promise.resolve([animal('a')]))
  await expect(keepAnimals(Promise.reject(new Error('offline')))).rejects.toThrow('offline')
  expect(keptAnimals()).toHaveLength(1)
})

test('at most 20 pages; the oldest leave', async () => {
  for (let i = 0; i < 25; i++) await keepExtras(`p${i}`, Promise.resolve(extras))
  expect(keptExtras('p4')).toBeUndefined()
  expect(keptExtras('p5')).toBeDefined()
  expect(keptExtras('p24')).toBeDefined()
})
