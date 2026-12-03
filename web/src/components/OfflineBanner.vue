<script setup lang="ts">
import { PhWifiSlash } from '@phosphor-icons/vue'
import { onBeforeUnmount, onMounted, ref } from 'vue'

/** The app shell opens offline (service worker); this says why nothing loads. */
const offline = ref(!navigator.onLine)
const update = () => (offline.value = !navigator.onLine)
onMounted(() => {
  window.addEventListener('online', update)
  window.addEventListener('offline', update)
})
onBeforeUnmount(() => {
  window.removeEventListener('online', update)
  window.removeEventListener('offline', update)
})
</script>

<template>
  <div v-if="offline" class="offline" role="status"><PhWifiSlash aria-hidden="true" /> Sem conexão</div>
</template>

<style scoped>
.offline {
  position: sticky;
  top: 64px;
  z-index: 19;
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.4rem;
  padding: 0.35rem 1rem;
  background: var(--brown);
  color: #fff;
  font: 600 0.9rem var(--font-head);
}
</style>
