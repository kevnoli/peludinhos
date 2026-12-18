import { PhBowlFood, PhCar, PhCoins, PhHouse, PhPill } from '@/lib/icons'
import type { Component } from 'vue'
import type { FundraiserType } from '@/types/models'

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
