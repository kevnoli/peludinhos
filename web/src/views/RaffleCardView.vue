<script setup lang="ts">
import { download, shareCard } from '@/lib/cards/share'
import CardActions from '@/components/cards/CardActions.vue'
import CardChoices from '@/components/cards/CardChoices.vue'
import { formats, useCardRenderer } from '@/lib/cards/useCardRenderer'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import { FORMATS, canvasToBlob, type CardFormat } from '@/lib/cards'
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
const seed = computed(() => {
  const v = Number(route.query.v)
  return Number.isInteger(v) && v > 0 ? v : undefined
})
function choose(patch: { s?: CardFormat; v?: number }) {
  router.replace({ query: { ...route.query, ...patch } })
}

const fundraiser = ref<(Fundraiser & { raffle: Raffle }) | null>(null)
const loaded = ref(false)
const ready = ref(false)
const notice = ref('')
const canvas = ref<HTMLCanvasElement | null>(null)
// Prepared ahead: navigator.share() must run right after the tap (iOS Safari).
let file: File | null = null
const canShareFiles = ref(false)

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

const { rendering, redraw } = useCardRenderer(renderOnce, notice)

async function renderOnce(stale: () => boolean) {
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
  if (stale()) return
  file = new File([await canvasToBlob(off)], `rifa-${f.id.slice(0, 8)}-${s}.png`, { type: 'image/png' })
  canShareFiles.value = !!navigator.canShare?.({ files: [file] })
}

watch([format, seed], redraw, { flush: 'post' })

function onShareError(e: unknown) {
  if ((e as DOMException)?.name === 'AbortError') return
  notice.value = 'Não foi possível abrir o compartilhamento. Use "Baixar PNG".'
}

function share() {
  if (file && fundraiser.value)
    shareCard(file, canShareFiles.value, fundraiser.value.title, caption.value, pageUrl).catch(onShareError)
}
</script>

<template>
  <BackLink :to="{ name: 'fundraisers' }" />
  <h1>Imagem da <span class="script">rifa</span></h1>

  <p v-if="loaded && !fundraiser && !notice" class="empty">Não encontramos essa rifa.</p>

  <template v-if="fundraiser">
    <CardChoices
      class="format"
      label="Formato"
      :options="formats"
      :selected="format"
      @select="choose({ s: $event })"
    />
    <div
      class="frame card"
      :class="{ story: format === 'story' }"
      :style="{ aspectRatio: `1080 / ${FORMATS[format].h}` }"
    >
      <canvas ref="canvas" aria-label="Prévia da imagem"></canvas>
      <p v-if="!ready" class="loading">Desenhando…</p>
    </div>
    <CardActions
      varies
      :seed="seed"
      :rendering="rendering"
      :ready="ready"
      :can-share-files="canShareFiles"
      @variation="choose({ v: $event })"
      @share="share"
      @download="download(file)"
    />
  </template>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
</template>

<style scoped>
.format {
  max-width: 480px;
  margin: 0 auto;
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
