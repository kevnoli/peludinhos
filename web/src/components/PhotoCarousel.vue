<script setup lang="ts">
import { PhCaretLeft, PhCaretRight } from '@phosphor-icons/vue'
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import type { Photo } from '@/types/models'

/**
 * Swipeable photo gallery. Uses native horizontal scrolling with scroll-snap,
 * so touch swiping (with momentum) is handled by the browser itself.
 */
const props = defineProps<{ photos: Photo[]; alt: string }>()

const track = ref<HTMLElement | null>(null)
const index = ref(0)
let raf = 0

function onScroll() {
  cancelAnimationFrame(raf)
  raf = requestAnimationFrame(() => {
    const el = track.value
    if (!el || !el.clientWidth) return
    index.value = Math.max(0, Math.min(props.photos.length - 1, Math.round(el.scrollLeft / el.clientWidth)))
  })
}

function goTo(i: number, smooth = true) {
  const el = track.value
  if (!el) return
  const target = (i + props.photos.length) % props.photos.length
  el.scrollTo({ left: target * el.clientWidth, behavior: smooth ? 'smooth' : 'instant' })
  index.value = target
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
  () => nextTick(() => goTo(0, false)),
)

onBeforeUnmount(() => cancelAnimationFrame(raf))
</script>

<template>
  <div class="carousel" role="region" aria-roledescription="carrossel" :aria-label="`Fotos: ${alt}`">
    <div class="viewport">
      <div ref="track" class="track" tabindex="0" @scroll.passive="onScroll" @keydown="onKey">
        <figure
          v-for="(p, i) in photos"
          :key="p.id"
          class="slide"
          role="group"
          aria-roledescription="slide"
          :aria-label="`${i + 1} de ${photos.length}`"
        >
          <img
            :src="p.url"
            :alt="p.caption ? `${alt}: ${p.caption}` : alt"
            :loading="i === 0 ? 'eager' : 'lazy'"
            draggable="false"
          />
        </figure>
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
  display: flex;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  overscroll-behavior-x: contain;
  scrollbar-width: none;
  -webkit-overflow-scrolling: touch;
}
.track::-webkit-scrollbar {
  display: none;
}
.track:focus-visible {
  outline: 3px solid var(--orange);
  outline-offset: -3px;
}
.slide {
  flex: 0 0 100%;
  margin: 0;
  scroll-snap-align: start;
  scroll-snap-stop: always;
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
