<script setup lang="ts">
import { PhCaretLeft, PhCaretRight } from '@/lib/icons'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Photo } from '@/types/models'

const props = defineProps<{
  photos: Photo[]
  alt: string
  /** The first photo's thumbnail is already in the browser: show it until the photo arrives. */
  preview?: boolean
}>()

const viewport = ref<HTMLElement | null>(null)
const index = ref(0)
const dragOffset = ref<number | null>(null)
let pointer: { id: number; x: number; y: number } | null = null
let lastWheelAt = -Infinity
let wheelDistance = 0
let wheelAdvanced = false

/** The first photo that finished loading, or failed to. */
const sharp = ref('')
const failed = ref('')
async function onSharp(photo: Photo, e: Event) {
  // Decoded first, so nothing blank shows between the two.
  await (e.target as HTMLImageElement).decode().catch(() => {})
  sharp.value = photo.id
}
/** Back online: ask again for a photo that failed. */
const attempt = ref(0)
function retry() {
  if (!failed.value) return
  failed.value = ''
  attempt.value++
}
onMounted(() => window.addEventListener('online', retry))
onBeforeUnmount(() => window.removeEventListener('online', retry))
const showPreview = (photo: Photo, i: number) =>
  props.preview && i === 0 && sharp.value !== photo.id && photo.thumb_url !== photo.url

function resetDrag() {
  pointer = null
  dragOffset.value = null
}

function goTo(i: number) {
  resetDrag()
  const count = props.photos.length
  index.value = count ? (i + count) % count : 0
}

function moveOne(step: number) {
  goTo(Math.max(0, Math.min(props.photos.length - 1, index.value + step)))
}

function onPointerDown(e: PointerEvent) {
  if (pointer || !e.isPrimary || e.button !== 0 || props.photos.length < 2) return
  pointer = { id: e.pointerId, x: e.clientX, y: e.clientY }
  viewport.value?.setPointerCapture(e.pointerId)
}

function horizontalDistance(e: PointerEvent) {
  if (pointer?.id !== e.pointerId) return null
  const dx = e.clientX - pointer.x
  const dy = Math.abs(e.clientY - pointer.y)
  if (dragOffset.value !== null) return dx
  if (dy > 8 && dy > Math.abs(dx)) resetDrag()
  return Math.abs(dx) > 8 && Math.abs(dx) > dy ? dx : null
}

function onPointerMove(e: PointerEvent) {
  const dx = horizontalDistance(e)
  if (dx === null || !viewport.value) return
  const width = viewport.value.clientWidth
  const min = index.value < props.photos.length - 1 ? -width : 0
  const max = index.value > 0 ? width : 0
  dragOffset.value = Math.max(min, Math.min(max, dx))
}

function onPointerUp(e: PointerEvent) {
  if (pointer?.id !== e.pointerId || !viewport.value) return
  const dx = horizontalDistance(e)
  const threshold = Math.min(48, viewport.value.clientWidth / 5)
  if (dx !== null && dx !== 0 && Math.abs(dx) >= threshold) moveOne(dx < 0 ? 1 : -1)
  else resetDrag()
}

function onPointerCancel(e: PointerEvent) {
  if (pointer?.id === e.pointerId) resetDrag()
}

function cancelMultiTouch(e: TouchEvent) {
  if (e.touches.length > 1) resetDrag()
}

function onWheel(e: WheelEvent) {
  if (e.ctrlKey || props.photos.length < 2) return
  const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? (viewport.value?.clientWidth ?? 1) : 1
  const dx = e.deltaX || (e.shiftKey ? e.deltaY : 0)
  if (!dx || (!e.shiftKey && Math.abs(dx) <= Math.abs(e.deltaY))) return
  e.preventDefault()

  // Trackpads deliver a stream of wheel events, including momentum after release.
  if (e.timeStamp - lastWheelAt > 160) {
    wheelDistance = 0
    wheelAdvanced = false
  }
  lastWheelAt = e.timeStamp
  if (wheelAdvanced) return
  wheelDistance += dx * unit
  if (Math.abs(wheelDistance) < 24) return
  wheelAdvanced = true
  moveOne(wheelDistance > 0 ? 1 : -1)
}

function onKey(e: KeyboardEvent) {
  if (e.key === 'ArrowRight') goTo(index.value + 1)
  else if (e.key === 'ArrowLeft') goTo(index.value - 1)
  else return
  e.preventDefault()
}

// A new photo list (other animal, or a photo added via the timeline) resets to the first one.
watch(
  () => props.photos.map((p) => p.id).join(),
  () => goTo(0),
)
</script>

<template>
  <div class="carousel" role="region" aria-roledescription="carrossel" :aria-label="`Fotos: ${alt}`">
    <div class="viewport">
      <div
        ref="viewport"
        class="track"
        tabindex="0"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerCancel"
        @lostpointercapture="onPointerCancel"
        @touchstart.passive="cancelMultiTouch"
        @touchmove.passive="cancelMultiTouch"
        @wheel="onWheel"
        @keydown="onKey"
      >
        <div
          class="slides"
          :class="{ dragging: dragOffset !== null }"
          :style="{ transform: `translateX(calc(${-100 * index}% + ${dragOffset ?? 0}px))` }"
        >
          <figure
            v-for="(p, i) in photos"
            :key="p.id"
            class="slide"
            role="group"
            aria-roledescription="slide"
            :aria-label="`${i + 1} de ${photos.length}`"
            :aria-hidden="i !== index"
          >
            <img
              v-if="showPreview(p, i)"
              :src="p.thumb_url"
              alt=""
              decoding="sync"
              fetchpriority="low"
              draggable="false"
            />
            <img
              :key="i === 0 ? `sharp-${attempt}` : 'sharp'"
              :class="{ failed: failed === p.id && showPreview(p, i) }"
              :src="p.url"
              :alt="p.caption ? `${alt}: ${p.caption}` : alt"
              :loading="i === 0 ? 'eager' : 'lazy'"
              @load="i === 0 && onSharp(p, $event)"
              @error="i === 0 && (failed = p.id)"
              draggable="false"
            />
          </figure>
        </div>
      </div>

      <template v-if="photos.length > 1">
        <button class="arrow prev" @click="goTo(index - 1)" aria-label="Foto anterior">
          <PhCaretLeft aria-hidden="true" />
        </button>
        <button class="arrow next" @click="goTo(index + 1)" aria-label="Próxima foto">
          <PhCaretRight aria-hidden="true" />
        </button>
        <span class="counter" aria-hidden="true">{{ index + 1 }}/{{ photos.length }}</span>
        <div class="dots" aria-hidden="true">
          <span v-for="(p, i) in photos" :key="p.id" :class="{ on: i === index }"></span>
        </div>
      </template>
    </div>

    <div v-if="photos.length > 1" class="thumbs">
      <button
        v-for="(p, i) in photos"
        :key="p.id"
        :class="{ on: i === index }"
        :aria-label="`Ver foto ${i + 1}`"
        :aria-current="i === index"
        @click="goTo(i)"
      >
        <img :src="p.thumb_url" alt="" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.viewport {
  position: relative;
}
.track {
  overflow: clip;
  touch-action: pan-y;
}
.track:focus-visible {
  outline: 3px solid var(--orange);
  outline-offset: -3px;
}
.slides {
  display: flex;
}
@media (prefers-reduced-motion: no-preference) {
  .slides:not(.dragging) {
    transition: transform 0.25s ease-out;
  }
}
.slide {
  flex: 0 0 100%;
  margin: 0;
  aspect-ratio: 1;
  position: relative;
  overflow: hidden;
  background: var(--peach);
}
/* absolute so a non-square photo can't stretch the square slide */
.slide img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  user-select: none;
  -webkit-user-drag: none;
}
.arrow {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.85);
  color: var(--brown);
  font-size: 1.3rem;
  cursor: pointer;
  box-shadow: 0 2px 8px rgba(62, 42, 32, 0.2);
  display: none; /* touch users swipe; arrows only with a mouse */
}
.prev {
  left: 10px;
}
.next {
  right: 10px;
}
@media (hover: hover) and (pointer: fine) {
  .arrow {
    display: grid;
    place-items: center;
  }
}
.counter {
  position: absolute;
  top: 10px;
  right: 10px;
  background: rgba(62, 42, 32, 0.7);
  color: #fff;
  font: 600 0.8rem var(--font-head);
  padding: 0.15rem 0.55rem;
  border-radius: 999px;
}
.dots {
  position: absolute;
  bottom: 10px;
  left: 0;
  right: 0;
  display: flex;
  justify-content: center;
  gap: 6px;
  pointer-events: none;
}
.dots span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.7);
  box-shadow: 0 0 0 1px rgba(62, 42, 32, 0.25);
  transition:
    width 0.2s,
    background 0.2s;
}
.dots span.on {
  width: 20px;
  border-radius: 999px;
  background: var(--orange);
}
/* The small photo stays in place of the browser's broken image; the alt text is still read. */
.slide img.failed {
  opacity: 0;
}
.thumbs {
  display: flex;
  gap: 0.4rem;
  padding: 0.5rem;
  overflow-x: auto;
}
.thumbs button {
  border: 3px solid transparent;
  border-radius: 10px;
  padding: 0;
  overflow: hidden;
  width: 56px;
  height: 56px;
  flex: none;
  cursor: pointer;
}
.thumbs button.on {
  border-color: var(--orange);
}
.thumbs img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
</style>
