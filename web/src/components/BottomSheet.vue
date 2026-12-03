<script setup lang="ts">
import { PhArrowLeft } from '@phosphor-icons/vue'
import { ref, useId } from 'vue'
import { useOverlay } from '@/lib/overlay'
import { useUnsaved } from '@/lib/unsaved'

/** Slide-up form sheet (centered dialog on wide screens) with Cancel / Save. */
const props = withDefaults(
  defineProps<{ title: string; canSave: boolean; busy?: boolean; error?: string; submitLabel?: string }>(),
  { busy: false, error: '', submitLabel: 'Salvar' },
)
const emit = defineEmits<{ submit: []; close: [] }>()
const titleId = useId()
const back = ref<HTMLButtonElement | null>(null)
// An open sheet counts as unsaved work: an app update waits until it closes.
useUnsaved()
useOverlay(back)

function close() {
  if (!props.busy) emit('close')
}
</script>

<template>
  <Teleport to="body">
    <div class="backdrop" @click.self="close" @keydown.esc.stop.prevent="close">
      <div class="sheet">
        <form
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          @submit.prevent="canSave && !busy && emit('submit')"
        >
          <header class="sheet-header">
            <button ref="back" type="button" class="back-link" :disabled="busy" @click="close">
              <PhArrowLeft aria-hidden="true" />Voltar
            </button>
            <h2 :id="titleId">{{ title }}</h2>
          </header>
          <div class="sheet-content">
            <slot />
            <p v-if="error" class="error" role="alert">{{ error }}</p>
            <div class="actions">
              <button type="button" class="btn ghost" :disabled="busy" @click="close">Cancelar</button>
              <button type="submit" class="btn" :disabled="!canSave || busy">
                {{ busy ? 'Salvando…' : submitLabel }}
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  </Teleport>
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
  max-height: min(92dvh, calc(100dvh - env(safe-area-inset-top)));
  overflow-y: auto;
  overscroll-behavior: contain;
  background: var(--paper);
  border-radius: 24px 24px 0 0;
  animation: up 0.2s ease-out;
}
.sheet-header {
  position: sticky;
  top: 0;
  z-index: 1;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.3rem 1rem;
  background: var(--paper);
  border-bottom: 1px solid var(--line);
}
.sheet-header h2 {
  margin: 0;
}
.sheet-content {
  padding: 0.9rem 1rem calc(1rem + env(safe-area-inset-bottom));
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
.actions {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 0.6rem;
  margin-top: 1rem;
}
</style>
