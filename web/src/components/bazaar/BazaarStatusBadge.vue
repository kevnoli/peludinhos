<script setup lang="ts">
import { bazaarStatusLabel } from '@/lib/bazaar'
import type { BazaarStatus } from '@/types/models'

defineProps<{ status: BazaarStatus }>()
const colors: Record<BazaarStatus, string> = { available: 'green', reserved: 'orange', sold: 'sold' }
</script>

<template>
  <span class="chip" :class="colors[status]">{{ bazaarStatusLabel[status] }}</span>
</template>

<style scoped>
.chip.sold {
  background: #ece7e3;
  color: var(--muted);
}
</style>
