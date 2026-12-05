<script setup lang="ts">
import { PhPlus } from '@phosphor-icons/vue'
import type { RouteLocationRaw } from 'vue-router'

/** Floating "+" for admins on a public list, above the bottom bar. */
defineProps<{ to: RouteLocationRaw; label: string }>()
</script>

<template>
  <RouterLink :to="to" class="fab" :aria-label="label" :title="label">
    <PhPlus weight="bold" aria-hidden="true" />
  </RouterLink>
</template>

<style scoped>
.fab {
  position: fixed;
  right: 16px;
  bottom: calc(80px + env(safe-area-inset-bottom));
  z-index: 30;
  width: 56px;
  height: 56px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--green);
  color: #fff;
  font-size: 1.6rem;
  box-shadow: 0 6px 18px rgba(62, 42, 32, 0.28);
  text-decoration: none;
}
.fab:active {
  transform: scale(0.95);
}
@media (min-width: 760px) {
  .fab {
    right: 24px;
    bottom: 24px;
  }
}
</style>
