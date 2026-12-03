/**
 * Data/service layer. Views and stores only talk to `api`. Everything phase 1
 * covers goes to the real API over HTTP; spending (Contas) still reads the
 * mock until phase 3.
 */
import type {
  Animal,
  AnimalInput,
  Expense,
  Fundraiser,
  FundraiserStatus,
  ID,
  MonthlyReport,
  NewAnimal,
  NewFundraiser,
  NewTimelineEntry,
  PhotoAdmin,
  PhotoOwnerKind,
  Settings,
  TimelineEntry,
  TrashItem,
  User,
} from '@/types/models'
import { ApiError } from './errors'
import { http } from './http'
import { mockSpending } from './mockSpending'

export { ApiError } from './errors'

/** Set by the auth store: admins read the admin endpoints (private fields and entries). */
let admin = false

const enc = encodeURIComponent

async function orNull<T>(p: Promise<T>): Promise<T | null> {
  try {
    return await p
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return null
    throw e
  }
}

export const api = {
  setAdmin(value: boolean) {
    admin = value
  },

  // --- auth ---
  async me(): Promise<User | null> {
    try {
      return await http<User>('GET', '/api/auth/me')
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return null
      throw e
    }
  },
  login: (email: string, password: string) => http<User>('POST', '/api/auth/login', { email, password }),
  logout: () => http<void>('POST', '/api/auth/logout'),
  changePassword: (current_password: string, new_password: string) =>
    http<void>('POST', '/api/auth/password', { current_password, new_password }),

  // --- animals ---
  listAnimals: () => http<Animal[]>('GET', admin ? '/api/admin/animals' : '/api/animals'),
  async getAnimal(slug: string): Promise<Animal | null> {
    const a = await orNull(http<Animal>('GET', `/api/animals/${enc(slug)}`))
    if (!a || !admin) return a
    return http<Animal>('GET', `/api/admin/animals/${a.id}`)
  },
  getAnimalById: (id: ID) => http<Animal>('GET', `/api/admin/animals/${id}`),
  createAnimal: (body: NewAnimal) => http<Animal>('POST', '/api/admin/animals', body),
  updateAnimal: (id: ID, patch: Partial<AnimalInput>) =>
    http<Animal>('PATCH', `/api/admin/animals/${id}`, patch),
  deleteAnimal: (id: ID) => http<void>('DELETE', `/api/admin/animals/${id}`),

  // --- timeline ---
  listTimeline: (animal: Pick<Animal, 'id' | 'slug'>) =>
    http<TimelineEntry[]>(
      'GET',
      admin ? `/api/admin/animals/${animal.id}/timeline` : `/api/animals/${enc(animal.slug)}/timeline`,
    ),
  addTimelineEntry: (entry: NewTimelineEntry) => http<TimelineEntry>('POST', '/api/admin/timeline', entry),
  updateTimelineEntry: (id: ID, patch: Partial<Pick<TimelineEntry, 'is_public' | 'text'>>) =>
    http<TimelineEntry>('PATCH', `/api/admin/timeline/${id}`, patch),
  deleteTimelineEntry: (id: ID) => http<void>('DELETE', `/api/admin/timeline/${id}`),

  // --- photos ---
  listAnimalPhotos: (animalId: ID) => http<PhotoAdmin[]>('GET', `/api/admin/animals/${animalId}/photos`),
  uploadPhoto(file: Blob, ownerKind: PhotoOwnerKind, animalId: ID | null, caption = '') {
    const form = new FormData()
    form.append('file', file, file instanceof File ? file.name : 'foto.jpg')
    form.append('owner_kind', ownerKind)
    if (animalId) form.append('animal_id', animalId)
    if (caption) form.append('caption', caption)
    return http<PhotoAdmin>('POST', '/api/admin/photos', form)
  },
  updatePhoto: (id: ID, patch: { caption?: string; is_cover?: boolean; position?: number }) =>
    http<PhotoAdmin>('PATCH', `/api/admin/photos/${id}`, patch),
  deletePhoto: (id: ID) => http<void>('DELETE', `/api/admin/photos/${id}`),

  // --- help requests ---
  async listFundraisers(opts: { animalSlug?: string; status?: FundraiserStatus } = {}) {
    if (admin) {
      const q = opts.status ? `?status=${opts.status}` : ''
      const all = await http<Fundraiser[]>('GET', `/api/admin/fundraisers${q}`)
      return opts.animalSlug ? all.filter((f) => f.animal?.slug === opts.animalSlug) : all
    }
    const q = new URLSearchParams()
    if (opts.status) q.set('status', opts.status)
    if (opts.animalSlug) q.set('animal', opts.animalSlug)
    const qs = q.toString()
    return http<Fundraiser[]>('GET', `/api/fundraisers${qs ? `?${qs}` : ''}`)
  },
  createFundraiser: (body: NewFundraiser) => http<Fundraiser>('POST', '/api/admin/fundraisers', body),
  closeFundraiser: (id: ID) => http<Fundraiser>('POST', `/api/admin/fundraisers/${id}/close`),
  reopenFundraiser: (id: ID) => http<Fundraiser>('POST', `/api/admin/fundraisers/${id}/reopen`),

  // --- settings ---
  getSettings: () => http<Settings>('GET', '/api/settings/public'),
  updateSettings: (body: Settings) => http<Settings>('PUT', '/api/admin/settings', body),

  // --- Lixeira ---
  listTrash: () => http<TrashItem[]>('GET', '/api/admin/trash'),
  restore(item: Pick<TrashItem, 'entity' | 'id'>) {
    const base = { animal: 'animals', photo: 'photos', timeline: 'timeline' }[item.entity]
    return http<unknown>('POST', `/api/admin/${base}/${item.id}/restore`)
  },

  // --- spending (phase 3: mock until then) ---
  monthlyReport: (month: string): Promise<MonthlyReport> => mockSpending.monthlyReport(month),
  expenseMonths: (): Promise<string[]> => mockSpending.months(),
  /** Phase 3 (`GET /api/animals/{slug}/expenses`); nothing to show until then. */
  listAnimalExpenses: async (_slug: string): Promise<Expense[]> => [],
}

export type PeludinhosApi = typeof api
