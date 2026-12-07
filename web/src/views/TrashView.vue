<script setup lang="ts">
import { PhArrowCounterClockwise } from '@phosphor-icons/vue'
import { ref } from 'vue'
import BackLink from '@/components/BackLink.vue'
import { dateShort } from '@/lib/format'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import type { TrashItem } from '@/types/models'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'

const items = ref<TrashItem[] | null>(null)
const error = ref('')
const { toast, flash } = useToast()
const kind: Record<TrashItem['entity'], string> = {
  animal: 'Animal',
  bazaar: 'Item do bazar',
  fundraiser: 'Pedido de ajuda',
  photo: 'Foto',
  timeline: 'Registro',
  expense: 'Gasto',
}

async function load() {
  try {
    items.value = await api.listTrash()
  } catch (e) {
    error.value = (e as Error).message
  }
}
load()

async function restore(item: TrashItem) {
  error.value = ''
  try {
    await api.restore(item)
    flash('Restaurado!')
  } catch (e) {
    error.value = (e as Error).message
  }
  await load()
}
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <h1>Lixeira</h1>
  <p class="muted">Excluídos nos últimos 30 dias. Depois disso, somem de vez.</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <ul v-if="items?.length" class="card list">
    <li v-for="t in items" :key="`${t.entity}-${t.id}`">
      <div>
        <strong>{{ t.label }}</strong>
        <div class="muted small">{{ kind[t.entity] }} · excluído em {{ dateShort(t.deleted_at) }}</div>
      </div>
      <button class="btn small ghost" @click="restore(t)">
        <PhArrowCounterClockwise aria-hidden="true" />Restaurar
      </button>
    </li>
  </ul>
  <p v-else-if="items" class="muted">A lixeira está vazia.</p>
  <ListSkeleton v-else-if="!error" :rows="3" />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
.list {
  list-style: none;
  margin: 0;
  padding: 0.3rem 0.9rem;
}
.list li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  padding: 0.6rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
</style>
