<script lang="ts">
import { publicPreview } from '@/services/publicPreview'

const totals = publicPreview<
  Pick<MonthlyReport, 'month' | 'total_cents' | 'by_category'> & { latest: boolean }
>()
</script>

<script setup lang="ts">
import { PhCaretLeft, PhCaretRight, PhHeart, PhPlusRegular, PhShareNetwork } from '@/lib/icons'
import { computed, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import ExpenseList from '@/components/ExpenseList.vue'
import ExpenseSheet from '@/components/ExpenseSheet.vue'
import { money, monthName, toDay, todayISO } from '@/lib/format'
import { categoryLabel } from '@/lib/labels'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { Expense, ID, MonthlyReport } from '@/types/models'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'

const props = defineProps<{ month?: string }>()
const router = useRouter()
const auth = useAuthStore()
const { toast, flash } = useToast()

const months = ref<string[] | null>(null)
const report = ref<MonthlyReport | null>(null)
const monthsError = ref('')
const reportError = ref('')
const revision = ref(0)
const editor = ref<{ id?: ID } | null>(null)

const currentMonth = todayISO().slice(0, 7)
const explicitMonth = computed(() =>
  props.month && /^(?!0000)\d{4}-(0[1-9]|1[0-2])$/.test(props.month) ? props.month : null,
)
const selectedMonth = computed(
  () => explicitMonth.value ?? (months.value && (months.value[0] ?? currentMonth)),
)
const previousVisit = auth.isAdmin ? null : totals.read()
const preview = ref(explicitMonth.value || previousVisit?.latest ? previousVisit : null)
watch(
  () => auth.isAdmin,
  (admin) => {
    if (admin) {
      totals.clear()
      preview.value = null
    }
  },
  { immediate: true },
)
const month = computed(() => selectedMonth.value ?? preview.value?.month ?? currentMonth)
const summary = computed(() => report.value ?? (preview.value?.month === month.value ? preview.value : null))
const range = computed(() => [...(months.value ?? [])].reverse())
const previous = computed(() => months.value?.find((m) => m < month.value))
const next = computed(() => range.value.find((m) => m > month.value))

async function loadMonths() {
  monthsError.value = ''
  try {
    months.value = await api.reportMonths()
  } catch (e) {
    preview.value = null
    totals.clear()
    monthsError.value = (e as Error).message
    months.value ??= []
  }
}
loadMonths()

watch(
  [selectedMonth, revision],
  async ([m], _, onCleanup) => {
    if (!m) return
    const admin = auth.isAdmin
    let stale = false
    onCleanup(() => (stale = true))
    report.value = null
    reportError.value = ''
    try {
      const result = await api.monthlyReport(m)
      if (stale) return
      report.value = result
      preview.value = null
      if (!admin && !auth.isAdmin) {
        const { month, total_cents, by_category } = result
        totals.save({ month, total_cents, by_category, latest: month === months.value?.[0] })
      }
    } catch (e) {
      if (!stale) {
        totals.clear()
        preview.value = null
        reportError.value = (e as Error).message
      }
    }
  },
  { immediate: true },
)

const reportMonth = (target: string) => ({ name: 'finances', params: { month: target } })

// Keep the selected month centered in the strip (without scrolling the page).
const strip = ref<HTMLElement | null>(null)
watch(
  [month, range],
  async () => {
    await nextTick()
    const el = strip.value
    const pill = el?.querySelector<HTMLElement>('[aria-current="page"]')
    if (!el || !pill) return
    const left = el.scrollLeft + pill.getBoundingClientRect().left - el.getBoundingClientRect().left
    el.scrollTo({ left: left - (el.clientWidth - pill.offsetWidth) / 2, behavior: 'smooth' })
  },
  { flush: 'post' },
)

const pillColors = ['green', 'orange', '', 'brown']
const maxCat = computed(() => Math.max(1, ...(summary.value?.by_category.map((c) => c.total_cents) ?? [])))
const adoptionAnimals = computed(() => [
  ...new Map(report.value?.adoptions.map((animal) => [animal.id, animal])).values(),
])

async function refresh(expense?: Expense) {
  editor.value = null
  flash(expense ? 'Gasto salvo!' : 'Gasto excluído.')
  const target = expense ? toDay(expense.spent_at).slice(0, 7) : month.value
  const sameMonth = target === month.value
  await router.replace(reportMonth(target))
  if (sameMonth) revision.value++
  await loadMonths()
}
</script>

<template>
  <header class="head">
    <p class="kicker">Prestação de contas</p>
    <div class="month-nav">
      <button
        class="nav"
        @click="previous && router.replace(reportMonth(previous))"
        aria-label="Mês anterior"
        :disabled="!previous"
      >
        <PhCaretLeft aria-hidden="true" />
      </button>
      <h1>
        <span class="script">{{ monthName(month) }}</span>
        <small>{{ month.slice(0, 4) }}</small>
      </h1>
      <button
        class="nav"
        @click="next && router.replace(reportMonth(next))"
        aria-label="Próximo mês"
        :disabled="!next"
      >
        <PhCaretRight aria-hidden="true" />
      </button>
    </div>
    <nav v-if="range.length" ref="strip" class="month-strip" aria-label="Meses">
      <RouterLink
        v-for="m in range"
        :key="m"
        :to="reportMonth(m)"
        replace
        class="chip"
        :class="{ green: m === month }"
        :aria-current="m === month ? 'page' : undefined"
      >
        {{ monthName(m).slice(0, 3) }}<small>/{{ m.slice(2, 4) }}</small>
      </RouterLink>
    </nav>
  </header>

  <div v-if="monthsError" class="empty">
    <p class="error" role="alert">{{ monthsError }}</p>
    <button class="btn small ghost" @click="loadMonths">Recarregar meses</button>
  </div>
  <div v-if="reportError" class="empty">
    <p class="error" role="alert">{{ reportError }}</p>
    <button class="btn small ghost" @click="revision++">Recarregar gastos</button>
  </div>
  <div v-else-if="!summary">
    <span class="sk" style="height: 5.5rem; border-radius: var(--radius); margin-bottom: 1rem"></span>
    <ListSkeleton :rows="5" />
  </div>
  <template v-else>
    <p v-if="!report" role="status">Valores da última visita. Atualizando…</p>
    <div class="card total">
      <span>Gastos do mês</span>
      <strong>{{ money(summary.total_cents) }}</strong>
      <RouterLink
        v-if="auth.isAdmin"
        class="btn small ghost share"
        :to="{ name: 'finances-share', params: { month } }"
      >
        <PhShareNetwork aria-hidden="true" />Compartilhar
      </RouterLink>
    </div>
    <section v-if="summary.by_category.length">
      <div class="section-title"><h2>Gastos por categoria</h2></div>
      <ul class="cats card">
        <li v-for="(c, i) in summary.by_category" :key="c.category">
          <span class="chip" :class="pillColors[i % pillColors.length]">{{ categoryLabel[c.category] }}</span>
          <div class="bar"><div :style="{ width: (c.total_cents / maxCat) * 100 + '%' }"></div></div>
          <strong>{{ money(c.total_cents) }}</strong>
        </li>
      </ul>
    </section>
  </template>
  <template v-if="report">
    <section v-if="report.rescues.length || report.adoptions.length" class="pets card">
      <h2>Resumo pet <span class="script">{{ monthName(month) }}</span></h2>
      <div class="pet-stats">
        <div>
          <strong>{{ report.rescues.length }}</strong>
          {{ report.rescues.length === 1 ? 'resgate' : 'resgates' }}
        </div>
        <div>
          <strong>{{ report.adoptions.length }}</strong>
          {{ report.adoptions.length === 1 ? 'adoção' : 'adoções' }}
        </div>
      </div>
      <p v-if="report.rescues.length">
        <span class="muted">Resgatados:</span>
        <RouterLink
          v-for="d in report.rescues"
          :key="d.id"
          :to="{ name: 'animal', params: { slug: d.slug } }"
          class="pet"
          >{{ d.name }}</RouterLink
        >
      </p>
      <p v-if="report.adoptions.length">
        <span class="muted">Adotados:</span>
        <RouterLink
          v-for="d in adoptionAnimals"
          :key="d.id"
          :to="{ name: 'animal', params: { slug: d.slug } }"
          class="pet"
          ><PhHeart aria-hidden="true" />{{ d.name }}</RouterLink
        >
      </p>
    </section>

    <section>
      <div class="section-title">
        <h2>Gastos</h2>
        <button v-if="auth.isAdmin" class="btn small" @click="editor = {}">
          <PhPlusRegular aria-hidden="true" />Novo<span class="visually-hidden"> gasto</span>
        </button>
      </div>
      <ExpenseList v-if="report.expenses.length" :expenses="report.expenses" class="card">
        <template v-if="auth.isAdmin" #default="{ expense }">
          <button
            class="btn small ghost"
            :aria-label="`Editar gasto: ${expense.description || money(expense.amount_cents)}`"
            @click="editor = { id: expense.id }"
          >
            Editar
          </button>
        </template>
      </ExpenseList>
      <p v-else class="empty">Nenhum gasto neste mês.</p>
    </section>
  </template>
  <ExpenseSheet
    v-if="auth.isAdmin && editor"
    :expense-id="editor.id"
    @close="editor = null"
    @saved="refresh"
    @deleted="refresh()"
  />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.head {
  text-align: center;
  margin-bottom: 1rem;
}
.kicker {
  font-family: var(--font-head);
  font-weight: 600;
  color: var(--green);
  text-transform: uppercase;
  letter-spacing: 0.08em;
  font-size: 0.85rem;
  margin: 0;
}
.month-nav {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.75rem;
}
.month-nav h1 {
  margin: 0;
  display: flex;
  align-items: baseline;
  gap: 0.4rem;
}
.month-nav .script {
  font-size: 2.6rem;
}
.month-nav small {
  font-size: 1.1rem;
  color: var(--muted);
}
.nav {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 2px solid var(--green);
  background: #fff;
  color: var(--green);
  font-size: 1.4rem;
  display: grid;
  place-items: center;
  cursor: pointer;
}
.nav:disabled {
  opacity: 0.3;
}
.month-strip {
  display: flex;
  gap: 0.35rem;
  overflow-x: auto;
  scrollbar-width: none;
  margin: 0.6rem -16px 0;
  padding: 0.2rem 16px;
  scroll-padding: 0 16px;
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 16px, #000 calc(100% - 16px), transparent);
  mask-image: linear-gradient(90deg, transparent, #000 16px, #000 calc(100% - 16px), transparent);
}
.month-strip::-webkit-scrollbar {
  display: none;
}
.month-strip a {
  flex: none;
  text-decoration: none;
  min-height: 34px;
}
.month-strip a small {
  opacity: 0.6;
  font-size: 0.75em;
}
.total {
  padding: 0.9rem 1rem;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.total span {
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--muted);
}
.total strong {
  font-family: var(--font-head);
  font-weight: 600;
  font-size: 2rem;
}
.total .share {
  margin-top: 0.5rem;
  text-decoration: none;
}
.cats {
  list-style: none;
  margin: 0;
  padding: 0.8rem;
  display: grid;
  gap: 0.6rem;
}
.cats li {
  display: grid;
  grid-template-columns: 8.5rem 1fr auto;
  align-items: center;
  gap: 0.6rem;
}
.cats .chip {
  justify-content: center;
}
.bar {
  height: 10px;
  background: var(--cream);
  border-radius: 999px;
  overflow: hidden;
}
.bar div {
  height: 100%;
  background: var(--orange);
  border-radius: inherit;
}
.cats strong {
  font-size: 0.9rem;
  white-space: nowrap;
}
@media (max-width: 400px) {
  .cats li {
    grid-template-columns: 1fr auto;
  }
  .cats .bar {
    grid-column: 1 / -1;
    grid-row: 2;
  }
}
.pets {
  margin-top: 1.5rem;
  padding: 1rem;
  background: linear-gradient(135deg, #fff, var(--cream));
}
.pet-stats {
  display: flex;
  gap: 1.5rem;
  margin: 0.25rem 0 0.5rem;
}
.pet-stats strong {
  font-family: var(--font-head);
  font-size: 2rem;
  color: var(--green);
  margin-right: 0.2rem;
}
.pets p {
  margin: 0.3rem 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  align-items: center;
}
.pet {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  background: #fff;
  border-radius: 999px;
  padding: 0.1rem 0.6rem;
  font-weight: 700;
  text-decoration: none;
  border: 1px solid var(--line);
}
</style>
