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
const notice = ref('')
// The PNG is prepared ahead of time: navigator.share() must run right after the tap
// (iOS Safari rejects it if we await canvas.toBlob() first).
let cardFile: File | null = null

const canShareFiles = ref(false)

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
  cardFile = new File([await canvasToBlob(canvas.value)], fileName(), { type: 'image/png' })
  canShareFiles.value = !!navigator.canShare?.({ files: [cardFile] })
  ready.value = true
})

const fileName = () => `adote-${props.slug}.png`
const pageUrl = () => `${location.origin}/animais/${props.slug}`
const caption = () => `Adote ${dog.value?.name}! 🐾 ${pageUrl()}`

function download() {
  if (!cardFile) return
  const url = URL.createObjectURL(cardFile)
  const a = document.createElement('a')
  a.href = url
  a.download = fileName()
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function flash(msg: string) {
  notice.value = msg
  setTimeout(() => (notice.value = ''), 4000)
}

function onShareError(e: unknown) {
  if ((e as DOMException)?.name === 'AbortError') return // user closed the sheet
  flash('Não foi possível abrir o compartilhamento. Use "Baixar PNG".')
}

// Synchronous up to navigator.share() so the tap still counts as user activation.
function share() {
  if (!cardFile || !dog.value) return
  const title = `Adote ${dog.value.name}`

  if (canShareFiles.value) {
    // Image only: with text attached, apps like WhatsApp/Instagram on iOS drop the image.
    // The caption (with the link) goes to the clipboard so it can be pasted.
    navigator.clipboard?.writeText(caption()).catch(() => undefined)
    navigator.share({ files: [cardFile], title }).catch(onShareError)
    return
  }
  if (typeof navigator.share === 'function') {
    // Browser can share, but not files: share the dog's page link instead.
    navigator.share({ title, text: caption(), url: pageUrl() }).catch(onShareError)
    return
  }
  flash(
    window.isSecureContext
      ? 'Este navegador não tem menu de compartilhar. Use "Baixar PNG".'
      : 'O menu de compartilhar só funciona em HTTPS. Use "Baixar PNG" ou abra o site via https.',
  )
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
  <p v-if="ready && canShareFiles" class="muted hint">
    Ao compartilhar, a legenda com o link é copiada: é só colar.
  </p>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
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
.hint {
  text-align: center;
  font-size: 0.85rem;
  margin: 0.6rem auto 0;
  max-width: 480px;
}
.notice {
  max-width: 480px;
  margin: 0.75rem auto 0;
  padding: 0.6rem 0.9rem;
  border-radius: 12px;
  background: #fde3ea;
  color: var(--brown);
  font-weight: 700;
  text-align: center;
}
</style>
