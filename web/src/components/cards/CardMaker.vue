<script setup lang="ts">
/**
 * The image editor shared by the animal and bazar image pages: design, format, photo
 * choice, framing, variation, share and download. The page supplies the subject, its
 * templates and how to build each one; choices live in the URL (?t, ?l, ?s, ?f, ?c, ?v)
 * so a specific card can be linked.
 */
import {
  PhArrowsHorizontal,
  PhArrowsVertical,
  PhDiceFive,
  PhDownloadSimple,
  PhMagnifyingGlassPlus,
  PhShareNetwork,
} from '@phosphor-icons/vue'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  CENTERED,
  COLLAGE_MAX,
  FORMATS,
  canvasToBlob,
  layouts,
  newSeed,
  renderCard,
  type CardContent,
  type CardFormat,
  type CardSubject,
  type LayoutId,
  type PhotoCrop,
} from '@/lib/cards'

const props = defineProps<{
  subject: CardSubject
  /** Templates that apply right now; at least one. */
  templates: { id: string; label: string }[]
  /** Builds the chosen template. A new function (other request, settings…) redraws the card. */
  build: (templateId: string) => Promise<CardContent>
  /** Text copied when sharing the image (with the page's link). */
  caption: (templateId: string) => string
  /** Page link shared when the browser can't share files. */
  pageUrl: string
  /** Name shared alongside the image. */
  title: string
  /** File name prefix after the template id, e.g. the slug. */
  fileSlug: string
  instagram: string
}>()

defineSlots<{
  /** Extra pickers for the chosen template (e.g. which help request). */
  pickers?(p: { template: string }): unknown
}>()

const route = useRoute()
const router = useRouter()

const canvas = ref<HTMLCanvasElement | null>(null)
const rendering = ref(false)
const ready = ref(false)
const notice = ref('')
// The PNG is prepared ahead of time: navigator.share() must run right after the tap
// (iOS Safari rejects it if we await canvas.toBlob() first).
let cardFile: File | null = null
const canShareFiles = ref(false)

const template = computed<string>(() => {
  const t = route.query.t as string | undefined
  return props.templates.find((o) => o.id === t)?.id ?? props.templates[0].id
})
const layout = computed<LayoutId>(() => layouts.find((l) => l.id === route.query.l)?.id ?? 'poster')
const format = computed<CardFormat>(() => (route.query.s === 'story' ? 'story' : 'feed'))
const formats = Object.entries(FORMATS).map(([id, f]) => ({ id: id as CardFormat, label: f.label }))
const photos = computed(() => props.subject.photos)
// ?f=<photo id>: the featured photo (first in a collage); absent = the cover.
const photoId = computed(() => {
  const f = route.query.f as string | undefined
  return photos.value.find((p) => p.id === f)?.id ?? props.subject.cover?.id ?? photos.value[0]?.id
})
const collage = computed(() => layout.value === 'collage')
// ?c=<id>,<id>…: the collage's photos, in grid order; absent = the featured photo, then the
// next ones. Separate from ?f so switching designs keeps both choices.
const collageIds = computed(() => {
  const ids = String(route.query.c ?? '')
    .split(',')
    .filter((id) => photos.value.some((p) => p.id === id))
  if (ids.length) return [...new Set(ids)].slice(0, COLLAGE_MAX)
  const first = photoId.value
  return [first, ...photos.value.map((p) => p.id).filter((id) => id !== first)]
    .filter((id): id is string => !!id)
    .slice(0, COLLAGE_MAX)
})
const collageFull = computed(() => collageIds.value.length >= COLLAGE_MAX)
/** Collage: tap adds the photo to the end of the grid, or takes it out (never the last one). */
function toggleCollage(id: string) {
  const ids = collageIds.value
  if (ids.includes(id)) {
    if (ids.length > 1) choose({ c: ids.filter((x) => x !== id).join(',') })
  } else if (!collageFull.value) choose({ c: [...ids, id].join(',') })
}
// ?v=<seed>: a specific variation; absent = the subject's default look.
const seed = computed(() => {
  const v = Number(route.query.v)
  return Number.isInteger(v) && v > 0 ? v : undefined
})
// Only the poster has variations worth choosing; the other designs keep their default
// look, even with a ?v chosen on the poster.
const varies = computed(() => layout.value === 'poster')
function choose(patch: { t?: string; l?: LayoutId; s?: CardFormat; f?: string; c?: string; v?: number }) {
  router.replace({ query: { ...route.query, ...patch } })
}

// Where the photo sits in its frame. Kept local (not in the URL) since sliders fire constantly.
const crop = reactive<PhotoCrop>({ ...CENTERED })
const cropped = computed(() => crop.x !== 0 || crop.y !== 0 || crop.zoom !== 1)
const hasPhoto = computed(() => photos.value.length > 0)
// The framing was set for the previous photo.
watch(photoId, () => Object.assign(crop, CENTERED))

// One render at a time; changes made meanwhile collapse into a single follow-up render,
// so dragging a slider never queues up dozens of redraws.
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
  if (!canvas.value) return
  const t = template.value
  const l = layout.value
  const s = format.value
  // Draw off-screen, then swap in, so quick taps on the pickers never show a half-drawn card.
  const off = document.createElement('canvas')
  await renderCard(
    off,
    {
      templateId: t,
      layoutId: l,
      content: await props.build(t),
      subject: props.subject,
      instagram: props.instagram,
    },
    {
      seed: varies.value ? seed.value : undefined,
      photoCrop: { ...crop },
      photoId: photoId.value,
      collageIds: collageIds.value,
      format: s,
    },
  )
  if (!canvas.value) return
  canvas.value.width = off.width
  canvas.value.height = off.height
  canvas.value.getContext('2d')!.drawImage(off, 0, 0)
  ready.value = true
  if (again) return // stale already: skip encoding, the next pass will
  const file = new File([await canvasToBlob(off)], `${t}-${props.fileSlug}-${l}-${s}.png`, {
    type: 'image/png',
  })
  cardFile = file
  canShareFiles.value = !!navigator.canShare?.({ files: [file] })
}

watch(
  [
    template,
    layout,
    format,
    photoId,
    collageIds,
    seed,
    () => props.build,
    () => props.subject,
    () => props.instagram,
    () => ({ ...crop }),
  ],
  redraw,
  { flush: 'post' },
)
// The first draw: an immediate watcher would run during setup, before the canvas exists.
onMounted(redraw)

function download() {
  if (!cardFile) return
  const url = URL.createObjectURL(cardFile)
  const a = document.createElement('a')
  a.href = url
  a.download = cardFile.name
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
  if (!cardFile) return
  const title = props.title
  const caption = props.caption(template.value)
  if (canShareFiles.value) {
    // Image only: with text attached, apps like WhatsApp/Instagram on iOS drop the image.
    // The caption (with the link) goes to the clipboard so it can be pasted.
    navigator.clipboard?.writeText(caption).catch(() => undefined)
    navigator.share({ files: [cardFile], title }).catch(onShareError)
    return
  }
  if (typeof navigator.share === 'function') {
    navigator.share({ title, text: caption, url: props.pageUrl }).catch(onShareError)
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
  <div class="pickers">
    <div v-if="templates.length > 1" class="seg" role="radiogroup" aria-label="Modelo">
      <button
        v-for="o in templates"
        :key="o.id"
        role="radio"
        :aria-checked="template === o.id"
        :class="{ on: template === o.id }"
        @click="choose({ t: o.id })"
      >
        {{ o.label }}
      </button>
    </div>
    <div class="seg" role="radiogroup" aria-label="Layout">
      <button
        v-for="l in layouts"
        :key="l.id"
        role="radio"
        :aria-checked="layout === l.id"
        :class="{ on: layout === l.id }"
        @click="choose({ l: l.id })"
      >
        {{ l.label }}
      </button>
    </div>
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
    <div v-if="photos.length > 1 && collage" class="photos" role="group" aria-label="Fotos da colagem">
      <button
        v-for="(p, i) in photos"
        :key="p.id"
        role="checkbox"
        :aria-checked="collageIds.includes(p.id)"
        :aria-label="`Foto ${i + 1}`"
        :class="{ on: collageIds.includes(p.id) }"
        :disabled="collageFull && !collageIds.includes(p.id)"
        @click="toggleCollage(p.id)"
      >
        <img :src="p.thumb_url" alt="" loading="lazy" />
        <span v-if="collageIds.includes(p.id)" class="order" aria-hidden="true">
          {{ collageIds.indexOf(p.id) + 1 }}
        </span>
      </button>
    </div>
    <div v-else-if="photos.length > 1" class="photos" role="radiogroup" aria-label="Foto">
      <button
        v-for="(p, i) in photos"
        :key="p.id"
        role="radio"
        :aria-checked="photoId === p.id"
        :aria-label="`Foto ${i + 1}`"
        :class="{ on: photoId === p.id }"
        @click="choose({ f: p.id })"
      >
        <img :src="p.thumb_url" alt="" loading="lazy" />
      </button>
    </div>
    <slot name="pickers" :template="template" />
  </div>

  <div
    class="frame card"
    :class="{ ready, busy: rendering, story: format === 'story' }"
    :style="{ aspectRatio: `1080 / ${FORMATS[format].h}` }"
  >
    <canvas ref="canvas" aria-label="Prévia da imagem"></canvas>
    <p v-if="!ready" class="loading">Desenhando…</p>
  </div>

  <details v-if="hasPhoto && !collage" class="adjust">
    <summary>Ajustar foto</summary>
    <label>
      <span><PhMagnifyingGlassPlus aria-hidden="true" /> Zoom</span>
      <input v-model.number="crop.zoom" type="range" min="1" max="2.5" step="0.01" />
    </label>
    <label>
      <span><PhArrowsHorizontal aria-hidden="true" /> Lados</span>
      <input v-model.number="crop.x" type="range" min="-1" max="1" step="0.01" />
    </label>
    <label>
      <span><PhArrowsVertical aria-hidden="true" /> Altura</span>
      <input v-model.number="crop.y" type="range" min="-1" max="1" step="0.01" />
    </label>
    <button v-if="cropped" class="link" @click="Object.assign(crop, CENTERED)">Centralizar</button>
  </details>

  <div v-if="varies" class="variation">
    <button class="btn small ghost" :disabled="rendering" @click="choose({ v: newSeed() })">
      <PhDiceFive aria-hidden="true" />Outra versão
    </button>
    <button v-if="seed" class="link" :disabled="rendering" @click="choose({ v: undefined })">
      Voltar ao padrão
    </button>
  </div>

  <div class="actions">
    <button class="btn orange" :disabled="!ready || rendering" @click="share">
      <PhShareNetwork aria-hidden="true" />Compartilhar
    </button>
    <button class="btn ghost" :disabled="!ready || rendering" @click="download">
      <PhDownloadSimple aria-hidden="true" />Baixar PNG
    </button>
  </div>
  <p v-if="ready && canShareFiles" class="muted hint">
    Ao compartilhar, a legenda com o link é copiada: é só colar.
  </p>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
</template>

<style scoped>
.pickers {
  max-width: 480px;
  margin: 0 auto;
  display: grid;
  gap: 0.5rem;
}
.seg {
  display: flex;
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
.photos {
  display: flex;
  gap: 0.4rem;
  overflow-x: auto;
  padding: 2px;
}
.photos button {
  position: relative;
  flex: none;
  width: 56px;
  height: 56px;
  padding: 0;
  border: 2px solid transparent;
  border-radius: 12px;
  background: none;
  overflow: hidden;
  cursor: pointer;
}
.photos button.on {
  border-color: var(--green);
}
.photos button:disabled {
  opacity: 0.4;
  cursor: default;
}
.order {
  position: absolute;
  top: 3px;
  right: 3px;
  min-width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--green);
  color: #fff;
  font: 600 0.75rem/20px var(--font-head);
  text-align: center;
}
.photos img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  border-radius: 10px;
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
.ready.busy canvas {
  opacity: 0.6;
}
.loading {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  margin: 0;
  color: var(--muted);
}
.variation {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0.75rem;
  margin: -0.25rem auto 0.9rem;
}
.adjust {
  max-width: 480px;
  margin: -0.25rem auto 0.9rem;
  padding: 0.5rem 0.9rem;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 16px;
}
.adjust summary {
  cursor: pointer;
  font: 600 0.95rem var(--font-head);
  color: var(--brown);
  min-height: 32px;
  display: flex;
  align-items: center;
}
.adjust label {
  display: grid;
  grid-template-columns: 5.5rem 1fr;
  align-items: center;
  gap: 0.5rem;
  margin: 0.35rem 0;
  font-weight: 700;
  font-size: 0.9rem;
}
.adjust input[type='range'] {
  width: 100%;
  accent-color: var(--green);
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
