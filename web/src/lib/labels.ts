import type {
  DogSize,
  DogStatus,
  FinanceCategory,
  FundraiserType,
  Sex,
  TimelineEventType,
} from '@/types/models'

export const statusLabel: Record<DogStatus, string> = {
  rescued: 'Resgatado',
  in_treatment: 'Em tratamento',
  in_foster: 'Em LT',
  available: 'Disponível para adoção',
  missing: 'Desaparecido',
  adopted: 'Adotado',
  deceased: 'Óbito',
}

export const statusShort: Record<DogStatus, string> = {
  ...statusLabel,
  available: 'Para adoção',
}

export const statusOrder: DogStatus[] = [
  'available',
  'missing',
  'in_treatment',
  'in_foster',
  'rescued',
  'adopted',
  'deceased',
]

export const sexLabel: Record<Sex, string> = { male: 'Macho', female: 'Fêmea' }

export const sizeLabel: Record<DogSize, string> = {
  small: 'Porte P',
  medium: 'Porte M',
  large: 'Porte G',
}

export const traitLabels = {
  docile: 'Dócil',
  neutered: 'Castrado',
  deparasitized: 'Desparasitado',
  dewormed: 'Vermifugado',
} as const

export const eventLabel: Record<TimelineEventType, string> = {
  rescue: 'Resgate',
  vet: 'Consulta / vet',
  medication: 'Medicação',
  foster_change: 'Mudança de LT',
  adoption: 'Adoção',
  update: 'Atualização',
  missing: 'Desaparecimento',
  found: 'Reencontrado',
  death: 'Óbito',
}

export const eventIcon: Record<TimelineEventType, string> = {
  rescue: '🚑',
  vet: '🩺',
  medication: '💊',
  foster_change: '🏠',
  adoption: '💚',
  update: '📝',
  missing: '🔎',
  found: '🎉',
  death: '🕊️',
}

export const fundraiserTypeLabel: Record<FundraiserType, string> = {
  vaquinha: 'Vaquinha',
  transport: 'Transporte',
  foster: 'Lar temporário',
  food: 'Ração',
  medication: 'Medicação',
}

export const fundraiserTypeIcon: Record<FundraiserType, string> = {
  vaquinha: '💰',
  transport: '🚗',
  foster: '🏠',
  food: '🥣',
  medication: '💊',
}

export const categoryLabel: Record<FinanceCategory, string> = {
  donation: 'Doações',
  transport: 'Transporte',
  food: 'Alimentação',
  medication: 'Medicação',
  foster: 'Lar temporário',
  vet: 'Veterinário',
  other: 'Outros',
}

export const expenseCategories: FinanceCategory[] = [
  'transport',
  'food',
  'medication',
  'foster',
  'vet',
  'other',
]
