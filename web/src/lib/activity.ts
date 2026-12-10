import type { AuditEntry } from '@/types/models'

/** What each table is, with its article, as the sentence needs it. */
const things: Record<string, string> = {
  animals: 'o animal',
  timeline: 'um registro de',
  photos: 'uma foto de',
  expenses: 'o gasto',
  fundraisers: 'o pedido de ajuda',
  people: 'a pessoa',
  adoptions: 'a adoção de',
  foster_stays: 'o LT de',
  bazaar_items: 'o item do bazar',
  settings: 'as configurações',
  users: 'a conta de',
  user_identities: 'a senha de',
  admin_invites: 'um convite',
  private_files: 'um arquivo',
}

const verbs: Record<string, string> = {
  create: 'criou',
  update: 'editou',
  delete: 'excluiu',
  restore: 'restaurou',
  purge: 'apagou de vez',
  reveal_cpf: 'viu o CPF de',
  open_file: 'abriu',
  deactivate: 'desativou a conta de',
  reactivate: 'reativou a conta de',
}

/** "editou o animal", "criou um convite", "viu o CPF de". The label follows it. */
export function activityText(e: AuditEntry): string {
  if (e.entity === 'users' && e.action === 'create') return 'entrou na equipe'
  if (e.entity === 'user_identities' && e.action === 'update') return 'trocou a senha de'
  if (e.entity === 'admin_invites' && e.action === 'purge') return 'cancelou um convite'
  if (e.entity === 'private_files' && e.action === 'open_file') return 'abriu um termo de adoção de'
  const verb = verbs[e.action] ?? e.action
  if (['reveal_cpf', 'deactivate', 'reactivate'].includes(e.action)) return verb
  return `${verb} ${things[e.entity] ?? e.entity}`
}

/** Who did it. Null is the app itself: the nightly jobs and the CLI. A new
 * account (from an invite or `create-admin`) is its own subject. */
export function activityWho(e: AuditEntry): string {
  if (e.entity === 'users' && e.action === 'create') return e.label ?? 'Uma conta nova'
  return e.user_name ?? 'O sistema'
}

/** The label after the sentence; the new account's name is already the subject. */
export function activityLabel(e: AuditEntry): string | null {
  if (e.entity === 'users' && e.action === 'create') return null
  if (e.entity === 'private_files') return null
  return e.label
}

/** Column names in pt-BR. Anything missing is shown as stored. */
const fields: Record<string, string> = {
  name: 'nome',
  species: 'espécie',
  sex: 'sexo',
  age_estimate: 'idade',
  size: 'porte',
  fiv_felv: 'FIV/FeLV',
  found_location: 'onde foi achado',
  current_location: 'onde está',
  description: 'descrição',
  slug: 'link',
  traits: 'características',
  status: 'situação',
  rescued_at: 'data do resgate',
  private_notes: 'notas privadas',
  deleted_at: 'exclusão',
  purged_at: 'remoção',
  details: 'detalhes',
  price_cents: 'preço',
  whatsapp: 'WhatsApp',
  sold_at: 'venda',
  full_name: 'nome',
  street: 'rua',
  number: 'número',
  complement: 'complemento',
  neighborhood: 'bairro',
  city: 'cidade',
  cep: 'CEP',
  notes: 'observações',
  cpf_encrypted: 'CPF',
  cpf_hash: 'CPF',
  consent_at: 'consentimento',
  anonymized_at: 'remoção dos dados',
  pix_key: 'chave Pix',
  pix_holder: 'favorecido',
  pix_city: 'cidade do Pix',
  adoption_contact_name: 'contato de adoção',
  adoption_contact_phone: 'telefone de adoção',
  bazar_whatsapp: 'WhatsApp do bazar',
  instagram: 'Instagram',
  group_link: 'link do grupo',
  password_hash: 'senha',
  email: 'e-mail',
  role: 'papel',
  is_active: 'acesso',
  term_signed: 'termo assinado',
  term_file_id: 'termo',
  animal_id: 'animal',
  person_id: 'pessoa',
  adopted_at: 'data da adoção',
  returned_at: 'devolução',
  return_reason: 'motivo da devolução',
  started_at: 'início',
  ended_at: 'fim',
  type: 'tipo',
  title: 'título',
  goal_cents: 'meta',
  contact_name: 'contato',
  contact_whatsapp: 'WhatsApp do contato',
  raised_cents: 'valor arrecadado',
  raised_updated_at: 'atualização do valor',
  closed_at: 'conclusão',
  raffle: 'rifa',
  caption: 'legenda',
  position: 'ordem',
  is_cover: 'capa',
  is_public: 'público',
  category: 'categoria',
  amount_cents: 'valor',
  spent_at: 'data',
  receipt_photo_id: 'recibo',
  receipt_public: 'recibo público',
  fundraiser_id: 'pedido',
  text: 'texto',
  occurred_at: 'data',
  photo_id: 'foto',
  new_status: 'nova situação',
}

/** The edited fields, only for edits ("descrição, situação"); repeated labels once. */
export function activityFields(e: AuditEntry): string {
  if (e.action !== 'update' || e.entity === 'user_identities') return ''
  return [...new Set(e.changed.map((f) => fields[f] ?? f))].join(', ')
}
