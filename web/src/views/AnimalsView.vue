<script setup lang="ts">
import { PhHeart, PhMagnifyingGlass } from '@/lib/icons'
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AdminFab from '@/components/AdminFab.vue'
import AnimalCard from '@/components/AnimalCard.vue'
import GroupLink from '@/components/GroupLink.vue'
import { speciesIcon, speciesPlural, statusShort, statusOrder } from '@/lib/labels'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { takeInitialAnimals } from '@/services/initialAnimals'
import { keptAnimals } from '@/services/keptAnimals'
import {
  bySpecies,
  hasBothSpecies,
  needsHelp,
  orderedAnimals,
  speciesFilter,
  statusFilter,
  type Filter,
} from '@/lib/animalList'
import type { Animal, ID, Species } from '@/types/models'
import AnimalGridSkeleton from '@/components/skeletons/AnimalGridSkeleton.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const all = shallowRef<Animal[]>(keptAnimals(auth.isAdmin) ?? [])
const loading = ref(!all.value.length)
const error = ref('')
const q = ref('')

// A refresh doesn't move the cards being read: they keep their places until the
// next visit or filter change, and new animals go last.
const places = shallowRef(new Map<ID, number>())
function place() {
  places.value = new Map(orderedAnimals(all.value, 'all').map((a, i) => [a.id, i]))
}
place()

let request = 0
async function load(initial?: Promise<Animal[]>) {
  // The admin list can arrive before the initial public request finishes.
  const id = ++request
  loading.value = !all.value.length
  error.value = ''
  try {
    const list = await (initial ?? api.listAnimals())
    if (id !== request) return
    const first = !all.value.length
    all.value = list
    if (first) place()
  } catch (e) {
    if (id === request) error.value = (e as Error).message
  } finally {
    if (id === request) loading.value = false
  }
}
const initial = takeInitialAnimals()
void load(auth.isAdmin ? undefined : initial)
// The session check may answer after the first load: an admin then gets the admin list.
// A session that ends takes its list with it.
watch(
  () => auth.isAdmin,
  (admin) => {
    if (!admin) all.value = []
    void load()
  },
)
// Back online: refresh (the list may be stale, or never loaded).
const refresh = () => load()
onMounted(() => window.addEventListener('online', refresh))
onBeforeUnmount(() => window.removeEventListener('online', refresh))

const selected = computed(() => statusFilter(route.query.status))
const species = computed(() => speciesFilter(route.query.species))
function setQuery(patch: Record<string, string | undefined>) {
  const next = { ...route.query, ...patch }
  for (const k of Object.keys(next)) if (next[k] === undefined) delete next[k]
  router.replace({ query: next })
}
const select = (s: Filter) => setQuery({ status: s === 'all' ? undefined : s })
const selectSpecies = (s: Species | null) => setQuery({ species: s ?? undefined })

// The species filter only shows when there are both dogs and cats, so it adds no clutter otherwise.
const bothSpecies = computed(() => hasBothSpecies(all.value))
const ofSpecies = computed(() => bySpecies(all.value, species.value))

const counts = computed(() => {
  const list = ofSpecies.value
  const c: Record<string, number> = { all: list.length, help: list.filter(needsHelp).length }
  for (const a of list) c[a.status] = (c[a.status] ?? 0) + 1
  return c
})

const animals = computed(() => {
  const placeOf = (a: Animal) => places.value.get(a.id) ?? places.value.size
  const list = orderedAnimals(ofSpecies.value, selected.value).sort((a, b) => placeOf(a) - placeOf(b))
  const term = searchable(q.value.trim())
  return term ? list.filter((a) => searchable(a.name).includes(term)) : list
})

/** Lower case without accents, so "kaio cesar" finds "Kaio César". */
function searchable(text: string): string {
  return text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
}

watch([selected, species], () => {
  if (route.name !== 'animals') return // Leaving the page also drops the query.
  place()
  window.scrollTo({ top: 0 })
})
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
  <p v-else-if="error && !all.length" class="empty">{{ error }}</p>
  <div v-else-if="animals.length" class="card-grid">
    <AnimalCard v-for="(a, i) in animals" :key="a.id" :animal="a" :priority="i < 2" />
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
</style>
