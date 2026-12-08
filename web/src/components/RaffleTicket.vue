<script setup lang="ts">
import { PhTrophy } from '@phosphor-icons/vue'

/** An admit-one ticket: notched corners, serrated ends, an inner line and a
 * stub. White while the numbers roll, green once it `landed`. */
defineProps<{ number: number; landed: boolean }>()

const W = 300
const H = 170
const R = 14 // corner notch
const D = 7 // tooth depth
const TEETH = 9
const STUB = W - 72 // the stub's divider

/** One serrated end, from y0 to y1 at x (teeth point inwards by `dir`). */
function teeth(x: number, y0: number, y1: number, dir: number): string {
  const step = (y1 - y0) / TEETH
  let d = ''
  for (let i = 0; i < TEETH; i++) {
    const y = y0 + step * i
    d += ` L ${x + dir * D} ${y + step / 2} L ${x} ${y + step}`
  }
  return d
}

const outline = [
  `M ${R} 0 L ${W - R} 0`,
  `A ${R} ${R} 0 0 0 ${W} ${R}`,
  teeth(W, R, H - R, -1),
  `A ${R} ${R} 0 0 0 ${W - R} ${H}`,
  `L ${R} ${H}`,
  `A ${R} ${R} 0 0 0 0 ${H - R}`,
  teeth(0, H - R, R, 1),
  `A ${R} ${R} 0 0 0 ${R} 0 Z`,
].join(' ')
</script>

<template>
  <div class="ticket" :class="{ landed }">
    <svg class="shape" :viewBox="`0 0 ${W} ${H}`" aria-hidden="true">
      <path class="body" :d="outline" />
      <rect class="inner" x="22" y="16" :width="W - 44" :height="H - 32" rx="3" />
      <line class="inner" :x1="STUB" y1="16" :x2="STUB" :y2="H - 16" />
    </svg>
    <div class="main">
      <span class="num">{{ number }}</span>
    </div>
    <div class="stub">
      <PhTrophy v-if="landed" weight="fill" class="trophy" aria-hidden="true" />
      <span class="stub-text">Rifa</span>
    </div>
  </div>
</template>

<style scoped>
.ticket {
  position: relative;
  width: min(19rem, 100%);
  aspect-ratio: 300 / 170;
  margin: 1.5rem auto;
  color: var(--green-dark);
}
.shape {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  overflow: visible;
}
.body {
  fill: #fff;
  stroke: var(--green);
  stroke-width: 4;
  stroke-linejoin: round;
  transition:
    fill 0.25s,
    stroke 0.25s;
}
.inner {
  fill: none;
  stroke: var(--green);
  stroke-width: 2;
  opacity: 0.45;
}
/* Inside the inner line: x 22–228 (number) and 228–278 (stub), y 16–154, of 300 × 170. */
.main,
.stub {
  position: absolute;
  top: 9.41%;
  height: 81.18%;
}
.main {
  left: 7.33%;
  width: 68.67%;
  display: grid;
  place-items: center;
}
.num {
  font: 600 5.5rem/1 var(--font-head);
  font-variant-numeric: tabular-nums;
}
.stub {
  left: 76%;
  width: 16.67%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
}
.trophy {
  font-size: 1.6rem;
  color: var(--alert);
}
.stub-text {
  writing-mode: vertical-rl;
  font: 600 1.1rem var(--font-head);
  letter-spacing: 0.2em;
  text-transform: uppercase;
  opacity: 0.7;
}
.landed {
  color: #fff;
  animation: pop 0.6s cubic-bezier(0.2, 1.6, 0.4, 1);
}
.landed .body {
  fill: var(--green);
  stroke: var(--green-dark);
}
.landed .inner {
  stroke: #fff;
}
@keyframes pop {
  0% {
    transform: scale(0.6);
  }
  100% {
    transform: scale(1);
  }
}
@media (prefers-reduced-motion: reduce) {
  .landed {
    animation: none;
  }
}
</style>
