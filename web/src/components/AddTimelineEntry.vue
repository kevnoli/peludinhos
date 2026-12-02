<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { todayISO } from '@/lib/format'
import { resizeImage } from '@/lib/image'
import { eventIcon, eventLabel, statusLabel, statusOrder } from '@/lib/labels'
import BottomSheet from '@/components/BottomSheet.vue'
import { api } from '@/services/api'
import type { Dog, DogStatus, TimelineEntry, TimelineEventType } from '@/types/models'

const props = defineProps<{ dog: Dog }>()
const emit = defineEmits<{ saved: [entry: TimelineEntry]; close: [] }>()

// "Reencontrado" only makes sense for a missing dog, "Desaparecimento" for one that isn't.
const isMissing = props.dog.status === 'missing'
const types: TimelineEventType[] = [
  ...(isMissing ? (['found'] as const) : []),
  'vet',
  'medication',
  'update',
  'foster_change',
  'adoption',
  ...(isMissing ? [] : (['missing'] as const)),
  'rescue',
  'death',
]
const impliedStatus: Partial<Record<TimelineEventType, DogStatus>> = {
  adoption: 'adopted',
  death: 'deceased',
  foster_change: 'in_foster',
  rescue: 'rescued',
  missing: 'missing',
  // Found: back to its foster home if it had one; the admin can change it.
  found: props.dog.foster_id ? 'in_foster' : 'rescued',
}

const placeholders: Partial<Record<TimelineEventType, string>> = {
  missing: 'Ex.: Fugiu do LT ontem à noite, visto perto da praça',
  found: 'Ex.: Encontrado por uma vizinha, está bem!',
}

const type = ref<TimelineEventType>(isMissing ? 'found' : 'update')
const date = ref(todayISO())
const text = ref('')
const photoUrl = ref<string | null>(null)
const changeStatus = ref(false)
const newStatus = ref<DogStatus>(props.dog.status)
const busy = ref(false)
const processingPhoto = ref(false)
const error = ref('')

watch(
  type,
  (t) => {
    const s = impliedStatus[t]
    if (s && s !== props.dog.status) {
      changeStatus.value = true
      newStatus.value = s
    }
  },
  { immediate: true },
)

const canSave = computed(() => text.value.trim().length > 0 && !busy.value && !processingPhoto.value)

async function onPhoto(ev: Event) {
  const file = (ev.target as HTMLInputElement).files?.[0]
  if (!file) return
  processingPhoto.value = true
  try {
    const { dataUrl } = await resizeImage(file)
    photoUrl.value = dataUrl
  } catch {
    error.value = 'Não foi possível ler a foto.'
  } finally {
    processingPhoto.value = false
  }
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    const entry = await api.addTimelineEntry({
      dog_id: props.dog.id,
      date: date.value,
      type: type.value,
      text: text.value.trim(),
      photo_url: photoUrl.value,
      new_status: changeStatus.value && newStatus.value !== props.dog.status ? newStatus.value : null,
    })
    emit('saved', entry)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="`Novo registro · ${dog.name}`"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    @submit="save"
    @close="emit('close')"
  >
    <div class="choices" role="radiogroup" aria-label="Tipo">
      <button
        v-for="t in types"
        :key="t"
        type="button"
        role="radio"
        :aria-checked="type === t"
        class="choice"
        :class="{ on: type === t }"
        @click="type = t"
      >
        <span aria-hidden="true">{{ eventIcon[t] }}</span>{{ eventLabel[t] }}
      </button>
    </div>

    <label class="field">
      <span>O que aconteceu?</span>
      <textarea
        v-model="text"
        rows="3"
        :placeholder="placeholders[type] ?? 'Ex.: Consulta de retorno, tudo ok!'"
        autofocus
      ></textarea>
    </label>

    <div class="row">
      <label class="field">
        <span>Data</span>
        <input type="date" v-model="date" :max="todayISO()" required />
      </label>
      <label class="field">
        <span>Foto (opcional)</span>
        <input type="file" accept="image/*" @change="onPhoto" />
      </label>
    </div>
    <p v-if="processingPhoto" class="muted small">Redimensionando foto…</p>
    <img v-if="photoUrl" :src="photoUrl" alt="Prévia da foto" class="preview" />

    <label class="check">
      <input type="checkbox" v-model="changeStatus" />
      <span>Atualizar status (agora: {{ statusLabel[dog.status] }})</span>
    </label>
    <select v-if="changeStatus" v-model="newStatus" aria-label="Novo status">
      <option v-for="s in statusOrder" :key="s" :value="s">{{ statusLabel[s] }}</option>
    </select>
  </BottomSheet>
</template>

<style scoped>
.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
}
.row input[type='file'] {
  font-size: 0.8rem;
  padding: 0.5rem;
}
.preview {
  width: 100%;
  max-height: 200px;
  object-fit: cover;
  border-radius: 12px;
  margin-bottom: 0.8rem;
}
.check {
  display: flex;
  gap: 0.5rem;
  align-items: center;
  margin-bottom: 0.5rem;
  font-weight: 600;
}
.check input {
  width: 22px;
  min-height: 22px;
  height: 22px;
}
.small {
  font-size: 0.85rem;
}
</style>
