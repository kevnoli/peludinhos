import {
  PhAmbulance,
  PhBird,
  PhBowlFood,
  PhCar,
  PhCat,
  PhCoins,
  PhConfetti,
  PhDog,
  PhHeart,
  PhHouse,
  PhMagnifyingGlass,
  PhNotePencil,
  PhPill,
  PhStethoscope,
} from '@phosphor-icons/vue'
import type { Component } from 'vue'
import type {
  AnimalSize,
  AnimalStatus,
  ExpenseCategory,
  FivFelv,
  FundraiserType,
  Sex,
  Species,
  TimelineEventType,
} from '@/types/models'

export const statusLabel: Record<AnimalStatus, string> = {
  rescued: 'Resgatado',
  in_treatment: 'Em tratamento',
  in_foster: 'Em LT',
  available: 'Disponível para adoção',
  missing: 'Desaparecido',
  adopted: 'Adotado',
  deceased: 'Óbito',
}

export const statusShort: Record<AnimalStatus, string> = {
  ...statusLabel,
  available: 'Para adoção',
}

export const statusOrder: AnimalStatus[] = [
  'available',
  'missing',
  'in_treatment',
  'in_foster',
  'rescued',
  'adopted',
  'deceased',
]

/** Set only by their own flows (adoption, foster stays: phase 2), never by the timeline form. */
export const flowStatuses: AnimalStatus[] = ['adopted', 'in_foster']

export const speciesLabel: Record<Species, string> = { dog: 'Cão', cat: 'Gato' }
export const speciesPlural: Record<Species, string> = { dog: 'Cães', cat: 'Gatos' }
export const speciesIcon: Record<Species, Component> = { dog: PhDog, cat: PhCat }
/** No photo yet: a drawing in the logo's style, per species (spec §10). */
export const speciesFallback: Record<Species, string> = { dog: '/fallback-dog.svg', cat: '/fallback-cat.svg' }

export const fivFelvLabel: Record<FivFelv, string> = {
  not_tested: 'Não testado',
  negative: 'Negativo',
  positive: 'Positivo',
}

export const sexLabel: Record<Sex, string> = { male: 'Macho', female: 'Fêmea' }

export const sizeLabel: Record<AnimalSize, string> = {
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

export const eventIcon: Record<TimelineEventType, Component> = {
  rescue: PhAmbulance,
  vet: PhStethoscope,
  medication: PhPill,
  foster_change: PhHouse,
  adoption: PhHeart,
  update: PhNotePencil,
  missing: PhMagnifyingGlass,
  found: PhConfetti,
  death: PhBird,
}

export const fundraiserTypeLabel: Record<FundraiserType, string> = {
  vaquinha: 'Vaquinha',
  transport: 'Transporte',
  foster: 'Lar temporário',
  food: 'Ração',
  medication: 'Medicação',
}

export const fundraiserTypeIcon: Record<FundraiserType, Component> = {
  vaquinha: PhCoins,
  transport: PhCar,
  foster: PhHouse,
  food: PhBowlFood,
  medication: PhPill,
}

export const categoryLabel: Record<ExpenseCategory, string> = {
  vet: 'Veterinário',
  medication: 'Medicação',
  food: 'Ração',
  transport: 'Transporte',
  foster: 'LT',
  other: 'Outros',
}
