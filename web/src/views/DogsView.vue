<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import DogCard from '@/components/DogCard.vue'
import GroupLink from '@/components/GroupLink.vue'
import { statusShort, statusOrder } from '@/lib/labels'
import { api } from '@/services/api'
import type { Dog, DogStatus } from '@/types/models'

const route = useRoute()
const router = useRouter()

const all = ref<Dog[]>([])
const loading = ref(true)
const q = ref('')

api.listDogs().then((d) => {
  all.value = d
  loading.value = false
})

type Filter = DogStatus | 'all' | 'help'
const needsHelp = (d: Dog) => (d.open_requests?.length ?? 0) > 0

// filter lives in the URL (?status=available, ?status=help) so filtered lists are shareable
const selected = computed<Filter>(() => {
  const s = route.query.status as string | undefined
  return s && (s === 'help' || (statusOrder as string[]).includes(s)) ? (s as Filter) : 'all'
})
function select(s: Filter) {
  router.replace({ query: s === 'all' ? {} : { status: s } })
}

const counts = computed(() => {
  const c: Record<string, number> = { all: all.value.length, help: all.value.filter(needsHelp).length }
  for (const d of all.value) c[d.status] = (c[d.status] ?? 0) + 1
  return c
})

const dogs = computed(() => {
  let list = all.value
  if (selected.value === 'help') list = list.filter(needsHelp)
  else if (selected.value !== 'all') list = list.filter((d) => d.status === selected.value)
  const term = q.value.trim().toLowerCase()
  if (term) list = list.filter((d) => d.name.toLowerCase().includes(term))
  return [...list].sort((a, b) => rank(a) - rank(b) || lastUpdate(b).localeCompare(lastUpdate(a)))
})

// Default order: needs help → up for adoption → the other statuses (statusOrder);
// within a group, most recently updated first.
function rank(d: Dog): number {
  return needsHelp(d) ? -1 : statusOrder.indexOf(d.status)
}
function lastUpdate(d: Dog): string {
  return d.last_entry?.date ?? d.rescued_on
}

watch(selected, () => window.scrollTo({ top: 0 }))
</script>

<template>
  <section class="hero">
    <h1>Nossos <span class="script">peludinhos</span></h1>
    <p class="muted">Acompanhe cada resgate: tratamento, lar temporário e adoção.</p>
  </section>

  <GroupLink compact class="group-banner" />

  <div class="filters" role="tablist" aria-label="Filtrar por status">
    <button
      role="tab"
      :aria-selected="selected === 'all'"
      :class="{ on: selected === 'all' }"
      @click="select('all')"
    >
      Todos <small>{{ counts.all ?? 0 }}</small>
    </button>
    <button
      v-if="counts.help"
      role="tab"
      class="help"
      :aria-selected="selected === 'help'"
      :class="{ on: selected === 'help' }"
      @click="select('help')"
    >
      🧡 Precisam de ajuda <small>{{ counts.help }}</small>
    </button>
    <button
      v-for="s in statusOrder"
      :key="s"
      role="tab"
      :aria-selected="selected === s"
      :class="{ on: selected === s }"
      @click="select(s)"
    >
      {{ statusShort[s] }} <small>{{ counts[s] ?? 0 }}</small>
    </button>
  </div>

  <label class="search">
    <span class="visually-hidden">Buscar por nome</span>
    <input v-model="q" type="search" placeholder="🔍 Buscar por nome…" />
  </label>

  <p v-if="loading" class="empty">Carregando…</p>
  <div v-else-if="dogs.length" class="grid">
    <DogCard v-for="d in dogs" :key="d.id" :dog="d" />
  </div>
  <p v-else class="empty">Nenhum peludinho encontrado.</p>
</template>

<style scoped>
.group-banner {
  margin-bottom: 1rem;
}
.hero {
  margin: 0.5rem 0 1rem;
}
.hero h1 {
  font-size: 2rem;
}
.hero .script {
  font-size: 2.1rem;
}
.hero p {
  margin: 0;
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
  border-color: var(--pink);
  color: var(--pink);
}
.filters button.help.on {
  background: var(--pink);
  color: #fff;
}
.search {
  display: block;
  margin: 0.3rem 0 1rem;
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
