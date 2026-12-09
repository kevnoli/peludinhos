<script setup lang="ts">
import { PhHeart, PhMagnifyingGlass } from '@phosphor-icons/vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminFab from '@/components/AdminFab.vue'
import AnimalCard from '@/components/AnimalCard.vue'
import GroupLink from '@/components/GroupLink.vue'
import { speciesIcon, speciesPlural, statusShort, statusOrder } from '@/lib/labels'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { Animal, AnimalStatus, Species } from '@/types/models'
import AnimalGridSkeleton from '@/components/skeletons/AnimalGridSkeleton.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const all = ref<Animal[]>([])
const loading = ref(true)
const error = ref('')
const q = ref('')

function load() {
  loading.value = !all.value.length
  error.value = ''
  api
    .listAnimals()
    .then((a) => (all.value = a))
    .catch((e: Error) => (error.value = e.message))
    .finally(() => (loading.value = false))
}
load()
// The session check may answer after the first load: an admin then gets the admin list.
watch(
  () => auth.isAdmin,
  (admin) => admin && load(),
)
// Back online: refresh (the list may be stale, or never loaded).
onMounted(() => window.addEventListener('online', load))
onBeforeUnmount(() => window.removeEventListener('online', load))

type Filter = AnimalStatus | 'all' | 'help'
const needsHelp = (a: Animal) => a.open_requests.length > 0

// Filters live in the URL (?status=available, ?status=help, ?species=cat) so filtered lists are shareable.
const selected = computed<Filter>(() => {
  const s = route.query.status as string | undefined
  return s && (s === 'help' || (statusOrder as string[]).includes(s)) ? (s as Filter) : 'all'
})
const species = computed<Species | null>(() => {
  const s = route.query.species
  return s === 'dog' || s === 'cat' ? s : null
})
function setQuery(patch: Record<string, string | undefined>) {
  const next = { ...route.query, ...patch }
  for (const k of Object.keys(next)) if (next[k] === undefined) delete next[k]
  router.replace({ query: next })
}
const select = (s: Filter) => setQuery({ status: s === 'all' ? undefined : s })
const selectSpecies = (s: Species | null) => setQuery({ species: s ?? undefined })

// The species filter only shows when there are both dogs and cats, so it adds no clutter otherwise.
const bothSpecies = computed(() => new Set(all.value.map((a) => a.species)).size > 1)
const ofSpecies = computed(() =>
  species.value && bothSpecies.value ? all.value.filter((a) => a.species === species.value) : all.value,
)

const counts = computed(() => {
  const list = ofSpecies.value
  const c: Record<string, number> = { all: list.length, help: list.filter(needsHelp).length }
  for (const a of list) c[a.status] = (c[a.status] ?? 0) + 1
  return c
})

const animals = computed(() => {
  let list = ofSpecies.value
  if (selected.value === 'help') list = list.filter(needsHelp)
  else if (selected.value !== 'all') list = list.filter((a) => a.status === selected.value)
  const term = searchable(q.value.trim())
  if (term) list = list.filter((a) => searchable(a.name).includes(term))
  return [...list].sort((a, b) => rank(a) - rank(b) || lastUpdate(b) - lastUpdate(a))
})

/** Lower case without accents, so "kaio cesar" finds "Kaio César". */
function searchable(text: string): string {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
}

// Default order: needs help → up for adoption → the other statuses (statusOrder);
// within a group, most recently updated first.
function rank(a: Animal): number {
  return needsHelp(a) ? -1 : statusOrder.indexOf(a.status)
}
function lastUpdate(a: Animal): number {
  return Date.parse(a.last_entry?.occurred_at ?? a.rescued_at)
}

watch([selected, species], () => window.scrollTo({ top: 0 }))
</script>

<template>
  <h1>Nossos <span class="script">peludinhos</span></h1>
  <AdminFab v-if="auth.isAdmin" :to="{ name: 'animal-new' }" label="Novo animal" />

  <GroupLink compact class="group-banner" />

  <div v-if="bothSpecies" class="species" role="tablist" aria-label="Filtrar por espécie">
    <button role="tab" :aria-selected="!species" :class="{ on: !species }" @click="selectSpecies(null)">
      Todos
    </button>
    <button
      v-for="s in ['dog', 'cat'] as const"
      :key="s"
      role="tab"
      :aria-selected="species === s"
      :class="{ on: species === s }"
      @click="selectSpecies(s)"
    >
      <component :is="speciesIcon[s]" aria-hidden="true" />{{ speciesPlural[s] }}
    </button>
  </div>

  <div v-if="loading" class="filters" aria-hidden="true">
    <span v-for="i in 3" :key="i" class="sk sk-pill"></span>
  </div>
  <div v-else class="filters" role="tablist" aria-label="Filtrar por status">
    <button
      role="tab"
      :aria-selected="selected === 'all'"
      :class="{ on: selected === 'all' }"
      @click="select('all')"
    >
      Todos <small>{{ counts.all ?? 0 }}</small>
    </button>
    <!-- Empty chips stay hidden, unless selected (e.g. after switching species). -->
    <button
      v-if="counts.help || selected === 'help'"
      role="tab"
      class="help"
      :aria-selected="selected === 'help'"
      :class="{ on: selected === 'help' }"
      @click="select('help')"
    >
      <PhHeart aria-hidden="true" /> Precisam de ajuda <small>{{ counts.help }}</small>
    </button>
    <template v-for="s in statusOrder" :key="s">
      <button
        v-if="counts[s] || selected === s"
        role="tab"
        :aria-selected="selected === s"
        :class="{ on: selected === s }"
        @click="select(s)"
      >
        {{ statusShort[s] }} <small>{{ counts[s] ?? 0 }}</small>
      </button>
    </template>
  </div>

  <label class="search">
    <span class="visually-hidden">Buscar por nome</span>
    <PhMagnifyingGlass class="search-icon" aria-hidden="true" />
    <input v-model="q" type="search" placeholder="Buscar por nome…" />
  </label>

  <AnimalGridSkeleton v-if="loading" />
  <p v-else-if="error" class="empty">{{ error }}</p>
  <div v-else-if="animals.length" class="grid">
    <AnimalCard v-for="a in animals" :key="a.id" :animal="a" />
  </div>
  <p v-else class="empty">Nenhum peludinho encontrado.</p>
</template>

<style scoped>
.group-banner {
  margin-bottom: 1rem;
}
.species {
  display: inline-flex;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px;
  margin-bottom: 0.5rem;
}
.species button {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 36px;
  padding: 0 0.85rem;
  font: 600 0.9rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.species button.on {
  background: var(--green);
  color: #fff;
}
.filters {
  display: flex;
  gap: 0.4rem;
  overflow-x: auto;
  padding: 0.25rem 16px 0.6rem;
  margin: 0 -16px;
  scrollbar-width: none;
}
.filters::-webkit-scrollbar {
  display: none;
}
.filters button {
  flex: none;
  border: 2px solid var(--green);
  background: #fff;
  color: var(--green);
  border-radius: 999px;
  padding: 0.35rem 0.85rem;
  min-height: 40px;
  font: 600 0.9rem var(--font-head);
  cursor: pointer;
}
.filters button small {
  opacity: 0.7;
  margin-left: 0.15rem;
}
.filters button.on {
  background: var(--green);
  color: #fff;
}
.filters button.help {
  border-color: var(--coral-strong);
  color: var(--coral-strong);
}
.filters button.help.on {
  background: var(--coral-strong);
  color: #fff;
}
.search {
  display: block;
  position: relative;
  margin: 0.3rem 0 1rem;
}
.search-icon {
  position: absolute;
  left: 0.8rem;
  top: 50%;
  transform: translateY(-50%);
  font-size: 1.15rem;
  color: var(--muted);
  pointer-events: none;
}
.search input {
  padding-left: 2.4rem;
}
.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}
@media (min-width: 640px) {
  .grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
  }
}
@media (min-width: 900px) {
  .grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
</style>
