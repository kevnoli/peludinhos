<script setup lang="ts">
import { PhReceipt } from '@phosphor-icons/vue'
import { ref } from 'vue'
import PhotoViewer from '@/components/PhotoViewer.vue'
import { dateShort, money } from '@/lib/format'
import { categoryLabel } from '@/lib/labels'
import type { Expense, Photo } from '@/types/models'

defineProps<{ expenses: Expense[]; hideAnimal?: boolean }>()
const viewing = ref<Photo | null>(null)
</script>

<template>
  <ul class="entries">
    <li v-for="expense in expenses" :key="expense.id">
      <div>
        <strong>{{ expense.description || categoryLabel[expense.category] }}</strong>
        <div class="meta muted">
          {{ dateShort(expense.spent_at) }} · {{ categoryLabel[expense.category] }}
          <template v-if="expense.animal && !hideAnimal">
            ·
            <RouterLink :to="{ name: 'animal', params: { slug: expense.animal.slug } }">
              {{ expense.animal.name }}
            </RouterLink>
          </template>
        </div>
        <button
          v-if="expense.receipt"
          type="button"
          class="text-action receipt"
          @click="viewing = expense.receipt"
        >
          <PhReceipt aria-hidden="true" /> Ver recibo
        </button>
      </div>
      <div class="actions">
        <strong>{{ money(expense.amount_cents) }}</strong>
        <slot :expense="expense" />
      </div>
    </li>
  </ul>
  <PhotoViewer
    v-if="viewing"
    :src="viewing.url"
    alt="Recibo do gasto"
    :document="viewing.is_pdf"
    filename="recibo.pdf"
    @close="viewing = null"
  />
</template>

<style scoped>
.entries {
  list-style: none;
  margin: 0;
  padding: 0 0.9rem;
}
.entries li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: start;
  gap: 0.75rem;
  padding: 0.65rem 0;
  border-bottom: 1px dashed var(--line);
}
.entries li:last-child {
  border: 0;
}
.entries li > div:first-child {
  overflow-wrap: anywhere;
}
.meta,
.receipt {
  font-size: 0.82rem;
}
.actions {
  display: grid;
  justify-items: end;
  gap: 0.25rem;
  white-space: nowrap;
}
</style>
