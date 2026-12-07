<script setup lang="ts">
import { ref, useId } from 'vue'
import { useOverlay } from '@/lib/overlay'
import { answer, pending } from '@/lib/confirm'

const titleId = useId()
const cancelButton = ref<HTMLButtonElement | null>(null)
// Focus starts on the safe choice.
useOverlay(cancelButton)
</script>

<template>
  <Teleport to="body">
    <div class="backdrop" @click.self="answer('cancel')" @keydown.esc.stop.prevent="answer('cancel')">
      <div v-if="pending" class="dialog" role="alertdialog" aria-modal="true" :aria-labelledby="titleId">
        <h2 :id="titleId">{{ pending.title }}</h2>
        <p v-if="pending.message">{{ pending.message }}</p>
        <!-- Three choices stack, the main one first; two sit side by side. -->
        <div v-if="pending.alternative" class="actions stack">
          <button type="button" class="btn" :class="{ danger: pending.danger }" @click="answer('confirm')">
            {{ pending.confirm }}
          </button>
          <button type="button" class="btn ghost" @click="answer('alternative')">
            {{ pending.alternative }}
          </button>
          <button ref="cancelButton" type="button" class="btn text" @click="answer('cancel')">
            {{ pending.cancel ?? 'Cancelar' }}
          </button>
        </div>
        <div v-else class="actions">
          <button ref="cancelButton" type="button" class="btn ghost" @click="answer('cancel')">
            {{ pending.cancel ?? 'Cancelar' }}
          </button>
          <button type="button" class="btn" :class="{ danger: pending.danger }" @click="answer('confirm')">
            {{ pending.confirm }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: 1rem;
  background: rgba(62, 42, 32, 0.45);
}
.dialog {
  width: 100%;
  max-width: 380px;
  padding: 1.2rem 1.1rem 1.1rem;
  background: var(--paper);
  border-radius: 24px;
  box-shadow: var(--shadow);
  text-align: center;
  animation: pop 0.15s ease-out;
}
h2 {
  margin: 0 0 0.4rem;
}
p {
  margin: 0;
  color: var(--muted);
}
.actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
  margin-top: 1.1rem;
}
.actions.stack {
  grid-template-columns: 1fr;
}
.btn.text {
  background: none;
  border-color: transparent;
  color: var(--muted);
}
@keyframes pop {
  from {
    transform: scale(0.95);
    opacity: 0;
  }
}
</style>
