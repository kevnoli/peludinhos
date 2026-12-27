<script setup lang="ts">
import { PhStar, PhTrash, PhUploadSimple } from '@/lib/icons'
import { ask } from '@/lib/confirm'
import { api } from '@/services/api'
import type { Photo } from '@/types/models'

defineProps<{ photos: Photo[]; uploading: string; limit?: number }>()
const emit = defineEmits<{
  files: [event: Event]
  error: [message: string]
  success: [message: string]
  refresh: []
}>()

async function photoAction(action: () => Promise<unknown>, msg: string) {
  emit('error', '')
  try {
    await action()
    emit('success', msg)
  } catch (e) {
    emit('error', (e as Error).message)
  }
  emit('refresh')
}
const makeCover = (p: Photo) => photoAction(() => api.updatePhoto(p.id, { is_cover: true }), 'Nova capa!')
async function removePhoto(p: Photo) {
  const ok = await ask({
    title: 'Excluir esta foto?',
    message: 'Dá para restaurar pela Lixeira por 30 dias.',
    confirm: 'Excluir',
    danger: true,
  })
  if (ok) photoAction(() => api.deletePhoto(p.id), 'Foto excluída.')
}
</script>

<template>
  <section class="card">
    <div class="photos-head">
      <h2>Fotos <small v-if="limit" class="muted">{{ photos.length }}/{{ limit }}</small></h2>
      <label
        v-if="!limit || photos.length < limit"
        class="btn small compact"
        :class="{ disabled: !!uploading }"
      >
        <PhUploadSimple aria-hidden="true" />{{ uploading || 'Adicionar' }}
        <input
          type="file"
          accept="image/*,.heic,.heif"
          multiple
          class="visually-hidden"
          :disabled="!!uploading"
          @change="emit('files', $event)"
        />
      </label>
    </div>
    <p v-if="!photos.length" class="muted small compact">Sem fotos ainda. Elas aparecem para todos.</p>
    <ul v-else class="photos">
      <li v-for="p in photos" :key="p.id" :class="{ cover: p.is_cover }">
        <img :src="p.thumb_url" :alt="p.caption || 'Foto'" loading="lazy" />
        <span v-if="p.is_cover" class="chip green tag">Capa</span>
        <div class="photo-actions">
          <button v-if="!p.is_cover" type="button" aria-label="Usar como capa" @click="makeCover(p)">
            <PhStar aria-hidden="true" />
          </button>
          <button type="button" aria-label="Excluir foto" @click="removePhoto(p)">
            <PhTrash aria-hidden="true" />
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.photos-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.photos-head h2 {
  margin: 0;
}
.photos-head small {
  font-size: 0.85rem;
  font-weight: 400;
}
.photos-head .disabled {
  opacity: 0.6;
  pointer-events: none;
}
.photos {
  list-style: none;
  margin: 0.8rem 0 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  gap: 0.5rem;
}
.photos li {
  position: relative;
  aspect-ratio: 1;
  border-radius: 12px;
  overflow: hidden;
  background: var(--peach);
}
.photos li.cover {
  outline: 3px solid var(--green);
}
.photos img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.tag {
  position: absolute;
  left: 4px;
  top: 4px;
  font-size: 0.7rem;
  padding: 0 0.45rem;
}
.photo-actions {
  position: absolute;
  right: 4px;
  bottom: 4px;
  display: flex;
  gap: 4px;
}
.photo-actions button {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.92);
  color: var(--brown);
  display: grid;
  place-items: center;
  font-size: 1.05rem;
  cursor: pointer;
}
</style>
