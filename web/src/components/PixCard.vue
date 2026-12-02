<script setup lang="ts">
import { ref } from 'vue'
import { useSettingsStore } from '@/stores/settings'

const store = useSettingsStore()
store.ensure()
const copied = ref(false)

async function copy() {
  if (!store.settings) return
  try {
    await navigator.clipboard.writeText(store.settings.pix_key)
    copied.value = true
    setTimeout(() => (copied.value = false), 2000)
  } catch {
    /* clipboard blocked */
  }
}
</script>

<template>
  <section class="pix card" v-if="store.settings">
    <div class="head">
      <span class="emoji" aria-hidden="true">💸</span>
      <div>
        <h3>Doe via <span class="script">Pix</span></h3>
        <p class="muted">Qualquer valor ajuda um peludinho!</p>
      </div>
    </div>
    <div class="key">
      <code>{{ store.settings.pix_key }}</code>
      <button class="btn small orange" @click="copy">{{ copied ? 'Copiado! ✓' : 'Copiar' }}</button>
    </div>
    <p class="muted holder">Favorecido: {{ store.settings.pix_holder }}</p>
  </section>
</template>

<style scoped>
.pix {
  padding: 1rem;
  background: linear-gradient(135deg, #fff, var(--cream));
  border: 2px dashed var(--orange);
}
.head {
  display: flex;
  gap: 0.75rem;
  align-items: center;
}
.head h3 {
  margin: 0;
}
.head p {
  margin: 0;
  font-size: 0.9rem;
}
.emoji {
  font-size: 2rem;
}
.key {
  margin-top: 0.75rem;
  display: flex;
  gap: 0.5rem;
  align-items: center;
  background: #fff;
  border-radius: 12px;
  padding: 0.4rem 0.4rem 0.4rem 0.8rem;
  border: 1px solid var(--line);
}
.key code {
  flex: 1;
  overflow-wrap: anywhere;
  font-size: 0.95rem;
  font-weight: 700;
}
.holder {
  margin: 0.4rem 0 0;
  font-size: 0.8rem;
}
</style>
