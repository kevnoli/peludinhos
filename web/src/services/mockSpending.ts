/**
 * Example spending until phase 3 brings expenses to the API. Expenses only:
 * the app never records income (spec §4). Not linked to real animals.
 */
import type { Expense, ExpenseCategory, MonthlyReport } from '@/types/models'

let n = 0
const ex = (
  spent_at: string,
  category: ExpenseCategory,
  amount_cents: number,
  description: string,
): Expense => ({
  id: `ex-${++n}`,
  spent_at,
  category,
  amount_cents,
  description,
})

const expenses: Expense[] = [
  ex('2026-10-05', 'medication', 8500, 'Antibiótico'),
  ex('2026-10-08', 'food', 32000, 'Ração 40 kg'),
  ex('2026-10-09', 'vet', 12000, 'Atendimento'),
  ex('2026-10-12', 'vet', 18000, 'Castração'),
  ex('2026-10-14', 'transport', 4000, 'Uber até o LT'),
  ex('2026-10-25', 'foster', 15000, 'Ajuda de custo LT'),
  ex('2026-11-05', 'vet', 36000, 'Castração + vacinas'),
  ex('2026-11-09', 'vet', 14000, 'Consulta e raspado de pele'),
  ex('2026-11-10', 'medication', 9800, 'Medicação sarna'),
  ex('2026-11-12', 'food', 29500, 'Ração 35 kg'),
  ex('2026-11-20', 'vet', 180000, 'Cirurgia ortopédica'),
  ex('2026-11-25', 'foster', 15000, 'Ajuda de custo LT'),
  ex('2026-11-28', 'medication', 7200, 'Anti-inflamatório'),
  ex('2026-11-29', 'other', 3500, 'Coleira e guia'),
]

export const mockSpending = {
  async monthlyReport(month: string): Promise<MonthlyReport> {
    const list = expenses
      .filter((e) => e.spent_at.startsWith(month))
      .sort((a, b) => a.spent_at.localeCompare(b.spent_at))
    const totals = new Map<ExpenseCategory, number>()
    for (const e of list) totals.set(e.category, (totals.get(e.category) ?? 0) + e.amount_cents)
    return {
      month,
      total_cents: list.reduce((s, e) => s + e.amount_cents, 0),
      by_category: [...totals]
        .map(([category, total_cents]) => ({ category, total_cents }))
        .sort((a, b) => b.total_cents - a.total_cents),
      expenses: list,
      rescues: [],
      adoptions: [],
    }
  },
  async months(): Promise<string[]> {
    return [...new Set(expenses.map((e) => e.spent_at.slice(0, 7)))].sort().reverse()
  },
}
