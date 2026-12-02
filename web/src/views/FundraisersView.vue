<script setup lang="ts">
import { computed, ref } from 'vue'
import FundraiserCard from '@/components/FundraiserCard.vue'
import GroupLink from '@/components/GroupLink.vue'
import PixCard from '@/components/PixCard.vue'
import { api } from '@/services/api'
import type { Dog, Fundraiser } from '@/types/models'

const items = ref<Fundraiser[]>([])
const dogs = ref<Map<string, Dog>>(new Map())
const tab = ref<Fundraiser['status']>('open')

Promise.all([api.listFundraisers(), api.listDogs()]).then(([f, d]) => {
  items.value = f
  dogs.value = new Map(d.map((x) => [x.id, x]))
})

const visible = computed(() => items.value.filter((f) => f.status === tab.value))
const openCount = computed(() => items.value.filter((f) => f.status === 'open').length)
</script>

<template>
  <h1>Como <span class="script">ajudar</span></h1>
  <p class="muted">Vaquinhas, caronas, lares temporários e ração. Toda ajuda conta!</p>

  <PixCard open />

  <GroupLink class="group-card" />

  <div class="tabs" role="tablist">
    <button role="tab" :aria-selected="tab === 'open'" :class="{ on: tab === 'open' }" @click="tab = 'open'">
      Abertos ({{ openCount }})
    </button>
    <button
      role="tab"
      :aria-selected="tab === 'closed'"
      :class="{ on: tab === 'closed' }"
      @click="tab = 'closed'"
    >
      Concluídos
    </button>
  </div>

  <div class="stack">
    <FundraiserCard
      v-for="f in visible"
      :key="f.id"
      :fundraiser="f"
      :dog="f.dog_id ? dogs.get(f.dog_id) : null"
    />
    <p v-if="!visible.length" class="empty">Nada por aqui.</p>
  </div>
</template>

<style scoped>
.group-card {
  margin-top: 1rem;
}
.tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: #fff;
  border-radius: 999px;
  padding: 4px;
  margin: 1.25rem 0 1rem;
  border: 1px solid var(--line);
}
.tabs button {
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 40px;
  font: 600 0.95rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.tabs button.on {
  background: var(--green);
  color: #fff;
}
.stack {
  display: grid;
  gap: 0.75rem;
}
@media (min-width: 760px) {
  .stack {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
