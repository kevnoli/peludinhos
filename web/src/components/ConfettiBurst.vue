<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue'

/** Confetti over its parent (which needs `position: relative` or fixed).
 * Call `burst()`; nothing moves for people who ask for reduced motion. */
const canvas = ref<HTMLCanvasElement | null>(null)
const COLORS = ['#4e7d4f', '#f28c28', '#e8576a', '#ffd23f', '#fbd3a8', '#3c6340']

interface Bit {
  x: number
  y: number
  vx: number
  vy: number
  r: number
  vr: number
  w: number
  h: number
  color: string
  round: boolean
}

let bits: Bit[] = []
let frame = 0
let last = 0

function burst() {
  const c = canvas.value
  if (!c || matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const dpr = Math.min(devicePixelRatio || 1, 2)
  c.width = c.clientWidth * dpr
  c.height = c.clientHeight * dpr
  const W = c.width
  const H = c.height
  const s = dpr * Math.max(0.8, Math.min(W / dpr / 420, 1.6))
  // Two cannons at the bottom corners and a shower from the top.
  for (let i = 0; i < 160; i++) {
    const side = i % 3
    const fromTop = side === 2
    const dir = side === 0 ? 1 : -1 // left cannon fires right
    const tilt = 0.25 + Math.random() * 0.5 // from straight up
    const speed = (fromTop ? 2 + Math.random() * 3 : 14 + Math.random() * 9) * s
    bits.push({
      x: fromTop ? Math.random() * W : side === 0 ? 0 : W,
      y: fromTop ? -20 * s - Math.random() * H * 0.3 : H * 0.85,
      vx: fromTop ? (Math.random() - 0.5) * 2 * s : dir * Math.sin(tilt) * speed,
      vy: fromTop ? speed : -Math.cos(tilt) * speed,
      r: Math.random() * Math.PI,
      vr: (Math.random() - 0.5) * 0.3,
      w: (6 + Math.random() * 6) * s,
      h: (10 + Math.random() * 8) * s,
      color: COLORS[i % COLORS.length],
      round: Math.random() < 0.25,
    })
  }
  if (!frame) {
    last = performance.now()
    frame = requestAnimationFrame(tick)
  }
}

function tick(now: number) {
  const c = canvas.value
  const g = c?.getContext('2d')
  if (!c || !g) return
  const dt = Math.min((now - last) / 16.7, 3)
  last = now
  const s = c.width / Math.max(c.clientWidth, 1)
  g.clearRect(0, 0, c.width, c.height)
  for (const b of bits) {
    b.vy += 0.35 * s * dt
    b.vx *= 0.99
    b.vy = Math.min(b.vy, 7 * s)
    b.x += b.vx * dt
    b.y += b.vy * dt
    b.r += b.vr * dt
    g.save()
    g.translate(b.x, b.y)
    g.rotate(b.r)
    g.fillStyle = b.color
    if (b.round) {
      g.beginPath()
      g.arc(0, 0, b.w / 2, 0, Math.PI * 2)
      g.fill()
    } else {
      // Flip like paper: the width breathes with the rotation.
      g.fillRect(-b.w / 2, -b.h / 2, b.w * Math.abs(Math.cos(b.r * 2)), b.h)
    }
    g.restore()
  }
  bits = bits.filter((b) => b.y < c.height + 40)
  frame = bits.length ? requestAnimationFrame(tick) : 0
  if (!frame) g.clearRect(0, 0, c.width, c.height)
}

onBeforeUnmount(() => cancelAnimationFrame(frame))
defineExpose({ burst })
</script>

<template>
  <canvas ref="canvas" class="confetti" aria-hidden="true"></canvas>
</template>

<style scoped>
.confetti {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
</style>
