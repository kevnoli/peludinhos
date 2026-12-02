<script setup lang="ts">
import { dateLong } from '@/lib/format'
import { eventIcon, eventLabel, statusLabel } from '@/lib/labels'
import type { TimelineEntry } from '@/types/models'

defineProps<{ entries: TimelineEntry[] }>()
</script>

<template>
  <ol class="timeline" v-if="entries.length">
    <li v-for="e in entries" :key="e.id" :class="`t-${e.type}`">
      <span class="dot" aria-hidden="true">{{ eventIcon[e.type] }}</span>
      <div class="card item">
        <div class="top">
          <strong>{{ eventLabel[e.type] }}</strong>
          <time :datetime="e.date" class="muted">{{ dateLong(e.date) }}</time>
        </div>
        <p>{{ e.text }}</p>
        <img v-if="e.photo_url" :src="e.photo_url" alt="" class="photo" loading="lazy" />
        <span v-if="e.new_status" class="chip status">→ {{ statusLabel[e.new_status] }}</span>
      </div>
    </li>
  </ol>
  <p v-else class="empty">Nenhum registro ainda.</p>
</template>

<style scoped>
.timeline {
  list-style: none;
  margin: 0;
  padding: 0 0 0 1.4rem;
  position: relative;
}
.timeline::before {
  content: '';
  position: absolute;
  left: 1.05rem;
  top: 0.5rem;
  bottom: 0.5rem;
  border-left: 3px dotted var(--green);
  opacity: 0.5;
}
li {
  position: relative;
  padding-left: 1.6rem;
  margin-bottom: 0.8rem;
}
.dot {
  position: absolute;
  left: -1.05rem;
  top: 0.55rem;
  width: 2.1rem;
  height: 2.1rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: #fff;
  border: 2px solid var(--green);
  font-size: 1rem;
}
.t-adoption .dot {
  border-color: var(--pink);
}
.t-rescue .dot {
  border-color: var(--orange);
}
.item {
  padding: 0.7rem 0.9rem;
}
.top {
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
  flex-wrap: wrap;
  font-size: 0.92rem;
}
.top strong {
  font-family: var(--font-head);
}
.top time {
  font-size: 0.82rem;
}
p {
  margin: 0.25rem 0 0;
}
.photo {
  margin-top: 0.5rem;
  width: 100%;
  max-height: 280px;
  object-fit: cover;
  border-radius: 12px;
}
.status {
  margin-top: 0.5rem;
  font-size: 0.78rem;
}
</style>
