/**
 * Domain models, shaped like the FastAPI/SQLModel Read models in `api/app/models`
 * (snake_case fields, money as integer centavos). Kept by hand for now (spec §9).
 *
 * Dates: every `*_at` is an ISO 8601 timestamp with offset. Day-only fields
 * (rescued_at, occurred_at…) are stored at 12:00 America/Bahia and are sent
 * back to the API as `YYYY-MM-DD`.
 */

export type ID = string
/** ISO date, `YYYY-MM-DD` (what date inputs and Create/Update bodies use). */
export type ISODate = string
/** ISO 8601 timestamp with offset. */
export type Timestamp = string
/** Money in integer centavos (R$ 12,50 → 1250). */
export type Cents = number

export type Species = 'dog' | 'cat'

export type AnimalStatus =
  | 'rescued'
  | 'in_treatment'
  | 'in_foster'
  | 'available'
  /** Lost / ran away; `current_location` holds where it was last seen. */
  | 'missing'
  | 'adopted'
  | 'deceased'

export type Sex = 'male' | 'female'
export type AnimalSize = 'small' | 'medium' | 'large'
export type FivFelv = 'not_tested' | 'negative' | 'positive'

export interface Photo {
  id: ID
  /** 1600px WebP: `/photos/…` when public, `/api/admin/files/…` when private (admin only). */
  url: string
  /** 480px WebP. */
  thumb_url: string
  /** A receipt sent as PDF: `url` and `thumb_url` are the PDF itself, width and height are 0. */
  is_pdf: boolean
  width: number
  height: number
  caption: string
  is_cover: boolean
  position: number | null
}

export type PhotoOwnerKind = 'animal' | 'timeline' | 'receipt' | 'bazaar'

export interface PhotoAdmin extends Photo {
  owner_kind: PhotoOwnerKind
  animal_id: ID | null
  bazaar_item_id: ID | null
  is_public: boolean
}

export interface OpenRequest {
  type: FundraiserType
  title: string
}

export interface Animal {
  id: ID
  slug: string
  name: string
  species: Species
  sex: Sex
  /** Free text, e.g. "2-3 anos", "6 meses". */
  age_estimate: string
  /** Dogs only. */
  size: AnimalSize | null
  /** Cats only. */
  fiv_felv: FivFelv | null
  traits: string[]
  /** Where it was found ("Encontrado em"). */
  found_location: string
  rescued_at: Timestamp
  status: AnimalStatus
  /** Public, coarse location (e.g. "Lar temporário – Centro"). */
  current_location: string
  description: string
  /** Gallery photos, public ones only. */
  photos: Photo[]
  cover: Photo | null
  /** Computed by the API from public data: titles of open help requests. */
  open_requests: OpenRequest[]
  /** Computed by the API from public data: the newest public timeline entry. */
  last_entry: { type: TimelineEventType; occurred_at: Timestamp } | null
  created_at: Timestamp
  updated_at: Timestamp
  /** Admin only. */
  private_notes?: string
  /** Admin only: the "Adotante" card. */
  active_adoption?: RelationBrief | null
  /** Admin only: the "LT atual" card. */
  current_stay?: RelationBrief | null
}

// --- People, adoptions and foster stays (admin only, spec §5) ---

export interface PersonRef {
  id: ID
  full_name: string
  anonymized: boolean
}

/** An adoption or foster stay, as the animal page shows it. */
export interface RelationBrief {
  /** The adoption or foster stay id. */
  id: ID
  person: PersonRef
  since: Timestamp
}

export interface AnimalRef {
  id: ID
  slug: string
  name: string
  status: AnimalStatus
}

export interface PersonBadge {
  kind: 'foster_current' | 'foster_past' | 'adopted' | 'adoption_returned'
  animal_id: ID
  animal_name: string
  animal_slug: string
}

export interface PersonListItem {
  id: ID
  full_name: string
  /** Digits with the country code (`5577…`), as wa.me needs. */
  whatsapp: string
  neighborhood: string
  /** `•••.456.789-••` */
  cpf_masked: string | null
  anonymized_at: Timestamp | null
  badges: PersonBadge[]
}

/** Fields an adopter must have on file (spec §5). */
export type AdopterField =
  | 'full_name'
  | 'whatsapp'
  | 'cpf'
  | 'street'
  | 'number'
  | 'neighborhood'
  | 'city'
  | 'cep'

export interface PersonFields {
  full_name: string
  whatsapp: string
  street: string
  number: string
  complement: string
  neighborhood: string
  city: string
  cep: string
  notes: string
}

export interface PersonInput extends Partial<PersonFields> {
  /** Sent in full; masks are accepted. `""` clears it. */
  cpf?: string
}

export interface Adoption {
  id: ID
  animal: AnimalRef
  person: PersonRef
  adopted_at: Timestamp
  status: 'active' | 'returned'
  returned_at: Timestamp | null
  return_reason: string | null
  term_signed: boolean
  term_file_id: ID | null
  notes: string
  created_at: Timestamp
}

export interface FosterStay {
  id: ID
  animal: AnimalRef
  person: PersonRef
  started_at: Timestamp
  ended_at: Timestamp | null
  created_at: Timestamp
}

export interface Person extends PersonFields {
  id: ID
  cpf_masked: string | null
  missing_for_adoption: AdopterField[]
  consent_at: Timestamp | null
  anonymized_at: Timestamp | null
  created_at: Timestamp
  updated_at: Timestamp
  adoptions: Adoption[]
  /** Current first. */
  foster_stays: FosterStay[]
  /** Deleted adoptions or stays count too: then only "Remover dados" applies. */
  has_history: boolean
}

export interface NewAdoption {
  person_id: ID
  adopted_at: ISODate
  /** The adopter agreed to have their data kept for follow-up (spec §7). */
  consent: boolean
  term_signed: boolean
  term_file_id: ID | null
  notes: string
}

export interface PrivateFile {
  id: ID
  kind: 'adoption_term'
  content_type: string
  size: number
  url: string
}

export interface AnimalInput {
  name: string
  species: Species
  sex: Sex
  age_estimate: string
  size: AnimalSize | null
  fiv_felv: FivFelv | null
  traits: string[]
  found_location: string
  current_location: string
  description: string
  rescued_at: ISODate
  private_notes: string
}

export interface NewAnimal extends AnimalInput {
  status: AnimalStatus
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
  animal_id: ID
  occurred_at: Timestamp
  type: TimelineEventType
  text: string
  is_public: boolean
  photo: Photo | PhotoAdmin | null
  /** If set, this entry changed the animal's status to this value. */
  new_status: AnimalStatus | null
  created_at: Timestamp
}

export interface NewTimelineEntry {
  animal_id: ID
  occurred_at: ISODate
  type: TimelineEventType
  text: string
  is_public: boolean
  new_status: AnimalStatus | null
  photo_id: ID | null
}

export type FundraiserType = 'vaquinha' | 'transport' | 'foster' | 'food' | 'medication'
export type FundraiserStatus = 'open' | 'closed'

export interface Fundraiser {
  id: ID
  animal: { id: ID; slug: string; name: string } | null
  type: FundraiserType
  title: string
  description: string
  /** null = no money goal (transport, LT…): no bar, no "Faltam". */
  goal_cents: Cents | null
  /** Who answers for a request that isn't money. Empty = the adoption contact. Public. */
  contact_name: string
  /** Digits with the country code, or null = the adoption contact. Public. */
  contact_whatsapp: string | null
  /** max(goal − raised, 0), or null without a goal. The amount raised is never public (spec §4). */
  missing_cents: Cents | null
  status: FundraiserStatus
  raised_updated_at: Timestamp | null
  closed_at: Timestamp | null
  created_at: Timestamp
  expenses: Expense[]
  /** A "rifa" to raise the money, or null. Public, sold numbers included. */
  raffle: Raffle | null
  /** Admin only. */
  raised_cents?: Cents | null
}

export interface RafflePrize {
  name: string
  /** Set after the draw; always a sold number. */
  winning_number: number | null
}

/** Numbers go from 1 to `number_count`. */
export interface Raffle {
  number_count: number
  price_cents: Cents
  draw_at: Timestamp | null
  prizes: RafflePrize[]
  sold_numbers: number[]
  /** "Vendas encerradas": the public can't pick numbers; the draw can start. */
  sales_closed_at: Timestamp | null
  /** Admin only. Who bought which numbers; sold numbers may have no buyer. */
  buyers?: RaffleBuyer[]
}

export interface RaffleBuyer {
  name: string
  /** Digits with the country code (the API normalizes any format), or null. */
  whatsapp: string | null
  numbers: number[]
}

/** Replaces a raffle's sales: the buyers, and the numbers sold without a name. */
export interface RaffleSales {
  buyers: RaffleBuyer[]
  numbers: number[]
}

export interface RaffleInput {
  number_count: number
  price_cents: Cents
  draw_on: ISODate | null
  prizes: RafflePrize[]
}

export interface NewFundraiser {
  animal_id: ID | null
  type: FundraiserType
  title: string
  description: string
  goal_cents: Cents | null
  contact_name: string
  /** Any format: the API normalizes it (DDD → country code). */
  contact_whatsapp: string | null
  /** On edit, null removes the raffle; leave it out to keep it as is. */
  raffle?: RaffleInput | null
}

export interface Settings {
  pix_key: string
  pix_holder: string
  /** Required by the Pix QR code (BR Code), max 15 chars. */
  pix_city: string
  adoption_contact_name: string
  adoption_contact_phone: string
  /** Digits with the country code; null = the adoption contact's phone (spec §6). */
  bazar_whatsapp: string | null
  instagram: string
  /** WhatsApp group/community invite link (https://chat.whatsapp.com/…). Empty = hidden. */
  group_link: string
}

export interface User {
  id: ID
  email: string
  name: string
  role: 'admin'
}

/** An account on the Admins screen. */
export interface AdminAccount extends User {
  is_active: boolean
  last_login_at: Timestamp | null
  created_at: Timestamp
}

/** An invite link not used yet and not expired. */
export interface PendingInvite {
  id: ID
  created_at: Timestamp
  expires_at: Timestamp
  created_by_name: string | null
}

/** The only time the link is seen: the API keeps its hash. */
export interface NewInvite extends PendingInvite {
  url: string
}

/** One line of the audit log (Atividade). The log keeps field names, never values. */
export interface AuditEntry {
  id: ID
  at: Timestamp
  user_id: ID | null
  user_name: string | null
  action: string
  entity: string
  entity_id: string
  changed: string[]
  label: string | null
  animal_slug: string | null
}

export interface AuditPage {
  items: AuditEntry[]
  /** Cursor for the next page; null at the end. */
  next: string | null
}

export interface TrashItem {
  entity: 'animal' | 'bazaar' | 'fundraiser' | 'photo' | 'timeline' | 'expense'
  id: ID
  label: string
  animal_id: ID | null
  deleted_at: Timestamp
}

// --- Spending ---

export type ExpenseCategory = 'vet' | 'medication' | 'food' | 'transport' | 'foster' | 'other'

interface ExpenseFields {
  category: ExpenseCategory
  amount_cents: Cents
  description: string
  animal_id: ID | null
  fundraiser_id: ID | null
}

export interface Expense extends ExpenseFields {
  id: ID
  spent_at: Timestamp
  animal: Pick<Animal, 'id' | 'name' | 'slug'> | null
  receipt: Photo | null
  created_at: Timestamp
  updated_at: Timestamp
}

export interface ExpenseAdmin extends Expense {
  receipt: PhotoAdmin | null
  receipt_public: boolean
}

export interface NewExpense extends ExpenseFields {
  spent_at: ISODate
  receipt_photo_id?: ID | null
  receipt_public?: boolean
}

export interface AnimalExpenses {
  total_cents: Cents
  expenses: Expense[]
}

export interface MonthlyReport {
  month: string // YYYY-MM
  total_cents: Cents
  by_category: { category: ExpenseCategory; total_cents: Cents }[]
  expenses: Expense[]
  rescues: Pick<Animal, 'id' | 'name' | 'slug'>[]
  adoptions: Pick<Animal, 'id' | 'name' | 'slug'>[]
}

// --- Bazar (spec §6) ---

export type BazaarStatus = 'available' | 'reserved' | 'sold'

export interface BazaarItemInput {
  name: string
  description: string
  /** Size, condition… (free text). */
  details: string
  /** null = "A combinar". */
  price_cents: Cents | null
  /** This item's WhatsApp (digits with country code). null = the bazar's default. */
  whatsapp: string | null
}

export interface BazaarItem extends BazaarItemInput {
  id: ID
  slug: string
  status: BazaarStatus
  sold_at: Timestamp | null
  created_at: Timestamp
  updated_at: Timestamp
  photos: Photo[]
  cover: Photo | null
}
