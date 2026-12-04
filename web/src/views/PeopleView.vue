<script setup lang="ts">
import BackLink from '@/components/BackLink.vue'
import { PhPlus, PhWhatsappLogo } from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import PersonSheet from '@/components/PersonSheet.vue'
import { badgeLabel, isCpf, onlyDigits, uniqueBadges, waLink, whatsappDisplay } from '@/lib/people'
import { api } from '@/services/api'
import type { PersonListItem } from '@/types/models'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'

/** Pessoas (spec §5): one list for adopters and foster homes, roles derived. */
const router = useRouter()
const people = ref<PersonListItem[]>([])
const loading = ref(true)
const error = ref('')
const query = ref('')
const filter = ref<'all' | 'adopters' | 'fosters' | 'fostering'>('all')
const byCpf = ref<PersonListItem | null>(null)
const creating = ref(false)

api
  .listPeople()
  .then((list) => (people.value = list))
  .catch((e) => (error.value = (e as Error).message))
  .finally(() => (loading.value = false))

const filters = [
  { id: 'all', label: 'Todos' },
  { id: 'adopters', label: 'Adotantes' },
  { id: 'fosters', label: 'LTs' },
  { id: 'fostering', label: 'LT com animal agora' },
] as const

const fold = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

const shown = computed(() => {
  const q = fold(query.value.trim())
  const digits = onlyDigits(query.value)
  return people.value.filter((p) => {
    const kinds = p.badges.map((b) => b.kind)
    if (filter.value === 'adopters' && !kinds.some((k) => k === 'adopted' || k === 'adoption_returned'))
      return false
    if (filter.value === 'fosters' && !kinds.some((k) => k === 'foster_current' || k === 'foster_past'))
      return false
    if (filter.value === 'fostering' && !kinds.includes('foster_current')) return false
    if (!q) return true
    return fold(p.full_name).includes(q) || (digits.length >= 4 && p.whatsapp.includes(digits))
  })
})

// A full CPF is matched through its hash on the server, sent in the body (spec §5).
watch(query, async (q) => {
  byCpf.value = null
  const d = onlyDigits(q)
  if (!isCpf(d) || q.replace(/[\d.\-\s]/g, '')) return
  const p = await api.findPersonByCpf(d).catch(() => null)
  if (onlyDigits(query.value) === d) byCpf.value = p
})
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <div class="section-title">
    <h1>Pessoas</h1>
    <button class="btn small" @click="creating = true">
      <PhPlus weight="regular" aria-hidden="true" />Novo<span class="visually-hidden"> cadastro</span>
    </button>
  </div>
  <input v-model="query" type="search" placeholder="Buscar por nome, WhatsApp ou CPF" aria-label="Buscar" />
  <div class="choices filters" role="radiogroup" aria-label="Filtrar">
    <button
      v-for="f in filters"
      :key="f.id"
      type="button"
      role="radio"
      class="choice"
      :class="{ on: filter === f.id }"
      :aria-checked="filter === f.id"
      @click="filter = f.id"
    >
      {{ f.label }}
    </button>
  </div>

  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <ListSkeleton v-else-if="loading" :rows="6" />
  <template v-else>
    <RouterLink v-if="byCpf" :to="{ name: 'person', params: { id: byCpf.id } }" class="card cpf-hit">
      <strong>{{ byCpf.full_name }}</strong> <span class="muted small">CPF {{ byCpf.cpf_masked }}</span>
    </RouterLink>
    <ul v-if="shown.length" class="card list">
      <li v-for="p in shown" :key="p.id">
        <RouterLink :to="{ name: 'person', params: { id: p.id } }" class="who">
          <strong :class="{ muted: p.anonymized_at }">{{ p.full_name }}</strong>
          <span v-if="p.badges.length" class="badges">
            <span
              v-for="b in uniqueBadges(p.badges)"
              :key="`${b.kind}-${b.animal_id}`"
              class="chip"
              :class="{ green: b.kind === 'foster_current', orange: b.kind === 'adopted' }"
              >{{ badgeLabel(b) }}</span
            >
          </span>
        </RouterLink>
        <a
          v-if="p.whatsapp"
          :href="waLink(p.whatsapp)"
          target="_blank"
          rel="noopener"
          class="wa"
          :aria-label="`WhatsApp de ${p.full_name}: ${whatsappDisplay(p.whatsapp)}`"
          ><PhWhatsappLogo
        /></a>
      </li>
    </ul>
    <p v-else-if="!byCpf" class="empty">
      {{ people.length ? 'Ninguém encontrado.' : 'Nenhuma pessoa cadastrada ainda.' }}
    </p>
  </template>

  <PersonSheet
    v-if="creating"
    :people="people"
    @close="creating = false"
    @saved="(p) => router.push({ name: 'person', params: { id: p.id } })"
    @existing="(id) => router.push({ name: 'person', params: { id } })"
  />
</template>

<style scoped>
.section-title h1 {
  margin: 0;
}
.filters {
  margin: 0.6rem 0 1rem;
  flex-wrap: wrap;
}
.list {
  list-style: none;
  margin: 0;
  padding: 0.2rem 0.9rem;
}
.list li {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.who {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 0.3rem;
  text-decoration: none;
  color: inherit;
}
.badges {
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem;
}
.badges .chip {
  font-size: 0.75rem;
}
.wa {
  flex: none;
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  font-size: 1.5rem;
  color: var(--green);
}
.cpf-hit {
  display: block;
  padding: 0.75rem 0.9rem;
  margin-bottom: 0.75rem;
  text-decoration: none;
  color: inherit;
}
.small {
  font-size: 0.85rem;
}
</style>
