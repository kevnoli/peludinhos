/**
 * Domain models, shaped like the future FastAPI/SQLModel JSON responses
 * (snake_case fields, ISO dates, money as integer centavos).
 */

export type ID = string
/** ISO date, `YYYY-MM-DD`. */
export type ISODate = string
/** Money in integer centavos (R$ 12,50 → 1250). */
export type Cents = number

export type DogStatus =
  | 'rescued'
  | 'in_treatment'
  | 'in_foster'
  | 'available'
  /** Lost / ran away; `current_location` holds where it was last seen. */
  | 'missing'
  | 'adopted'
  | 'deceased'

export type Sex = 'male' | 'female'
export type DogSize = 'small' | 'medium' | 'large'

export interface DogTraits {
  docile: boolean
  neutered: boolean
  dewormed: boolean
  deparasitized: boolean
}

export interface Photo {
  id: ID
  url: string
  caption?: string
}

export interface Dog {
  id: ID
  slug: string
  name: string
  sex: Sex
  /** Free text, e.g. "2-3 anos", "6 meses". */
  age_estimate: string
  size: DogSize
  traits: DogTraits
  found_at: string
  rescued_on: ISODate
  status: DogStatus
  /** Public, coarse location (e.g. "Lar temporário – Centro"). */
  current_location: string
  description: string
  photos: Photo[]
  /** Private: only returned to admins. */
  foster_id?: ID | null
  /** Read-only summary computed by the API: latest timeline entry ("o que está fazendo"). */
  last_entry?: Pick<TimelineEntry, 'date' | 'type' | 'text'> | null
  /** Read-only summary computed by the API: titles of open help requests for this dog. */
  open_requests?: string[]
}

export type TimelineEventType =
  | 'rescue'
  | 'vet'
  | 'medication'
  | 'foster_change'
  | 'adoption'
  | 'update'
  | 'missing'
  | 'found'
  | 'death'

export interface TimelineEntry {
  id: ID
  dog_id: ID
  date: ISODate
  type: TimelineEventType
  text: string
  photo_url?: string | null
  /** If set, this entry changed the dog's status to this value. */
  new_status?: DogStatus | null
  created_at: string
}

export type FundraiserType = 'vaquinha' | 'transport' | 'foster' | 'food' | 'medication'
export type FundraiserStatus = 'open' | 'closed'

export interface Fundraiser {
  id: ID
  dog_id: ID | null
  type: FundraiserType
  title: string
  description: string
  goal_cents: Cents
  raised_cents: Cents
  status: FundraiserStatus
  created_on: ISODate
}

export type EntryKind = 'income' | 'expense'
export type FinanceCategory = 'donation' | 'transport' | 'food' | 'medication' | 'foster' | 'vet' | 'other'

export interface FinanceEntry {
  id: ID
  date: ISODate
  kind: EntryKind
  category: FinanceCategory
  amount_cents: Cents
  description: string
  dog_id?: ID | null
  fundraiser_id?: ID | null
}

/** Private (admin only): volunteers and foster homes. */
export interface Foster {
  id: ID
  name: string
  phone: string
  neighborhood: string
}

export interface Settings {
  pix_key: string
  pix_holder: string
  /** Required by the Pix QR code (BR Code), max 15 chars. */
  pix_city: string
  adoption_contact_name: string
  adoption_contact_phone: string
  instagram: string
  /** WhatsApp group/community invite link (https://chat.whatsapp.com/…). Empty = hidden. */
  group_link: string
}

export interface MonthlyReport {
  month: string // YYYY-MM
  income_cents: Cents
  expense_cents: Cents
  by_category: { category: FinanceCategory; kind: EntryKind; total_cents: Cents }[]
  entries: FinanceEntry[]
  rescues: Pick<Dog, 'id' | 'name' | 'slug'>[]
  adoptions: Pick<Dog, 'id' | 'name' | 'slug'>[]
}

export type NewTimelineEntry = Omit<TimelineEntry, 'id' | 'created_at'>
export type NewFinanceEntry = Omit<FinanceEntry, 'id'>
export type NewFundraiser = Pick<Fundraiser, 'dog_id' | 'type' | 'title' | 'description' | 'goal_cents'>
