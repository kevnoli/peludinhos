<script setup lang="ts">
import './photoForm.css'
import { PhTrash } from '@/lib/icons'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import AnimalFields from '@/components/AnimalFields.vue'
import PhotoEditor from '@/components/PhotoEditor.vue'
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
    traits: [...a.traits],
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
  const body: AnimalInput = { ...form.value, name: form.value.name.trim(), traits: [...form.value.traits] }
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
    <PhotoEditor
      class="photo-form-box"
      :photos="photos"
      :uploading="uploading"
      @files="onFiles"
      @error="error = $event"
      @success="flash"
      @refresh="loadPhotos(props.id)"
    />

    <form class="card photo-form-box" @submit.prevent="canSave && save()">
      <AnimalFields v-model="form" />

      <p class="muted photo-form-note">
        Status: {{ statusLabel[animal.status] }}. Ele muda pela linha do tempo.
      </p>

      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn block" :disabled="!canSave">
        {{ busy ? 'Salvando…' : 'Salvar' }}
      </button>
    </form>

    <button type="button" class="photo-form-delete" @click="removeAnimal">
      <PhTrash aria-hidden="true" />Excluir {{ animal.name }}
    </button>
  </template>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>
