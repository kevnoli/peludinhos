<script setup lang="ts">
import { PhDiceFive, PhDownloadSimple, PhShareNetwork } from '@phosphor-icons/vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import { FORMATS, canvasToBlob, newSeed, type CardFormat } from '@/lib/cards'
import { renderRaffleCard } from '@/lib/cards/raffle'
import { money } from '@/lib/format'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { Fundraiser, Raffle } from '@/types/models'

/** The raffle flyer, drawn from the raffle as it is now (sold numbers, winners). */
const props = defineProps<{ id: string }>()
const settingsStore = useSettingsStore()
const route = useRoute()
const router = useRouter()

// ?s=story and ?v=<seed>, like the other image pages, so a version can be linked.
const format = computed<CardFormat>(() => (route.query.s === 'story' ? 'story' : 'feed'))
const formats = Object.entries(FORMATS).map(([id, f]) => ({ id: id as CardFormat, label: f.label }))
const seed = computed(() => {
  const v = Number(route.query.v)
  return Number.isInteger(v) && v > 0 ? v : undefined
})
function choose(patch: { s?: CardFormat; v?: number }) {
  router.replace({ query: { ...route.query, ...patch } })
}
const rendering = ref(false)

const fundraiser = ref<(Fundraiser & { raffle: Raffle }) | null>(null)
const loaded = ref(false)
const ready = ref(false)
const notice = ref('')
const canvas = ref<HTMLCanvasElement | null>(null)
// Prepared ahead: navigator.share() must run right after the tap (iOS Safari).
let file: File | null = null
const canShareFiles = ref(false)
// Desktop Linux and Firefox have no share menu: only Baixar shows there.
const canShare = typeof navigator.share === 'function'

const pageUrl = `${location.origin}/ajude`
const caption = computed(() => {
  const f = fundraiser.value
  return f
    ? `Rifa dos Peludinhos: ${f.title}. ${money(f.raffle.price_cents)} o número. Escolha os seus em ${pageUrl}`
    : ''
})

onMounted(async () => {
  try {
    const [list] = await Promise.all([api.listFundraisers(), settingsStore.ensure()])
    const found = list.find((f) => f.id === props.id)
    if (found?.raffle) fundraiser.value = { ...found, raffle: found.raffle }
  } catch (e) {
    notice.value = (e as Error).message
  }
  loaded.value = true
  await nextTick()
  redraw()
})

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
  const f = fundraiser.value
  const settings = settingsStore.settings
  if (!f || !settings || !canvas.value) return
  const s = format.value
  // Off-screen first, so a half-drawn card never shows.
  const off = document.createElement('canvas')
  await renderRaffleCard(
    off,
    { fundraiser: f, settings, site: pageUrl.replace(/^https?:\/\//, '') },
    { seed: seed.value, format: s },
  )
  if (!canvas.value) return
  canvas.value.width = off.width
  canvas.value.height = off.height
  canvas.value.getContext('2d')!.drawImage(off, 0, 0)
  ready.value = true
  if (again) return
  file = new File([await canvasToBlob(off)], `rifa-${f.id.slice(0, 8)}-${s}.png`, { type: 'image/png' })
  canShareFiles.value = !!navigator.canShare?.({ files: [file] })
}

watch([format, seed], redraw, { flush: 'post' })

function download() {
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
  notice.value = 'Não foi possível abrir o compartilhamento. Use "Baixar PNG".'
}

// Synchronous up to navigator.share() so the tap still counts as user activation.
function share() {
  if (!file || !fundraiser.value) return
  const title = fundraiser.value.title
  if (canShareFiles.value) {
    // Image only (WhatsApp/Instagram on iOS drop it when text goes along); the caption goes to the clipboard.
    navigator.clipboard?.writeText(caption.value).catch(() => undefined)
    navigator.share({ files: [file], title }).catch(onShareError)
  } else {
    navigator.share({ title, text: caption.value, url: pageUrl }).catch(onShareError)
  }
}
</script>

<template>
  <BackLink :to="{ name: 'fundraisers' }" />
  <h1>Imagem da <span class="script">rifa</span></h1>

  <p v-if="loaded && !fundraiser && !notice" class="empty">Não encontramos essa rifa.</p>

  <template v-if="fundraiser">
    <div class="seg" role="radiogroup" aria-label="Formato">
      <button
        v-for="f in formats"
        :key="f.id"
        role="radio"
        :aria-checked="format === f.id"
        :class="{ on: format === f.id }"
        @click="choose({ s: f.id })"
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
    <div class="variation">
      <button class="btn small ghost" :disabled="rendering" @click="choose({ v: newSeed() })">
        <PhDiceFive aria-hidden="true" />Outra versão
      </button>
      <button v-if="seed" class="link" :disabled="rendering" @click="choose({ v: undefined })">
        Voltar ao padrão
      </button>
    </div>
    <div class="actions">
      <button v-if="canShare" class="btn orange" :disabled="!ready || rendering" @click="share">
        <PhShareNetwork aria-hidden="true" />Compartilhar
      </button>
      <button
        class="btn"
        :class="canShare ? 'ghost' : 'orange'"
        :disabled="!ready || rendering"
        @click="download"
      >
        <PhDownloadSimple aria-hidden="true" />Baixar PNG
      </button>
    </div>
    <p v-if="ready && canShareFiles" class="muted hint">
      Ao compartilhar, a legenda com o link é copiada: é só colar.
    </p>
  </template>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
</template>

<style scoped>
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
.link {
  background: none;
  border: none;
  color: var(--muted);
  font: 600 0.85rem var(--font-body);
  text-decoration: underline;
  cursor: pointer;
}
.variation {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.75rem;
  margin: -0.25rem auto 0.9rem;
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
