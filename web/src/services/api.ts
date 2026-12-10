/** Data/service layer. Views and stores talk to the backend through `api`. */
import type {
  AdminAccount,
  Adoption,
  AuditPage,
  Animal,
  AnimalExpenses,
  AnimalStatus,
  Cents,
  AnimalInput,
  BazaarItem,
  BazaarItemInput,
  BazaarStatus,
  ExpenseAdmin,
  Fundraiser,
  FundraiserStatus,
  ID,
  ISODate,
  MonthlyReport,
  NewAnimal,
  NewExpense,
  NewFundraiser,
  NewInvite,
  PendingInvite,
  RaffleSales,
  NewAdoption,
  NewTimelineEntry,
  Person,
  PersonInput,
  PersonListItem,
  FosterStay,
  PrivateFile,
  PhotoAdmin,
  PhotoOwnerKind,
  Settings,
  TimelineEntry,
  TrashItem,
  User,
} from '@/types/models'
import { ApiError } from './errors'
import { http } from './http'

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
  checkInvite: (token: string) => http<void>('GET', `/api/auth/invites/${enc(token)}`),
  register: (body: { token: string; name: string; email: string; password: string }) =>
    http<User>('POST', '/api/auth/register', body),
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
  /** `ownerId` is the animal (gallery, timeline) or the bazaar item; none for receipts. */
  uploadPhoto(file: Blob, ownerKind: PhotoOwnerKind, ownerId: ID | null, caption = '') {
    const form = new FormData()
    form.append('file', file, file instanceof File ? file.name : 'foto.jpg')
    form.append('owner_kind', ownerKind)
    if (ownerId) form.append(ownerKind === 'bazaar' ? 'bazaar_item_id' : 'animal_id', ownerId)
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
  /** `raised_cents` also stamps "atualizado em": send it only when it changed. */
  updateFundraiser: (id: ID, body: NewFundraiser & { raised_cents?: Cents }) =>
    http<Fundraiser>('PATCH', `/api/admin/fundraisers/${id}`, body),
  closeFundraiser: (id: ID) => http<Fundraiser>('POST', `/api/admin/fundraisers/${id}/close`),
  reopenFundraiser: (id: ID) => http<Fundraiser>('POST', `/api/admin/fundraisers/${id}/reopen`),
  deleteFundraiser: (id: ID) => http<void>('DELETE', `/api/admin/fundraisers/${id}`),
  /** Replaces the raffle's buyers and sold numbers. */
  setRaffleSales: (id: ID, sales: RaffleSales) =>
    http<Fundraiser>('PUT', `/api/admin/fundraisers/${id}/raffle/sales`, sales),
  closeRaffleSales: (id: ID) => http<Fundraiser>('POST', `/api/admin/fundraisers/${id}/raffle/close`),
  reopenRaffleSales: (id: ID) => http<Fundraiser>('POST', `/api/admin/fundraisers/${id}/raffle/reopen`),
  /** One prize of the draw; null undoes it. */
  setRaffleWinner: (id: ID, prize: number, number: number | null) =>
    http<Fundraiser>('PUT', `/api/admin/fundraisers/${id}/raffle/prizes/${prize}/winner`, { number }),

  // --- bazar (spec §6) ---
  /** The public showcase: sold items left out. */
  listBazaar: () => http<BazaarItem[]>('GET', '/api/bazaar'),
  /** Admin: every item, sold ones included. */
  adminListBazaar: () => http<BazaarItem[]>('GET', '/api/admin/bazaar'),
  /** Sold ones too: a shared link keeps working. */
  getBazaarItem: (slug: string) => orNull(http<BazaarItem>('GET', `/api/bazaar/${enc(slug)}`)),
  getBazaarItemById: (id: ID) => http<BazaarItem>('GET', `/api/admin/bazaar/${id}`),
  createBazaarItem: (body: BazaarItemInput & { status?: BazaarStatus }) =>
    http<BazaarItem>('POST', '/api/admin/bazaar', body),
  updateBazaarItem: (id: ID, patch: Partial<BazaarItemInput> & { status?: BazaarStatus }) =>
    http<BazaarItem>('PATCH', `/api/admin/bazaar/${id}`, patch),
  deleteBazaarItem: (id: ID) => http<void>('DELETE', `/api/admin/bazaar/${id}`),

  // --- settings ---
  getSettings: () => http<Settings>('GET', '/api/settings/public'),
  updateSettings: (body: Settings) => http<Settings>('PUT', '/api/admin/settings', body),

  // --- people (spec §5) ---
  listPeople: () => http<PersonListItem[]>('GET', '/api/admin/people'),
  getPerson: (id: ID) => http<Person>('GET', `/api/admin/people/${id}`),
  createPerson: (body: PersonInput & { full_name: string }) =>
    http<Person>('POST', '/api/admin/people', body),
  updatePerson: (id: ID, patch: PersonInput) => http<Person>('PATCH', `/api/admin/people/${id}`, patch),
  /** CPF in the body, never in a URL (spec §5). */
  findPersonByCpf: (cpf: string) =>
    orNull(http<PersonListItem>('POST', '/api/admin/people/find-by-cpf', { cpf })),
  /** The full CPF; each reveal is logged. */
  revealCpf: async (id: ID) => (await http<{ cpf: string }>('GET', `/api/admin/people/${id}/cpf`)).cpf,
  deletePerson: (id: ID) => http<void>('DELETE', `/api/admin/people/${id}`),
  anonymizePerson: (id: ID) => http<Person>('POST', `/api/admin/people/${id}/anonymize`),

  // --- adoptions and foster stays ---
  registerAdoption: (animalId: ID, body: NewAdoption) =>
    http<Adoption>('POST', `/api/admin/animals/${animalId}/adoptions`, body),
  returnAdoption: (id: ID, body: { returned_at: string; return_reason: string; foster_person_id: ID }) =>
    http<Adoption>('POST', `/api/admin/adoptions/${id}/return`, body),
  /** `status` only when the API asks for it (409 ending in "Informe o novo status."). */
  deleteAdoption: (id: ID, status?: AnimalStatus) =>
    http<void>('DELETE', `/api/admin/adoptions/${id}`, status ? { status } : undefined),
  openFosterStay: (animalId: ID, body: { person_id: ID; started_at: string }) =>
    http<FosterStay>('POST', `/api/admin/animals/${animalId}/foster`, body),
  endFosterStay: (id: ID, body: { ended_at: string; next_status: AnimalStatus }) =>
    http<FosterStay>('POST', `/api/admin/foster-stays/${id}/end`, body),
  deleteFosterStay: (id: ID, status?: AnimalStatus) =>
    http<void>('DELETE', `/api/admin/foster-stays/${id}`, status ? { status } : undefined),
  uploadTerm(file: File) {
    const form = new FormData()
    form.append('file', file, file.name)
    form.append('kind', 'adoption_term')
    return http<PrivateFile>('POST', '/api/admin/files', form)
  },
  termUrl: (fileId: ID) => `/api/admin/files/${fileId}`,

  // --- Lixeira ---
  // --- admins and activity ---
  listAdmins: () => http<AdminAccount[]>('GET', '/api/admin/users'),
  listInvites: () => http<PendingInvite[]>('GET', '/api/admin/users/invites'),
  createInvite: (current_password: string) =>
    http<NewInvite>('POST', '/api/admin/users/invites', { current_password }),
  cancelInvite: (id: ID) => http<void>('DELETE', `/api/admin/users/invites/${id}`),
  setAdminActive: (id: ID, active: boolean, current_password: string) =>
    http<AdminAccount>('POST', `/api/admin/users/${id}/${active ? 'reactivate' : 'deactivate'}`, {
      current_password,
    }),
  /** `since`/`until`: `YYYY-MM-DD` in America/Bahia, both included. */
  listActivity(
    opts: { before?: string | null; userId?: ID | null; since?: ISODate | null; until?: ISODate | null } = {},
  ) {
    const q = new URLSearchParams()
    if (opts.before) q.set('before', opts.before)
    if (opts.userId) q.set('user_id', opts.userId)
    if (opts.since) q.set('since', opts.since)
    if (opts.until) q.set('until', opts.until)
    const qs = q.toString()
    return http<AuditPage>('GET', `/api/admin/audit${qs ? `?${qs}` : ''}`)
  },

  listTrash: () => http<TrashItem[]>('GET', '/api/admin/trash'),
  restore(item: Pick<TrashItem, 'entity' | 'id'>) {
    const base = {
      animal: 'animals',
      bazaar: 'bazaar',
      fundraiser: 'fundraisers',
      photo: 'photos',
      timeline: 'timeline',
      expense: 'expenses',
    }[item.entity]
    return http<unknown>('POST', `/api/admin/${base}/${item.id}/restore`)
  },

  // --- spending ---
  monthlyReport: (month: string) => http<MonthlyReport>('GET', `/api/reports/${enc(month)}`),
  reportMonths: () => http<string[]>('GET', '/api/reports'),
  animalExpenses: (slug: string) => http<AnimalExpenses>('GET', `/api/animals/${enc(slug)}/expenses`),
  getExpense: (id: ID) => http<ExpenseAdmin>('GET', `/api/admin/expenses/${id}`),
  createExpense: (body: NewExpense) => http<ExpenseAdmin>('POST', '/api/admin/expenses', body),
  updateExpense: (id: ID, patch: Partial<NewExpense>) =>
    http<ExpenseAdmin>('PATCH', `/api/admin/expenses/${id}`, patch),
  deleteExpense: (id: ID) => http<void>('DELETE', `/api/admin/expenses/${id}`),
}

export type PeludinhosApi = typeof api
