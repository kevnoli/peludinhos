<script setup lang="ts">
import { PhArrowLeft } from '@phosphor-icons/vue'
import { onBeforeUnmount, onMounted } from 'vue'

/**
 * Full-screen photo with "Voltar". Private photos (`/api/admin/files/…`) open
 * here rather than as a link: an installed iPhone app has no back button.
 */
defineProps<{ src: string; alt: string }>()
const emit = defineEmits<{ close: [] }>()

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') emit('close')
}
onMounted(() => {
  document.addEventListener('keydown', onKey)
  document.body.style.overflow = 'hidden'
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', onKey)
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="viewer" role="dialog" aria-modal="true" :aria-label="alt" @click.self="emit('close')">
    <button class="btn back" type="button" @click="emit('close')">
      <PhArrowLeft aria-hidden="true" />Voltar
    </button>
    <img :src="src" :alt="alt" @click="emit('close')" />
  </div>
</template>

<style scoped>
.viewer {
  position: fixed;
  inset: 0;
  z-index: 70;
  background: rgba(30, 20, 15, 0.94);
  display: grid;
  place-items: center;
  padding: calc(64px + env(safe-area-inset-top)) 12px calc(12px + env(safe-area-inset-bottom));
}
.back {
  position: absolute;
  top: calc(12px + env(safe-area-inset-top));
  left: 12px;
}
img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 8px;
}
</style>
