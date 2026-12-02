<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { canvasToBlob, renderAdoptionCard } from '@/lib/shareCard'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { Dog } from '@/types/models'

const props = defineProps<{ slug: string }>()
const settingsStore = useSettingsStore()

const canvas = ref<HTMLCanvasElement | null>(null)
const dog = ref<Dog | null>(null)
const ready = ref(false)
const error = ref('')

onMounted(async () => {
  dog.value = await api.getDog(props.slug)
  await settingsStore.ensure()
  if (!dog.value || !canvas.value || !settingsStore.settings) {
    error.value = 'Não foi possível gerar o card.'
    return
  }
  if (dog.value.status !== 'available') {
    error.value = `${dog.value.name} não está disponível para adoção.`
    return
  }
  await renderAdoptionCard(canvas.value, dog.value, settingsStore.settings)
  ready.value = true
})

const fileName = () => `adote-${props.slug}.png`

async function download() {
  if (!canvas.value) return
  const blob = await canvasToBlob(canvas.value)
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = fileName()
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function share() {
  if (!canvas.value || !dog.value) return
  const file = new File([await canvasToBlob(canvas.value)], fileName(), { type: 'image/png' })
  const data: ShareData = {
    files: [file],
    title: `Adote ${dog.value.name}`,
    text: `Adote ${dog.value.name}! ${location.origin}/animais/${dog.value.slug}`,
  }
  if (navigator.canShare?.(data)) {
    try {
      await navigator.share(data)
    } catch {
      /* cancelled */
    }
  } else {
    await download()
  }
}
</script>

<template>
  <RouterLink :to="{ name: 'dog', params: { slug } }" class="back">← Voltar</RouterLink>
  <h1>Card de <span class="script">adoção</span></h1>
  <p class="muted">Pronto para postar no Instagram (1080×1350) ou mandar no WhatsApp.</p>

  <p v-if="error" class="empty">{{ error }}</p>
  <div v-show="!error" class="frame card" :class="{ ready }">
    <canvas ref="canvas" aria-label="Prévia do card de adoção"></canvas>
    <p v-if="!ready && !error" class="loading">Desenhando…</p>
  </div>

  <div v-if="!error" class="actions">
    <button class="btn orange" :disabled="!ready" @click="share">📤 Compartilhar</button>
    <button class="btn ghost" :disabled="!ready" @click="download">⬇️ Baixar PNG</button>
  </div>
</template>

<style scoped>
.back {
  display: inline-block;
  margin-bottom: 0.75rem;
  font-weight: 700;
  text-decoration: none;
}
.frame {
  position: relative;
  max-width: 480px;
  margin: 1rem auto;
  padding: 8px;
  aspect-ratio: 1080 / 1350;
}
canvas {
  width: 100%;
  height: auto;
  display: block;
  border-radius: 12px;
  opacity: 0;
  transition: opacity 0.2s;
}
.ready canvas {
  opacity: 1;
}
.loading {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  margin: 0;
  color: var(--muted);
}
.actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
  max-width: 480px;
  margin: 0 auto;
}
</style>
