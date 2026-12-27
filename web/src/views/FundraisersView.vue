<script setup lang="ts">
import { PhPlusRegular } from '@/lib/icons'
import { computed, ref, watch } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import FundraiserCard from '@/components/FundraiserCard.vue'
import GroupLink from '@/components/GroupLink.vue'
import PixCard from '@/components/PixCard.vue'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { Fundraiser } from '@/types/models'
import CardsSkeleton from '@/components/skeletons/CardsSkeleton.vue'

const auth = useAuthStore()
const items = ref<Fundraiser[]>([])
const error = ref('')
const loaded = ref(false)
const tab = ref<Fundraiser['status']>('open')
const adding = ref(false)
const { toast, flash } = useToast()

let loadSequence = 0
async function load() {
  const sequence = ++loadSequence
  try {
    const list = await api.listFundraisers()
    if (sequence !== loadSequence) return
    items.value = list
    error.value = ''
  } catch (e) {
    if (sequence === loadSequence) error.value = (e as Error).message
  } finally {
    if (sequence === loadSequence) loaded.value = true
  }
}
watch(
  () => auth.isAdmin,
  () => {
    items.value = []
    loaded.value = false
    void load()
  },
  { immediate: true },
)

async function onSaved() {
  adding.value = false
  tab.value = 'open'
  await load()
  flash('Pedido publicado!')
}

function onUpdated(fundraiser: Fundraiser, message: string) {
  items.value = items.value.map((item) => (item.id === fundraiser.id ? fundraiser : item))
  flash(message)
}

function onDeleted(fundraiser: Fundraiser) {
  items.value = items.value.filter((item) => item.id !== fundraiser.id)
  flash('Pedido excluído.')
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
    <button v-if="auth.isAdmin" class="btn small" @click="adding = true">
      <PhPlusRegular aria-hidden="true" />Novo<span class="visually-hidden"> pedido</span>
    </button>
  </div>

  <div class="tabs" role="tablist">
    <button role="tab" :aria-selected="tab === 'open'" :class="{ on: tab === 'open' }" @click="tab = 'open'">
      Abertos<template v-if="loaded"> ({{ openCount }})</template>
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
      @updated="onUpdated"
      @deleted="onDeleted"
    />
    <p v-if="error" class="empty">{{ error }}</p>
    <CardsSkeleton v-else-if="!loaded" />
    <p v-else-if="!visible.length" class="empty">Nada por aqui.</p>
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
