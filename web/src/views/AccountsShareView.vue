<script setup lang="ts">
import { PhDownloadSimple, PhFilePdf, PhShareNetwork } from '@phosphor-icons/vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import { FORMATS, canvasToBlob, type CardFormat } from '@/lib/cards'
import { renderAccountsCard } from '@/lib/cards/accounts'
import { monthYear } from '@/lib/format'
import { api } from '@/services/api'
import type { MonthlyReport } from '@/types/models'

/** The month's accounts for the group: a summary image and the full PDF. */
const props = defineProps<{ month: string }>()
const route = useRoute()
const router = useRouter()

const format = computed<CardFormat>(() => (route.query.s === 'story' ? 'story' : 'feed'))
const formats = Object.entries(FORMATS).map(([id, f]) => ({ id: id as CardFormat, label: f.label }))

const report = ref<MonthlyReport | null>(null)
const loaded = ref(false)
const ready = ref(false)
const rendering = ref(false)
const notice = ref('')
const canvas = ref<HTMLCanvasElement | null>(null)
// Prepared ahead: navigator.share() must run right after the tap (iOS Safari).
let image: File | null = null
let pdf: File | null = null
const pdfReady = ref(false)
const canShareImage = ref(false)
const canSharePdf = ref(false)
// Desktop Linux and Firefox have no share menu: only Baixar shows there.
const canShare = typeof navigator.share === 'function'

const pageUrl = `${location.origin}/prestacao-de-contas/${props.month}`
const title = computed(() => `Prestação de contas · ${monthYear(props.month)}`)
const caption = computed(() => `Prestação de contas dos Peludinhos, ${monthYear(props.month)}: ${pageUrl}`)

onMounted(async () => {
  loadPdf()
  try {
    report.value = await api.monthlyReport(props.month)
  } catch (e) {
    notice.value = (e as Error).message
  }
  loaded.value = true
  await nextTick()
  redraw()
})

async function loadPdf() {
  try {
    const response = await fetch(`/api/admin/reports/${encodeURIComponent(props.month)}/pdf`)
    if (!response.ok) throw new Error()
    pdf = new File([await response.blob()], `prestacao-de-contas-${props.month}.pdf`, {
      type: 'application/pdf',
    })
    canSharePdf.value = !!navigator.canShare?.({ files: [pdf] })
    pdfReady.value = true
  } catch {
    notice.value = 'Não foi possível gerar o PDF. Tente recarregar a página.'
  }
}

// One render at a time; taps meanwhile collapse into one follow-up render.
let running = false
let again = false
async function redraw() {
  if (running) {
    again = true
    return
  }
  running = true
  rendering.value = true
  try {
    do {
      again = false
      await renderOnce()
    } while (again)
  } catch (e) {
    notice.value = (e as Error).message
  } finally {
    running = false
    rendering.value = false
  }
}

async function renderOnce() {
  if (!report.value || !canvas.value) return
  const s = format.value
  const off = document.createElement('canvas')
  await renderAccountsCard(off, { report: report.value, site: location.host }, { format: s })
  if (!canvas.value) return
  canvas.value.width = off.width
  canvas.value.height = off.height
  canvas.value.getContext('2d')!.drawImage(off, 0, 0)
  ready.value = true
  if (again) return
  image = new File([await canvasToBlob(off)], `prestacao-de-contas-${props.month}-${s}.png`, {
    type: 'image/png',
  })
  canShareImage.value = !!navigator.canShare?.({ files: [image] })
}

watch(format, redraw, { flush: 'post' })

function download(file: File | null) {
  if (!file) return
  const url = URL.createObjectURL(file)
  const a = document.createElement('a')
  a.href = url
  a.download = file.name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function onShareError(e: unknown) {
  if ((e as DOMException)?.name === 'AbortError') return
  notice.value = 'Não foi possível abrir o compartilhamento. Use o botão Baixar.'
}

// Synchronous up to navigator.share() so the tap still counts as user activation.
function share(file: File | null, canShareFile: boolean) {
  if (!file) return
  if (canShareFile) {
    // The file only (WhatsApp on iOS drops it when text goes along); the caption goes to the clipboard.
    navigator.clipboard?.writeText(caption.value).catch(() => undefined)
    navigator.share({ files: [file], title: title.value }).catch(onShareError)
  } else {
    navigator.share({ title: title.value, text: caption.value, url: pageUrl }).catch(onShareError)
  }
}
</script>

<template>
  <BackLink :to="{ name: 'finances', params: { month } }" />
  <h1>Compartilhar <span class="script">contas</span></h1>
  <p class="muted sub">{{ monthYear(month) }}</p>

  <p v-if="loaded && !report && !notice" class="empty">Não encontramos esse mês.</p>

  <template v-if="report">
    <div class="seg" role="radiogroup" aria-label="Formato">
      <button
        v-for="f in formats"
        :key="f.id"
        role="radio"
        :aria-checked="format === f.id"
        :class="{ on: format === f.id }"
        @click="router.replace({ query: { ...route.query, s: f.id } })"
      >
        {{ f.label }}
      </button>
    </div>
    <div
      class="frame card"
      :class="{ story: format === 'story' }"
      :style="{ aspectRatio: `1080 / ${FORMATS[format].h}` }"
    >
      <canvas ref="canvas" aria-label="Prévia da imagem"></canvas>
      <p v-if="!ready" class="loading">Desenhando…</p>
    </div>
    <div class="actions">
      <button
        v-if="canShare"
        class="btn orange"
        :disabled="!ready || rendering"
        @click="share(image, canShareImage)"
      >
        <PhShareNetwork aria-hidden="true" />Compartilhar
      </button>
      <button
        class="btn"
        :class="canShare ? 'ghost' : 'orange'"
        :disabled="!ready || rendering"
        @click="download(image)"
      >
        <PhDownloadSimple aria-hidden="true" />Baixar PNG
      </button>
    </div>

    <section class="pdf card">
      <h2><PhFilePdf aria-hidden="true" />Relatório completo em PDF</h2>
      <p class="muted">Todos os gastos do mês, um a um, em folhas A4.</p>
      <div class="actions">
        <button v-if="canShare" class="btn" :disabled="!pdfReady" @click="share(pdf, canSharePdf)">
          <PhShareNetwork aria-hidden="true" />Compartilhar
        </button>
        <button class="btn" :class="{ ghost: canShare }" :disabled="!pdfReady" @click="download(pdf)">
          <PhDownloadSimple aria-hidden="true" />Baixar PDF
        </button>
      </div>
    </section>
    <p v-if="ready && (canShareImage || canSharePdf)" class="muted hint">
      Ao compartilhar, a legenda com o link é copiada: é só colar.
    </p>
  </template>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
</template>

<style scoped>
.sub {
  margin: -0.5rem 0 1rem;
}
.seg {
  display: flex;
  max-width: 480px;
  margin: 0 auto;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 4px;
}
.seg button {
  flex: 1;
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 40px;
  font: 600 0.95rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.seg button.on {
  background: var(--green);
  color: #fff;
}
.frame {
  position: relative;
  max-width: 480px;
  margin: 1rem auto;
  padding: 8px;
}
.frame.story {
  max-width: 360px;
}
canvas {
  display: block;
  width: 100%;
  height: auto;
  border-radius: 12px;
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
.pdf {
  max-width: 480px;
  margin: 1.5rem auto 0;
  padding: 1rem;
}
.pdf h2 {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0;
  font-size: 1.15rem;
}
.pdf h2 svg {
  width: 1.4rem;
  height: 1.4rem;
  color: var(--green);
  flex: none;
}
.pdf p {
  margin: 0.25rem 0 0.8rem;
  font-size: 0.9rem;
}
.hint {
  text-align: center;
  font-size: 0.85rem;
  margin: 0.6rem auto 0;
}
.notice {
  max-width: 480px;
  margin: 0.75rem auto 0;
  padding: 0.6rem 0.9rem;
  border-radius: 12px;
  background: var(--peach);
  color: var(--brown);
  font-weight: 700;
  text-align: center;
}
</style>
