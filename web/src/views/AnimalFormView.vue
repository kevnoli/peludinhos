<script setup lang="ts">
import { PhStar, PhTrash, PhUploadSimple } from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AnimalFields from '@/components/AnimalFields.vue'
import BackLink from '@/components/BackLink.vue'
import { emptyAnimalInput } from '@/lib/animal'
import { toDay } from '@/lib/format'
import { prepareUpload } from '@/lib/image'
import { statusLabel } from '@/lib/labels'
import { ask, useLeaveGuard } from '@/lib/confirm'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import type { Animal, AnimalInput, PhotoAdmin } from '@/types/models'
import FormSkeleton from '@/components/skeletons/FormSkeleton.vue'

const props = defineProps<{ id: string }>()
const router = useRouter()

const form = ref(emptyAnimalInput())
const animal = ref<Animal | null>(null)
const photos = ref<PhotoAdmin[]>([])
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const uploading = ref('')
const { toast, flash } = useToast()
const saved = ref(JSON.stringify(form.value))

useLeaveGuard(() => JSON.stringify(form.value) !== saved.value)

function fill(a: Animal) {
  form.value = {
    name: a.name,
    species: a.species,
    sex: a.sex,
    age_estimate: a.age_estimate,
    size: a.size,
    fiv_felv: a.fiv_felv,
    traits: { ...a.traits },
    found_location: a.found_location,
    current_location: a.current_location,
    description: a.description,
    rescued_at: toDay(a.rescued_at),
    private_notes: a.private_notes ?? '',
  }
  saved.value = JSON.stringify(form.value)
}

async function loadPhotos(id: string) {
  photos.value = (await api.listAnimalPhotos(id)).filter((p) => p.owner_kind === 'animal')
}

watch(
  () => props.id,
  async (id, _previous, onCleanup) => {
    let stale = false
    onCleanup(() => {
      stale = true
    })
    loading.value = true
    animal.value = null
    error.value = ''
    try {
      const a = await api.getAnimalById(id)
      if (stale) return
      animal.value = a
      fill(a)
      const images = await api.listAnimalPhotos(id)
      if (!stale) photos.value = images.filter((p) => p.owner_kind === 'animal')
    } catch (e) {
      if (!stale) error.value = (e as Error).message
    } finally {
      if (!stale) loading.value = false
    }
  },
  { immediate: true },
)

const canSave = computed(() => form.value.name.trim().length > 0 && !!form.value.rescued_at && !busy.value)

async function save() {
  busy.value = true
  error.value = ''
  const body: AnimalInput = { ...form.value, name: form.value.name.trim(), traits: { ...form.value.traits } }
  try {
    const a = await api.updateAnimal(props.id, body)
    saved.value = JSON.stringify(form.value)
    router.push({ name: 'animal', params: { slug: a.slug } })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

async function onFiles(ev: Event) {
  const input = ev.target as HTMLInputElement
  const files = [...(input.files ?? [])]
  input.value = ''
  if (!files.length) return
  error.value = ''
  try {
    for (const [i, file] of files.entries()) {
      uploading.value = files.length > 1 ? `Enviando ${i + 1} de ${files.length}…` : 'Enviando…'
      const { blob } = await prepareUpload(file)
      await api.uploadPhoto(blob, 'animal', props.id)
    }
    flash(files.length > 1 ? 'Fotos adicionadas!' : 'Foto adicionada!')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    uploading.value = ''
    await loadPhotos(props.id)
  }
}

async function photoAction(action: () => Promise<unknown>, msg: string) {
  error.value = ''
  try {
    await action()
    flash(msg)
  } catch (e) {
    error.value = (e as Error).message
  }
  await loadPhotos(props.id)
}
const makeCover = (p: PhotoAdmin) =>
  photoAction(() => api.updatePhoto(p.id, { is_cover: true }), 'Nova capa!')
async function removePhoto(p: PhotoAdmin) {
  const ok = await ask({
    title: 'Excluir esta foto?',
    message: 'Dá para restaurar pela Lixeira por 30 dias.',
    confirm: 'Excluir',
    danger: true,
  })
  if (!ok) return
  photoAction(() => api.deletePhoto(p.id), 'Foto excluída.')
}

async function removeAnimal() {
  if (!animal.value) return
  const ok = await ask({
    title: `Excluir ${animal.value.name}?`,
    message: 'Some do site, mas dá para restaurar pela Lixeira por 30 dias.',
    confirm: 'Excluir',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteAnimal(props.id)
    saved.value = JSON.stringify(form.value)
    router.replace('/admin')
  } catch (e) {
    error.value = (e as Error).message
  }
}

const back = computed(() =>
  animal.value ? { name: 'animal', params: { slug: animal.value.slug } } : { name: 'admin' },
)
</script>

<template>
  <BackLink :to="back" />
  <h1>Editar <span class="script">{{ animal?.name ?? '' }}</span></h1>

  <FormSkeleton v-if="loading" :fields="6" />
  <p v-else-if="!animal" class="empty">{{ error }}</p>
  <template v-else>
    <section class="card box">
      <div class="photos-head">
        <h2>Fotos</h2>
        <label class="btn small" :class="{ disabled: !!uploading }">
          <PhUploadSimple aria-hidden="true" />{{ uploading || 'Adicionar' }}
          <input
            type="file"
            accept="image/*,.heic,.heif"
            multiple
            class="visually-hidden"
            :disabled="!!uploading"
            @change="onFiles"
          />
        </label>
      </div>
      <p v-if="!photos.length" class="muted small">Sem fotos ainda. Elas aparecem para todos.</p>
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

    <form class="card box" @submit.prevent="canSave && save()">
      <AnimalFields v-model="form" />

      <p class="muted small">Status: {{ statusLabel[animal.status] }}. Ele muda pela linha do tempo.</p>

      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn block" :disabled="!canSave">
        {{ busy ? 'Salvando…' : 'Salvar' }}
      </button>
    </form>

    <button type="button" class="danger" @click="removeAnimal">
      <PhTrash aria-hidden="true" />Excluir {{ animal.name }}
    </button>
  </template>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.box {
  padding: 1rem;
  margin-bottom: 1rem;
  max-width: 640px;
}
.small {
  font-size: 0.85rem;
}
.photos-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.photos-head h2 {
  margin: 0;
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
.danger {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  background: none;
  border: none;
  color: var(--error);
  font: 700 0.9rem var(--font-body);
  cursor: pointer;
  min-height: 44px;
}
</style>
