<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { dateShort, money, monthName, shiftMonth, todayISO } from '@/lib/format'
import { categoryLabel } from '@/lib/labels'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { Dog, MonthlyReport } from '@/types/models'

const props = defineProps<{ month?: string }>()
const router = useRouter()
const auth = useAuthStore()

const months = ref<string[]>([])
const report = ref<MonthlyReport | null>(null)
const dogs = ref<Map<string, Dog>>(new Map())

const defaultMonth = shiftMonth(todayISO().slice(0, 7), -1) // last closed month
const month = computed(() => (props.month && /^\d{4}-\d{2}$/.test(props.month) ? props.month : defaultMonth))

api.availableMonths().then((m) => (months.value = m))
api.listDogs().then((d) => (dogs.value = new Map(d.map((x) => [x.id, x]))))

watch(
  month,
  async (m) => {
    report.value = null
    report.value = await api.monthlyReport(m)
  },
  { immediate: true },
)

function go(delta: number) {
  router.replace({ name: 'finances', params: { month: shiftMonth(month.value, delta) } })
}

const balance = computed(() => (report.value ? report.value.income_cents - report.value.expense_cents : 0))
const expenseCats = computed(() => report.value?.by_category.filter((c) => c.kind === 'expense') ?? [])
const pillColors = ['green', 'orange', 'pink', 'brown']
const maxCat = computed(() => Math.max(1, ...expenseCats.value.map((c) => c.total_cents)))
</script>

<template>
  <header class="head">
    <p class="kicker">Prestação de contas</p>
    <div class="month-nav">
      <button class="nav" @click="go(-1)" aria-label="Mês anterior">‹</button>
      <h1>
        <span class="script">{{ monthName(month) }}</span>
        <small>{{ month.slice(0, 4) }}</small>
      </h1>
      <button class="nav" @click="go(1)" aria-label="Próximo mês" :disabled="month >= todayISO().slice(0, 7)">
        ›
      </button>
    </div>
    <div v-if="months.length" class="month-pills">
      <RouterLink
        v-for="m in months.slice(0, 6)"
        :key="m"
        :to="{ name: 'finances', params: { month: m } }"
        class="chip"
        :class="{ green: m === month }"
      >
        {{ monthName(m).slice(0, 3) }}/{{ m.slice(2, 4) }}
      </RouterLink>
    </div>
  </header>

  <p v-if="!report" class="empty">Carregando…</p>
  <template v-else>
    <div class="totals">
      <div class="card total in">
        <span>Entradas</span>
        <strong>{{ money(report.income_cents) }}</strong>
      </div>
      <div class="card total out">
        <span>Saídas</span>
        <strong>{{ money(report.expense_cents) }}</strong>
      </div>
      <div class="card total bal" :class="{ neg: balance < 0 }">
        <span>Saldo do mês</span>
        <strong>{{ money(balance) }}</strong>
      </div>
    </div>

    <section v-if="expenseCats.length">
      <div class="section-title"><h2>Gastos por categoria</h2></div>
      <ul class="cats card">
        <li v-for="(c, i) in expenseCats" :key="c.category">
          <span class="chip" :class="pillColors[i % pillColors.length]">{{ categoryLabel[c.category] }}</span>
          <div class="bar"><div :style="{ width: (c.total_cents / maxCat) * 100 + '%' }"></div></div>
          <strong>{{ money(c.total_cents) }}</strong>
        </li>
      </ul>
    </section>

    <section v-if="report.rescues.length || report.adoptions.length" class="pets card">
      <h2>Resumo pet <span class="script">{{ monthName(month) }}</span></h2>
      <div class="pet-stats">
        <div><strong>{{ report.rescues.length }}</strong> resgates</div>
        <div><strong>{{ report.adoptions.length }}</strong> adoções</div>
      </div>
      <p v-if="report.rescues.length">
        <span class="muted">Resgatados:</span>
        <RouterLink
          v-for="d in report.rescues"
          :key="d.id"
          :to="{ name: 'dog', params: { slug: d.slug } }"
          class="pet"
          >{{ d.name }}</RouterLink
        >
      </p>
      <p v-if="report.adoptions.length">
        <span class="muted">Adotados:</span>
        <RouterLink
          v-for="d in report.adoptions"
          :key="d.id"
          :to="{ name: 'dog', params: { slug: d.slug } }"
          class="pet"
          >{{ d.name }} 💚</RouterLink
        >
      </p>
    </section>

    <section>
      <div class="section-title">
        <h2>Lançamentos</h2>
        <RouterLink v-if="auth.isAdmin" to="/admin" class="btn small">+ Lançamento</RouterLink>
      </div>
      <ul v-if="report.entries.length" class="entries card">
        <li v-for="e in report.entries" :key="e.id">
          <div>
            <strong>{{ e.description }}</strong>
            <div class="muted meta">
              {{ dateShort(e.date) }} · {{ categoryLabel[e.category] }}
              <RouterLink
                v-if="e.dog_id && dogs.get(e.dog_id)"
                :to="{ name: 'dog', params: { slug: dogs.get(e.dog_id)!.slug } }"
              >
                · 🐾 {{ dogs.get(e.dog_id)!.name }}
              </RouterLink>
            </div>
          </div>
          <span class="amount" :class="e.kind"
            >{{ e.kind === 'income' ? '+' : '−' }}{{ money(e.amount_cents) }}</span
          >
        </li>
      </ul>
      <p v-else class="empty">Nenhum lançamento neste mês.</p>
    </section>
  </template>
</template>

<style scoped>
.head {
  text-align: center;
  margin-bottom: 1rem;
}
.kicker {
  font-family: var(--font-head);
  font-weight: 700;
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
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
}
.nav:disabled {
  opacity: 0.3;
}
.month-pills {
  display: flex;
  gap: 0.35rem;
  justify-content: center;
  flex-wrap: wrap;
  margin-top: 0.5rem;
}
.month-pills a {
  text-decoration: none;
}
.totals {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
}
.total {
  padding: 0.8rem;
  display: flex;
  flex-direction: column;
}
.total span {
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--muted);
}
.total strong {
  font-family: var(--font-head);
  font-size: 1.35rem;
}
.total.in strong {
  color: var(--green);
}
.total.out strong {
  color: var(--pink);
}
.total.bal {
  grid-column: 1 / -1;
  background: var(--green);
  color: #fff;
}
.total.bal span {
  color: rgba(255, 255, 255, 0.85);
}
.total.bal.neg {
  background: var(--pink);
}
@media (min-width: 640px) {
  .totals {
    grid-template-columns: repeat(3, 1fr);
  }
  .total.bal {
    grid-column: auto;
  }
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
  background: linear-gradient(135deg, #fff, #fde3ea);
}
.pet-stats {
  display: flex;
  gap: 1.5rem;
  margin: 0.25rem 0 0.5rem;
}
.pet-stats strong {
  font-family: var(--font-head);
  font-size: 2rem;
  color: var(--pink);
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
  background: #fff;
  border-radius: 999px;
  padding: 0.1rem 0.6rem;
  font-weight: 700;
  text-decoration: none;
  border: 1px solid var(--line);
}
.entries {
  list-style: none;
  margin: 0;
  padding: 0.3rem 0.9rem;
}
.entries li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  padding: 0.6rem 0;
  border-bottom: 1px dashed var(--line);
}
.entries li:last-child {
  border: none;
}
.meta {
  font-size: 0.82rem;
}
.meta a {
  text-decoration: none;
}
.amount {
  font-weight: 800;
  white-space: nowrap;
}
.amount.income {
  color: var(--green);
}
</style>
