<script setup lang="ts">
import { PhDiceFive, PhDownloadSimple, PhShareNetwork } from '@/lib/icons'
import { newSeed } from '@/lib/cards'

defineProps<{ varies: boolean; seed?: number; rendering: boolean; ready: boolean; canShareFiles: boolean }>()
const emit = defineEmits<{ variation: [seed: number | undefined]; share: []; download: [] }>()
const canShare = typeof navigator.share === 'function'
</script>

<template>
  <div v-if="varies" class="variation">
    <button class="btn small ghost" :disabled="rendering" @click="emit('variation', newSeed())">
      <PhDiceFive aria-hidden="true" />Outra versão
    </button>
    <button v-if="seed" class="link" :disabled="rendering" @click="emit('variation', undefined)">
      Voltar ao padrão
    </button>
  </div>

  <div class="actions">
    <button v-if="canShare" class="btn orange" :disabled="!ready || rendering" @click="emit('share')">
      <PhShareNetwork aria-hidden="true" />Compartilhar
    </button>
    <button
      class="btn"
      :class="canShare ? 'ghost' : 'orange'"
      :disabled="!ready || rendering"
      @click="emit('download')"
    >
      <PhDownloadSimple aria-hidden="true" />Baixar PNG
    </button>
  </div>
  <p v-if="ready && canShareFiles" class="muted hint">
    Ao compartilhar, a legenda com o link é copiada: é só colar.
  </p>
</template>

<style scoped>
.variation {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.75rem;
  margin: -0.25rem auto 0.9rem;
}
.link {
  background: none;
  border: none;
  color: var(--muted);
  font: 600 0.85rem var(--font-body);
  text-decoration: underline;
  cursor: pointer;
}
.actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
  max-width: 480px;
  margin: 0 auto;
}
.hint {
  text-align: center;
  font-size: 0.85rem;
  margin: 0.6rem auto 0;
  max-width: 480px;
}
</style>
