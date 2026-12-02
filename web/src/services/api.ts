/**
 * Data/service layer. Views and stores only talk to `api`, never to the
 * fixtures, so swapping the mock for real HTTP calls means writing an
 * `httpApi` that implements `PeludinhosApi` and changing the export below.
 */
import type {
  Dog,
  DogStatus,
  FinanceEntry,
  Foster,
  Fundraiser,
  ID,
  MonthlyReport,
  NewFinanceEntry,
  NewFundraiser,
  NewTimelineEntry,
  Settings,
  TimelineEntry,
} from '@/types/models'
import { createMockApi } from './mockApi'

export interface DogFilters {
  status?: DogStatus[]
  q?: string
}

export interface PeludinhosApi {
  // auth (admin only)
  login(password: string): Promise<{ token: string; name: string }>
  setToken(token: string | null): void

  // public reads
  listDogs(filters?: DogFilters): Promise<Dog[]>
  getDog(slug: string): Promise<Dog | null>
  listTimeline(dogId: ID): Promise<TimelineEntry[]>
  listFundraisers(opts?: { dogId?: ID; status?: Fundraiser['status'] }): Promise<Fundraiser[]>
  listFinances(opts?: { month?: string; dogId?: ID }): Promise<FinanceEntry[]>
  monthlyReport(month: string): Promise<MonthlyReport>
  availableMonths(): Promise<string[]>
  getSettings(): Promise<Settings>

  // admin writes / private reads
  addTimelineEntry(entry: NewTimelineEntry): Promise<TimelineEntry>
  addFinanceEntry(entry: NewFinanceEntry): Promise<FinanceEntry>
  createFundraiser(input: NewFundraiser): Promise<Fundraiser>
  updateFundraiser(id: ID, patch: Partial<Fundraiser>): Promise<Fundraiser>
  updateSettings(patch: Partial<Settings>): Promise<Settings>
  listFosters(): Promise<Foster[]>
}

export { ApiError } from './errors'

export const api: PeludinhosApi = createMockApi()
