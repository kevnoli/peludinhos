/**
 * In-memory implementation of PeludinhosApi. State lives for the browser
 * session only (reload = fresh seed). Mimics the future API's rules:
 * private fields are stripped unless an admin token is set.
 */
import {
  buildDogs,
  buildFinances,
  buildFosters,
  buildFundraisers,
  buildSettings,
  buildTimeline,
} from '@/mock/fixtures'
import type { Dog, FinanceCategory, EntryKind, MonthlyReport } from '@/types/models'
import { todayISO } from '@/lib/format'
import type { PeludinhosApi } from './api'
import { ApiError } from './errors'

const MOCK_PASSWORD = 'peludinhos'
const LATENCY_MS = 150

const delay = <T>(value: T): Promise<T> =>
  new Promise((r) => setTimeout(() => r(structuredClone(value)), LATENCY_MS))

const uid = (p: string) => `${p}-${Math.random().toString(36).slice(2, 10)}`

export function createMockApi(): PeludinhosApi {
  const db = {
    dogs: buildDogs(),
    timeline: buildTimeline(),
    fundraisers: buildFundraisers(),
    finances: buildFinances(),
    fosters: buildFosters(),
    settings: buildSettings(),
  }
  let token: string | null = null

  const isAdmin = () => token !== null
  const requireAdmin = () => {
    if (!isAdmin()) throw new ApiError('Não autorizado', 401)
  }
  const withSummary = (d: Dog): Dog => {
    const last = db.timeline
      .filter((t) => t.dog_id === d.id)
      .sort((a, b) => b.date.localeCompare(a.date) || b.created_at.localeCompare(a.created_at))[0]
    return {
      ...d,
      last_entry: last ? { date: last.date, type: last.type, text: last.text } : null,
      open_requests: db.fundraisers
        .filter((f) => f.dog_id === d.id && f.status === 'open')
        .map((f) => f.title),
    }
  }
  const publicDog = (d: Dog): Dog => {
    const dog = withSummary(d)
    if (isAdmin()) return dog
    const { foster_id: _private, ...rest } = dog
    return rest
  }
  const pick = (d: Dog) => ({ id: d.id, name: d.name, slug: d.slug })

  return {
    async login(password) {
      if (password !== MOCK_PASSWORD) {
        await delay(null)
        throw new ApiError('Senha incorreta', 401)
      }
      return delay({ token: 'mock-admin-token', name: 'Ana' })
    },
    setToken(t) {
      token = t
    },

    async listDogs(filters = {}) {
      let dogs = db.dogs
      if (filters.status?.length) dogs = dogs.filter((d) => filters.status!.includes(d.status))
      if (filters.q) {
        const q = filters.q.toLowerCase()
        dogs = dogs.filter((d) => d.name.toLowerCase().includes(q))
      }
      return delay(dogs.map(publicDog))
    },

    async getDog(slug) {
      const d = db.dogs.find((x) => x.slug === slug)
      return delay(d ? publicDog(d) : null)
    },

    async listTimeline(dogId) {
      const items = db.timeline
        .filter((t) => t.dog_id === dogId)
        .sort((a, b) => b.date.localeCompare(a.date) || b.created_at.localeCompare(a.created_at))
      return delay(items)
    },

    async listFundraisers(opts = {}) {
      let items = db.fundraisers
      if (opts.dogId) items = items.filter((f) => f.dog_id === opts.dogId)
      if (opts.status) items = items.filter((f) => f.status === opts.status)
      return delay([...items].sort((a, b) => b.created_on.localeCompare(a.created_on)))
    },

    async listFinances(opts = {}) {
      let items = db.finances
      if (opts.month) items = items.filter((e) => e.date.startsWith(opts.month!))
      if (opts.dogId) items = items.filter((e) => e.dog_id === opts.dogId)
      return delay([...items].sort((a, b) => b.date.localeCompare(a.date)))
    },

    async monthlyReport(month) {
      const entries = db.finances
        .filter((e) => e.date.startsWith(month))
        .sort((a, b) => a.date.localeCompare(b.date))
      const totals = new Map<string, { category: FinanceCategory; kind: EntryKind; total_cents: number }>()
      let income = 0
      let expense = 0
      for (const e of entries) {
        if (e.kind === 'income') income += e.amount_cents
        else expense += e.amount_cents
        const key = `${e.kind}:${e.category}`
        const t = totals.get(key) ?? { category: e.category, kind: e.kind, total_cents: 0 }
        t.total_cents += e.amount_cents
        totals.set(key, t)
      }
      const inMonth = (type: 'rescue' | 'adoption') => {
        const ids = new Set(
          db.timeline.filter((t) => t.type === type && t.date.startsWith(month)).map((t) => t.dog_id),
        )
        return db.dogs.filter((d) => ids.has(d.id)).map(pick)
      }
      const report: MonthlyReport = {
        month,
        income_cents: income,
        expense_cents: expense,
        by_category: [...totals.values()].sort((a, b) => b.total_cents - a.total_cents),
        entries,
        rescues: inMonth('rescue'),
        adoptions: inMonth('adoption'),
      }
      return delay(report)
    },

    async availableMonths() {
      const months = new Set([
        ...db.finances.map((e) => e.date.slice(0, 7)),
        ...db.timeline.map((t) => t.date.slice(0, 7)),
      ])
      return delay([...months].sort().reverse())
    },

    async getSettings() {
      return delay(db.settings)
    },

    async addTimelineEntry(entry) {
      requireAdmin()
      const created = { ...entry, id: uid('tl'), created_at: new Date().toISOString() }
      db.timeline.push(created)
      if (entry.new_status) {
        const dog = db.dogs.find((d) => d.id === entry.dog_id)
        if (dog) dog.status = entry.new_status
      }
      if (entry.photo_url) {
        const dog = db.dogs.find((d) => d.id === entry.dog_id)
        dog?.photos.push({ id: uid('ph'), url: entry.photo_url, caption: entry.text })
      }
      return delay(created)
    },

    async addFinanceEntry(entry) {
      requireAdmin()
      const created = { ...entry, id: uid('fe') }
      db.finances.push(created)
      if (entry.fundraiser_id && entry.kind === 'income') {
        const fr = db.fundraisers.find((f) => f.id === entry.fundraiser_id)
        if (fr) fr.raised_cents += entry.amount_cents
      }
      return delay(created)
    },

    async createFundraiser(input) {
      requireAdmin()
      const created = {
        ...input,
        id: uid('fr'),
        raised_cents: 0,
        status: 'open' as const,
        created_on: todayISO(),
      }
      db.fundraisers.push(created)
      return delay(created)
    },

    async updateFundraiser(id, patch) {
      requireAdmin()
      const fr = db.fundraisers.find((f) => f.id === id)
      if (!fr) throw new ApiError('Não encontrado', 404)
      Object.assign(fr, patch, { id })
      return delay(fr)
    },

    async updateSettings(patch) {
      requireAdmin()
      Object.assign(db.settings, patch)
      return delay(db.settings)
    },

    async listFosters() {
      requireAdmin()
      return delay(db.fosters)
    },
  }
}
