<script setup lang="ts">
import { computed, ref } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import FundraiserCard from '@/components/FundraiserCard.vue'
import GroupLink from '@/components/GroupLink.vue'
import PixCard from '@/components/PixCard.vue'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { Dog, Fundraiser } from '@/types/models'

const auth = useAuthStore()
const items = ref<Fundraiser[]>([])
const dogs = ref<Map<string, Dog>>(new Map())
const tab = ref<Fundraiser['status']>('open')
const adding = ref(false)
const toast = ref('')

function load() {
  return Promise.all([api.listFundraisers(), api.listDogs()]).then(([f, d]) => {
    items.value = f
    dogs.value = new Map(d.map((x) => [x.id, x]))
  })
}
load()

async function onSaved() {
  adding.value = false
  tab.value = 'open'
  await load()
  toast.value = 'Pedido publicado! 🧡'
  setTimeout(() => (toast.value = ''), 2500)
}

const visible = computed(() => items.value.filter((f) => f.status === tab.value))
const openCount = computed(() => items.value.filter((f) => f.status === 'open').length)
</script>

<template>
  <h1>Como <span class="script">ajudar</span></h1>

  <PixCard open />

  <GroupLink class="group-card" />

  <div class="section-title requests-title">
    <h2>Pedidos de ajuda</h2>
    <button v-if="auth.isAdmin" class="btn small" @click="adding = true">+ Novo pedido</button>
  </div>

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

  <AddFundraiser v-if="adding" @close="adding = false" @saved="onSaved" />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.requests-title {
  margin-bottom: 0;
}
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
