<script setup lang="ts">
import { onBeforeUnmount, onMounted, useId } from 'vue'
import { useUnsaved } from '@/lib/unsaved'

/** Slide-up form sheet (centered dialog on wide screens) with Cancel / Save. */
withDefaults(
  defineProps<{ title: string; canSave: boolean; busy?: boolean; error?: string; submitLabel?: string }>(),
  { busy: false, error: '', submitLabel: 'Salvar' },
)
const emit = defineEmits<{ submit: []; close: [] }>()
const titleId = useId()
// An open sheet counts as unsaved work: an app update waits until it closes.
useUnsaved()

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
  <div class="backdrop" @click.self="emit('close')">
    <form
      class="sheet"
      role="dialog"
      aria-modal="true"
      :aria-labelledby="titleId"
      @submit.prevent="canSave && !busy && emit('submit')"
    >
      <div class="grab" aria-hidden="true"></div>
      <h2 :id="titleId">{{ title }}</h2>
      <slot />
      <p v-if="error" class="error">{{ error }}</p>
      <div class="actions">
        <button type="button" class="btn ghost" @click="emit('close')">Cancelar</button>
        <button type="submit" class="btn" :disabled="!canSave || busy">
          {{ busy ? 'Salvando…' : submitLabel }}
        </button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: rgba(62, 42, 32, 0.45);
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.sheet {
  width: 100%;
  max-width: 560px;
  max-height: 92vh;
  overflow-y: auto;
  overscroll-behavior: contain;
  background: var(--paper);
  border-radius: 24px 24px 0 0;
  padding: 0.75rem 1rem calc(1rem + env(safe-area-inset-bottom));
  animation: up 0.2s ease-out;
}
@media (min-width: 600px) {
  .backdrop {
    align-items: center;
  }
  .sheet {
    border-radius: 24px;
  }
}
@keyframes up {
  from {
    transform: translateY(40px);
    opacity: 0;
  }
}
.grab {
  width: 44px;
  height: 5px;
  border-radius: 3px;
  background: var(--line);
  margin: 0 auto 0.75rem;
}
.actions {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 0.6rem;
  margin-top: 1rem;
}
</style>
