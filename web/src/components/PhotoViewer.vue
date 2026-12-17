<script setup lang="ts">
import { PhArrowLeft } from '@phosphor-icons/vue'
import { defineAsyncComponent, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { useOverlay } from '@/lib/overlay'

const PdfPages = defineAsyncComponent(() => import('@/components/PdfPages.vue'))
// Browsers on Android have no PDF viewer of their own: an iframe stays empty.
const nativePdf = navigator.pdfViewerEnabled === true

const props = withDefaults(
  defineProps<{ src: string; alt: string; document?: boolean; filename?: string }>(),
  { filename: 'documento.pdf' },
)
const emit = defineEmits<{ close: [] }>()
const back = ref<HTMLButtonElement | null>(null)
const mediaUrl = ref(props.document ? '' : props.src)
const isPdf = ref(false)
const pdfFile = shallowRef<Blob | null>(null)
const loading = ref(!!props.document)
const error = ref('')
const request = new AbortController()
let blobUrl = ''

useOverlay(back)

async function loadDocument() {
  try {
    const response = await fetch(props.src, { cache: 'no-store', signal: request.signal })
    if (!response.ok) throw new Error('Não foi possível abrir o arquivo.')
    const file = await response.blob()
    if (request.signal.aborted) return
    isPdf.value = file.type === 'application/pdf'
    if (!isPdf.value && !file.type.startsWith('image/')) throw new Error('Formato do arquivo indisponível.')
    if (isPdf.value) pdfFile.value = file
    blobUrl = URL.createObjectURL(file)
    mediaUrl.value = blobUrl
  } catch (e) {
    if (!request.signal.aborted) error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
onMounted(() => {
  if (props.document) void loadDocument()
})
onBeforeUnmount(() => {
  request.abort()
  if (blobUrl) URL.revokeObjectURL(blobUrl)
})
</script>

<template>
  <Teleport to="body">
    <div
      class="viewer"
      role="dialog"
      aria-modal="true"
      :aria-label="alt"
      @keydown.esc.stop.prevent="emit('close')"
    >
      <header class="viewer-header">
        <button ref="back" class="back-link" type="button" @click="emit('close')">
          <PhArrowLeft aria-hidden="true" />Voltar
        </button>
        <a v-if="isPdf && mediaUrl" class="btn small ghost" :href="mediaUrl" :download="filename">
          Baixar PDF
        </a>
      </header>
      <div class="media">
        <p v-if="loading" role="status">Carregando…</p>
        <p v-else-if="error" role="alert">{{ error }}</p>
        <iframe v-else-if="isPdf && nativePdf" :src="mediaUrl" :title="alt"></iframe>
        <PdfPages
          v-else-if="isPdf && pdfFile"
          :file="pdfFile"
          :title="alt"
          @error="error = 'Não foi possível abrir o PDF. Use Baixar PDF.'"
        />
        <img
          v-else-if="mediaUrl"
          :src="mediaUrl"
          :alt="alt"
          @error="error = 'Não foi possível abrir a imagem.'"
        />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.viewer {
  position: fixed;
  inset: 0;
  z-index: 70;
  background: rgba(30, 20, 15, 0.94);
  color: var(--paper);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: 0.5rem;
  padding: env(safe-area-inset-top) max(12px, env(safe-area-inset-right))
    calc(12px + env(safe-area-inset-bottom)) max(12px, env(safe-area-inset-left));
}
.viewer-header {
  position: relative;
  z-index: 1;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.viewer-header :is(.back-link, .btn) {
  color: var(--paper);
}
.viewer-header .btn {
  border-color: var(--paper);
}
.media {
  display: grid;
  place-items: center;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}
img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
  border-radius: 8px;
}
iframe {
  width: 100%;
  height: 100%;
  border: 0;
  background: #fff;
}
</style>
