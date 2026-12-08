<script setup lang="ts">
import { ref, useId } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { askDiscard } from '@/lib/confirm'
import { useOverlay } from '@/lib/overlay'
import { useUnsaved } from '@/lib/unsaved'

/** Slide-up form sheet (centered dialog on wide screens). The title and the
 * Cancel / Save buttons stay put while the fields scroll between them. */
const props = withDefaults(
  defineProps<{
    title: string
    canSave: boolean
    busy?: boolean
    error?: string
    submitLabel?: string
    /** The submit deletes something (red, like the confirm dialog's Excluir). */
    danger?: boolean
    /** Unsaved work that isn't typed in a field (e.g. tapped buttons). */
    dirty?: boolean
  }>(),
  { busy: false, error: '', submitLabel: 'Salvar', danger: false, dirty: false },
)
const emit = defineEmits<{ submit: []; close: [] }>()
const titleId = useId()
const heading = ref<HTMLHeadingElement | null>(null)
// An open sheet counts as unsaved work: an app update waits until it closes.
useUnsaved()
useOverlay(heading)

// Any input or change inside the form counts as an edit worth asking about.
const touched = ref(false)

// Browser Back with a draft in the sheet asks first, like Cancelar. (While
// saving, the page that opened the sheet may navigate on purpose.)
onBeforeRouteLeave(() => ((touched.value || props.dirty) && !props.busy ? askDiscard() : true))

async function close() {
  if (props.busy) return
  if ((touched.value || props.dirty) && !(await askDiscard())) return
  emit('close')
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
          @input="touched = true"
          @change="touched = true"
        >
          <header class="sheet-header">
            <h2 :id="titleId" ref="heading" tabindex="-1">{{ title }}</h2>
          </header>
          <div class="sheet-content">
            <slot />
          </div>
          <footer class="sheet-footer">
            <p v-if="error" class="error" role="alert">{{ error }}</p>
            <div class="actions">
              <button type="button" class="btn ghost" :disabled="busy" @click="close">Cancelar</button>
              <button type="submit" class="btn" :class="{ danger }" :disabled="!canSave || busy">
                {{ busy ? 'Salvando…' : submitLabel }}
              </button>
            </div>
          </footer>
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
  display: flex;
  background: var(--paper);
  border-radius: 24px 24px 0 0;
  overflow: hidden;
  animation: up 0.2s ease-out;
}
.sheet form {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.sheet-header {
  padding: 0.9rem 1rem 0.7rem;
  border-bottom: 1px solid var(--line);
}
.sheet-header h2 {
  margin: 0;
  text-align: center;
  outline: none;
}
.sheet-content {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 0.9rem 1rem;
}
.sheet-footer {
  padding: 0.7rem 1rem calc(0.7rem + env(safe-area-inset-bottom));
  border-top: 1px solid var(--line);
}
.sheet-footer .error {
  margin: 0 0 0.6rem;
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
}
</style>
