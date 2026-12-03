<script setup lang="ts">
import { computed, ref } from 'vue'
import AnimalFields from '@/components/AnimalFields.vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { emptyAnimalInput } from '@/lib/animal'
import { prepareUpload } from '@/lib/image'
import { flowStatuses, statusLabel, statusOrder } from '@/lib/labels'
import { api } from '@/services/api'
import type { Animal, AnimalStatus } from '@/types/models'

const emit = defineEmits<{ close: []; saved: [animal: Animal] }>()
const form = ref(emptyAnimalInput())
const status = ref<AnimalStatus>('rescued')
const files = ref<File[]>([])
const created = ref<Animal | null>(null)
const busy = ref(false)
const error = ref('')
const startStatuses = statusOrder.filter((value) => !flowStatuses.includes(value))
const canSave = computed(() => !!created.value || (!!form.value.name.trim() && !!form.value.rescued_at))

function selectPhotos(event: Event) {
  const input = event.target as HTMLInputElement
  files.value = [...(input.files ?? [])]
  error.value = ''
}

function close() {
  if (created.value) emit('saved', created.value)
  else emit('close')
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    const animal =
      created.value ??
      (await api.createAnimal({
        ...form.value,
        name: form.value.name.trim(),
        status: status.value,
      }))
    created.value = animal
    for (const file of files.value) {
      const { blob } = await prepareUpload(file)
      await api.uploadPhoto(blob, 'animal', animal.id)
      files.value = files.value.slice(1)
    }
    emit('saved', animal)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="created ? 'Fotos do animal' : 'Novo animal'"
    :submit-label="created ? (files.length ? 'Enviar fotos' : 'Concluir') : 'Cadastrar'"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    @submit="save"
    @close="close"
  >
    <template v-if="!created">
      <AnimalFields v-model="form" />
      <label class="field">
        <span>Status</span>
        <select v-model="status">
          <option v-for="value in startStatuses" :key="value" :value="value">
            {{ statusLabel[value] }}
          </option>
        </select>
      </label>
    </template>
    <p v-else class="muted">
      {{ created.name }} já foi cadastrado. Você pode reenviar as fotos pendentes ou concluir.
    </p>
    <label class="field">
      <span>Fotos (opcionais)</span>
      <input type="file" accept="image/*,.heic,.heif" multiple :disabled="busy" @change="selectPhotos" />
      <small class="hint-public">As fotos aparecem para todos.</small>
    </label>
  </BottomSheet>
</template>
