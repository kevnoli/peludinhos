<script setup lang="ts">
import { PhArrowRight, PhEye, PhEyeSlash, PhLock, PhTrash } from '@phosphor-icons/vue'
import { ref } from 'vue'
import PhotoViewer from '@/components/PhotoViewer.vue'
import { ask } from '@/lib/confirm'
import { dateLong } from '@/lib/format'
import { eventIcon, eventLabel, statusLabel } from '@/lib/labels'
import { api } from '@/services/api'
import type { Photo, TimelineEntry } from '@/types/models'

/** `admin`: private entries are included (marked "Só admin") and each entry can be hidden or deleted. */
defineProps<{ entries: TimelineEntry[]; admin?: boolean }>()
const emit = defineEmits<{ changed: [message: string]; error: [message: string] }>()

const viewing = ref<Photo | null>(null)
const busy = ref<string | null>(null)

async function run(id: string, action: () => Promise<unknown>, message: string) {
  busy.value = id
  try {
    await action()
    emit('changed', message)
  } catch (e) {
    emit('error', (e as Error).message)
  } finally {
    busy.value = null
  }
}

function toggle(e: TimelineEntry) {
  const next = !e.is_public
  run(
    e.id,
    () => api.updateTimelineEntry(e.id, { is_public: next }),
    next ? 'Agora é público.' : 'Agora só admin vê.',
  )
}

async function remove(e: TimelineEntry) {
  const ok = await ask({
    title: 'Excluir este registro?',
    message: 'Dá para restaurar pela Lixeira por 30 dias.',
    confirm: 'Excluir',
    danger: true,
  })
  if (!ok) return
  run(e.id, () => api.deleteTimelineEntry(e.id), 'Registro excluído.')
}
</script>

<template>
  <ol class="timeline" v-if="entries.length">
    <li v-for="e in entries" :key="e.id" :class="[`t-${e.type}`, { private: !e.is_public }]">
      <span class="dot" aria-hidden="true"><component :is="eventIcon[e.type]" /></span>
      <div class="card item">
        <div class="top">
          <strong>
            {{ eventLabel[e.type] }}
            <span v-if="!e.is_public" class="private-tag"><PhLock aria-hidden="true" />Só admin</span>
          </strong>
          <time :datetime="e.occurred_at" class="muted">{{ dateLong(e.occurred_at) }}</time>
        </div>
        <p v-if="e.text">{{ e.text }}</p>
        <button v-if="e.photo" type="button" class="photo-btn" @click="viewing = e.photo">
          <img
            :src="e.photo.thumb_url"
            :alt="e.photo.caption || 'Foto do registro'"
            class="photo"
            loading="lazy"
          />
        </button>
        <span v-if="e.new_status" class="chip status">
          <PhArrowRight aria-hidden="true" />{{ statusLabel[e.new_status] }}
        </span>
        <div v-if="admin" class="admin-actions">
          <button type="button" class="link" :disabled="busy === e.id" @click="toggle(e)">
            <template v-if="e.is_public"><PhEyeSlash aria-hidden="true" />Tornar só admin</template>
            <template v-else><PhEye aria-hidden="true" />Tornar público</template>
          </button>
          <button type="button" class="link" :disabled="busy === e.id" @click="remove(e)">
            <PhTrash aria-hidden="true" />Excluir
          </button>
        </div>
      </div>
    </li>
  </ol>
  <p v-else class="empty">Nenhum registro ainda.</p>
  <PhotoViewer
    v-if="viewing"
    :src="viewing.url"
    :alt="viewing.caption || 'Foto do registro'"
    @close="viewing = null"
  />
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
  color: var(--green);
  font-size: 1.2rem;
}
.t-adoption .dot,
.t-rescue .dot {
  border-color: var(--orange);
  color: var(--orange);
}
.private .item {
  border-style: dashed;
  background: #fffdf9;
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
  font-weight: 600;
}
.top time {
  font-size: 0.82rem;
}
p {
  margin: 0.25rem 0 0;
  white-space: pre-line;
}
.photo-btn {
  display: block;
  width: 100%;
  margin-top: 0.5rem;
  padding: 0;
  border: none;
  background: none;
  cursor: zoom-in;
}
.photo {
  width: 100%;
  max-height: 280px;
  object-fit: cover;
  border-radius: 12px;
  display: block;
}
.status {
  margin-top: 0.5rem;
  font-size: 0.78rem;
}
.admin-actions {
  display: flex;
  gap: 1rem;
  margin-top: 0.5rem;
  border-top: 1px dashed var(--line);
  padding-top: 0.4rem;
}
.link {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  background: none;
  border: none;
  padding: 0.2rem 0;
  min-height: 32px;
  color: var(--muted);
  font: 700 0.82rem var(--font-body);
  cursor: pointer;
}
</style>
