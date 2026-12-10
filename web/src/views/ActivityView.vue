<script setup lang="ts">
import { computed, ref } from 'vue'
import BackLink from '@/components/BackLink.vue'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'
import { activityFields, activityLabel, activityText, activityWho } from '@/lib/activity'
import { dateLong, TZ, toDay, todayISO } from '@/lib/format'
import { api } from '@/services/api'
import type { AdminAccount, AuditEntry, ID } from '@/types/models'

/** Atividade: the audit log, newest first (spec §7). Field names only, never values. */
const entries = ref<AuditEntry[] | null>(null)
const next = ref<string | null>(null)
const admins = ref<AdminAccount[]>([])
const who = ref<ID | null>(null)
/** Days in America/Bahia, both included; empty = no limit. Opens on the last 7 days, up to today. */
const since = ref(toDay(new Date(Date.now() - 7 * 86_400_000)))
const until = ref(todayISO())
const loading = ref(false)
const error = ref('')
// Only the latest request may fill the list: filters can change mid-load.
let request = 0

async function load(more = false) {
  const mine = ++request
  loading.value = true
  error.value = ''
  try {
    const page = await api.listActivity({
      before: more ? next.value : null,
      userId: who.value,
      since: since.value || null,
      until: until.value || null,
    })
    if (mine !== request) return
    entries.value = more ? [...(entries.value ?? []), ...page.items] : page.items
    next.value = page.next
  } catch (e) {
    if (mine === request) error.value = (e as Error).message
  } finally {
    if (mine === request) loading.value = false
  }
}

function reload() {
  entries.value = null
  next.value = null
  void load()
}

function clearDates() {
  since.value = until.value = ''
  reload()
}
load()
api.listAdmins().then(
  (a) => (admins.value = a),
  () => undefined,
)

function pick(id: ID | null) {
  if (who.value === id) return
  who.value = id
  reload()
}

const yesterday = () => toDay(new Date(Date.now() - 86_400_000))

function dayTitle(day: string): string {
  if (day === todayISO()) return 'Hoje'
  if (day === yesterday()) return 'Ontem'
  return dateLong(day)
}

const days = computed(() => {
  const groups: { day: string; items: AuditEntry[] }[] = []
  for (const e of entries.value ?? []) {
    const day = toDay(e.at)
    const last = groups.at(-1)
    if (last?.day === day) last.items.push(e)
    else groups.push({ day, items: [e] })
  }
  return groups
})

const time = (t: string) =>
  new Date(t).toLocaleTimeString('pt-BR', { timeZone: TZ, hour: '2-digit', minute: '2-digit' })
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <h1>Atividade</h1>

  <div v-if="admins.length > 1" class="chips" role="group" aria-label="Filtrar por admin">
    <button type="button" class="chip" :class="{ green: !who }" :aria-pressed="!who" @click="pick(null)">
      Todos
    </button>
    <button
      v-for="a in admins"
      :key="a.id"
      type="button"
      class="chip"
      :class="{ green: who === a.id }"
      :aria-pressed="who === a.id"
      @click="pick(a.id)"
    >
      {{ a.name }}
    </button>
  </div>

  <div class="dates" role="group" aria-label="Filtrar por data">
    <label class="field">
      <span>De</span>
      <input v-model="since" type="date" :max="until || todayISO()" @change="reload" />
    </label>
    <label class="field">
      <span>Até</span>
      <input v-model="until" type="date" :min="since || undefined" :max="todayISO()" @change="reload" />
    </label>
    <button v-if="since || until" type="button" class="btn small ghost clear" @click="clearDates">
      Limpar datas
    </button>
  </div>

  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <template v-for="g in days" :key="g.day">
    <h2 class="group">{{ dayTitle(g.day) }}</h2>
    <ul class="card list">
      <li v-for="e in g.items" :key="e.id">
        <div class="line">
          <span>
            <strong>{{ activityWho(e) }}</strong> {{ activityText(e) }}
            <template v-if="activityLabel(e)">
              <RouterLink v-if="e.animal_slug" :to="{ name: 'animal', params: { slug: e.animal_slug } }">{{
                activityLabel(e)
              }}</RouterLink>
              <em v-else>{{ activityLabel(e) }}</em>
            </template>
          </span>
          <time class="muted small" :datetime="e.at">{{ time(e.at) }}</time>
        </div>
        <div v-if="activityFields(e)" class="muted small">{{ activityFields(e) }}</div>
      </li>
    </ul>
  </template>

  <p v-if="entries && !entries.length" class="muted">
    {{ since || until || who ? 'Nada nesse filtro.' : 'Nada por aqui ainda.' }}
  </p>
  <ListSkeleton v-if="!entries && !error" :rows="6" />
  <button v-if="next" type="button" class="btn ghost block more" :disabled="loading" @click="load(true)">
    {{ loading ? 'Carregando…' : 'Carregar mais' }}
  </button>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
.chips {
  margin: 0.75rem 0 0;
}
.chip {
  border: none;
  cursor: pointer;
}
.dates {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.25rem 0.6rem;
  margin-top: 0.75rem;
}
.dates .field {
  min-width: 0;
  margin: 0;
}
.dates input {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
}
.dates .clear {
  grid-column: 1 / -1;
  justify-self: start;
}
.group {
  margin: 1.4rem 0 0.5rem;
  font-size: 0.8rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--green-dark);
}
.list {
  list-style: none;
  margin: 0;
  padding: 0.3rem 0.9rem;
}
.list li {
  padding: 0.55rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.line {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 0.75rem;
}
.line > span {
  min-width: 0;
  overflow-wrap: anywhere;
}
em {
  font-style: normal;
  font-weight: 600;
}
time {
  flex: none;
}
.more {
  margin-top: 1rem;
}
</style>
