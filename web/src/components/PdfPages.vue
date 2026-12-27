<script setup lang="ts">
// Draws a PDF's pages on canvases with pdf.js, for browsers with no PDF viewer of
// their own (Chrome, Samsung Internet and Firefox on Android show an empty frame).
import type { PDFDocumentLoadingTask } from 'pdfjs-dist'
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps<{ file: Blob; title: string }>()
const emit = defineEmits<{ error: [] }>()
const pages = ref<HTMLDivElement | null>(null)
const loading = ref(true)
let task: PDFDocumentLoadingTask | null = null
let observer: IntersectionObserver | null = null
let stopped = false

// Pages are drawn sharper than the screen needs, so pinch zoom stays legible;
// and only while near the screen, so a long PDF doesn't fill the memory.
const MAX_SCALE = 3

// The pages near the screen: drawn, or being drawn until the signal aborts.
const near = new Map<Element, AbortController>()

function release(slot: Element) {
  near.get(slot)?.abort()
  near.delete(slot)
  const canvas = slot.querySelector('canvas')
  if (!canvas) return
  // Emptied, not just removed: the browser may take long to collect it.
  canvas.width = canvas.height = 0
  canvas.remove()
}

function failed() {
  if (!stopped) emit('error')
}

async function render() {
  const { GlobalWorkerOptions, getDocument } = await import('pdfjs-dist')
  if (!GlobalWorkerOptions.workerPort) {
    const { default: PdfWorker } = await import('pdfjs-dist/build/pdf.worker.min.mjs?worker')
    GlobalWorkerOptions.workerPort = new PdfWorker()
  }
  if (stopped) return
  task = getDocument({
    data: new Uint8Array(await props.file.arrayBuffer()),
    // Copied to /pdfjs/ by vite.config.ts: decoders for scanned pages and the
    // fonts a PDF may leave out.
    wasmUrl: '/pdfjs/wasm/',
    standardFontDataUrl: '/pdfjs/standard_fonts/',
  })
  const pdf = await task.promise
  const container = pages.value
  if (stopped || !container) return
  const outputScale = Math.min(Math.max(window.devicePixelRatio || 1, 1) * 1.5, MAX_SCALE)

  async function draw(slot: HTMLElement, signal: AbortSignal) {
    const page = await pdf.getPage(Number(slot.dataset.page))
    if (signal.aborted) return
    const viewport = page.getViewport({
      scale: (slot.clientWidth / page.getViewport({ scale: 1 }).width) * outputScale,
    })
    const canvas = document.createElement('canvas')
    canvas.width = Math.floor(viewport.width)
    canvas.height = Math.floor(viewport.height)
    const drawing = page.render({ canvas, viewport })
    const cancel = () => drawing.cancel()
    signal.addEventListener('abort', cancel)
    try {
      await drawing.promise
      if (!signal.aborted) slot.append(canvas)
    } catch (e) {
      if (!signal.aborted) throw e
    } finally {
      signal.removeEventListener('abort', cancel)
      if (signal.aborted) canvas.width = canvas.height = 0
      page.cleanup()
    }
  }

  observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        const slot = entry.target as HTMLElement
        if (!entry.isIntersecting) release(slot)
        else if (!near.has(slot)) {
          const job = new AbortController()
          near.set(slot, job)
          draw(slot, job.signal).catch(failed)
        }
      }
    },
    { root: container.parentElement, rootMargin: '100% 0px' },
  )
  for (let n = 1; n <= pdf.numPages; n++) {
    const { width: w, height: h } = (await pdf.getPage(n)).getViewport({ scale: 1 })
    if (stopped) return
    const slot = document.createElement('div')
    slot.dataset.page = String(n)
    slot.style.aspectRatio = `${w} / ${h}`
    slot.setAttribute('role', 'img')
    slot.setAttribute('aria-label', `${props.title}, página ${n} de ${pdf.numPages}`)
    container.append(slot)
    observer.observe(slot)
  }
  loading.value = false
}

onMounted(() => {
  render().catch(failed)
})
onBeforeUnmount(() => {
  stopped = true
  observer?.disconnect()
  for (const slot of near.keys()) release(slot)
  void task?.destroy()
})
</script>

<template>
  <div class="pdf">
    <p v-if="loading" role="status">Carregando…</p>
    <div ref="pages" class="pages"></div>
  </div>
</template>

<style scoped>
.pdf {
  width: 100%;
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
}
.pdf > p {
  text-align: center;
}
.pages {
  display: grid;
  gap: 8px;
}
.pages :deep([data-page]) {
  background: #fff;
  border-radius: 4px;
  overflow: hidden;
}
.pages :deep(canvas) {
  display: block;
  width: 100%;
  height: 100%;
}
</style>
