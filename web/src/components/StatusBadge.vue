<script setup lang="ts">
import { statusShort } from '@/lib/labels'
import type { AnimalStatus } from '@/types/models'

defineProps<{ status: AnimalStatus }>()

const colors: Record<AnimalStatus, string> = {
  rescued: 'orange',
  in_treatment: '',
  in_foster: 'brown',
  available: 'green',
  missing: 'missing',
  adopted: 'adopted',
  deceased: 'deceased',
}
</script>

<template>
  <span class="chip badge" :class="colors[status]">{{ statusShort[status] }}</span>
</template>

<style scoped>
.badge.adopted {
  background: #e6f0e3;
  color: var(--green);
  border: 1px solid var(--green);
}
.badge.missing {
  background: var(--alert);
  color: var(--brown);
  box-shadow: 0 0 0 2px var(--brown) inset;
}
.badge.deceased {
  background: #ece7e3;
  color: var(--muted);
}
</style>
