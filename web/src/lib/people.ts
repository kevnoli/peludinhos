import { ApiError } from '@/services/errors'
import type { AdopterField, PersonBadge, PersonFields } from '@/types/models'

/** `5577999990000` → `(77) 99999-0000`; anything else as is. */
export function whatsappDisplay(digits: string): string {
  const local = digits.startsWith('55') && digits.length >= 12 ? digits.slice(2) : digits
  const m = /^(\d{2})(\d{4,5})(\d{4})$/.exec(local)
  return m ? `(${m[1]}) ${m[2]}-${m[3]}` : digits
}

export const waLink = (digits: string) => `https://wa.me/${digits}`

/** Same normalization as the API: DDD + number gets the country code. */
export function normalizeWhatsapp(input: string): string {
  const d = input.replace(/\D/g, '')
  return d.length === 10 || d.length === 11 ? `55${d}` : d
}

export const onlyDigits = (s: string) => s.replace(/\D/g, '')

/** CPF check digits, so an 11-digit phone number isn't sent to the CPF lookup. */
export function isCpf(input: string): boolean {
  const d = onlyDigits(input)
  if (d.length !== 11 || /^(\d)\1{10}$/.test(d)) return false
  const check = (len: number) => {
    let sum = 0
    for (let i = 0; i < len; i++) sum += Number(d[i]) * (len + 1 - i)
    return ((sum * 10) % 11) % 10
  }
  return check(9) === Number(d[9]) && check(10) === Number(d[10])
}

/** One badge per kind and animal (two past stays with Billi read as one "Foi LT de Billi"). */
export function uniqueBadges(badges: PersonBadge[]): PersonBadge[] {
  const seen = new Set<string>()
  return badges.filter((b) => {
    const key = `${b.kind}-${b.animal_id}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })
}

export function badgeLabel(b: PersonBadge): string {
  if (b.kind === 'adopted') return `Adotou: ${b.animal_name}`
  if (b.kind === 'adoption_returned') return `Adoção devolvida: ${b.animal_name}`
  if (b.kind === 'foster_current') return `LT: ${b.animal_name}`
  return `Foi LT de ${b.animal_name}`
}

export type PersonField = keyof PersonFields | 'cpf'

export const personFieldLabel: Record<PersonField, string> = {
  full_name: 'Nome completo',
  whatsapp: 'WhatsApp',
  cpf: 'CPF',
  cep: 'CEP',
  street: 'Rua',
  number: 'Número',
  complement: 'Complemento',
  neighborhood: 'Bairro',
  city: 'Cidade',
  notes: 'Observações',
}

/** What an adopter must have (spec §5), in form order. */
export const adopterFields: AdopterField[] = [
  'full_name',
  'whatsapp',
  'cpf',
  'cep',
  'street',
  'number',
  'neighborhood',
  'city',
]
/** A foster home needs only name and WhatsApp. */
export const fosterFields: AdopterField[] = ['full_name', 'whatsapp']

/** A delete that would leave the status inconsistent: ask "E agora…?" and resend with it. */
export const needsStatus = (e: unknown) =>
  e instanceof ApiError && e.status === 409 && e.message.endsWith('Informe o novo status.')
