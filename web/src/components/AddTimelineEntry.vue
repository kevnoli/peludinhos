<script setup lang="ts">
import { PhGlobe, PhLock } from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { todayISO } from '@/lib/format'
import { prepareUpload } from '@/lib/image'
import { eventIcon, eventLabel, flowStatuses, statusLabel, statusOrder } from '@/lib/labels'
import { api } from '@/services/api'
import type { Animal, AnimalStatus, TimelineEntry, TimelineEventType } from '@/types/models'

const props = defineProps<{ animal: Animal }>()
const emit = defineEmits<{ saved: [entry: TimelineEntry]; close: []; flow: [flow: 'adoption' | 'foster'] }>()

// "Reencontrado" only makes sense for a missing animal, "Desaparecimento" for one that isn't.
// "Adoção" and "Mudança de LT" open their own flows instead (spec §5); an adopted
// or deceased animal can't start either.
const isMissing = props.animal.status === 'missing'
const canStartFlow = !['adopted', 'deceased'].includes(props.animal.status)
const types: TimelineEventType[] = [
  ...(isMissing ? (['found'] as const) : []),
  'vet',
  'medication',
  'update',
  ...(canStartFlow ? (['adoption', 'foster_change'] as const) : []),
  ...(isMissing ? [] : (['missing'] as const)),
  'rescue',
  'death',
]
const flows: Partial<Record<TimelineEventType, 'adoption' | 'foster'>> = {
  adoption: 'adoption',
  foster_change: 'foster',
}
function pick(t: TimelineEventType) {
  const flow = flows[t]
  if (flow) emit('flow', flow)
  else type.value = t
}
// An adopted animal only leaves Adotado through devolução or Óbito.
const statuses: AnimalStatus[] =
  props.animal.status === 'adopted' ? ['deceased'] : statusOrder.filter((s) => !flowStatuses.includes(s))

const impliedStatus: Partial<Record<TimelineEventType, AnimalStatus>> = {
  death: 'deceased',
  rescue: 'rescued',
  missing: 'missing',
  found: 'rescued',
}

const placeholders: Partial<Record<TimelineEventType, string>> = {
  missing: 'Ex.: Fugiu do LT ontem à noite, visto perto da praça',
  found: 'Ex.: Encontrado por uma vizinha, está bem!',
}

const type = ref<TimelineEventType>(isMissing ? 'found' : 'update')
const date = ref(todayISO())
const text = ref('')
const isPublic = ref(true)
const photo = ref<{ blob: Blob; preview: string } | null>(null)
const changeStatus = ref(false)
const newStatus = ref<AnimalStatus>(
  statuses.includes(props.animal.status) ? props.animal.status : statuses[0],
)
const busy = ref(false)
const processingPhoto = ref(false)
const error = ref('')

watch(
  type,
  (t) => {
    const s = impliedStatus[t]
    if (s && s !== props.animal.status && statuses.includes(s)) {
      changeStatus.value = true
      newStatus.value = s
    }
  },
  { immediate: true },
)

const canSave = computed(
  () => (text.value.trim().length > 0 || !!photo.value) && !busy.value && !processingPhoto.value,
)

async function onPhoto(ev: Event) {
  const file = (ev.target as HTMLInputElement).files?.[0]
  if (!file) return
  processingPhoto.value = true
  photo.value = await prepareUpload(file)
  processingPhoto.value = false
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    const uploaded = photo.value ? await api.uploadPhoto(photo.value.blob, 'timeline', props.animal.id) : null
    const entry = await api.addTimelineEntry({
      animal_id: props.animal.id,
      occurred_at: date.value,
      type: type.value,
      text: text.value.trim(),
      is_public: isPublic.value,
      photo_id: uploaded?.id ?? null,
      new_status: changeStatus.value && newStatus.value !== props.animal.status ? newStatus.value : null,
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
    :title="`Novo registro · ${animal.name}`"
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
        @click="pick(t)"
      >
        <component :is="eventIcon[t]" aria-hidden="true" />{{ eventLabel[t] }}
      </button>
    </div>

    <div class="seg" role="radiogroup" aria-label="Quem vê">
      <button
        type="button"
        role="radio"
        :aria-checked="isPublic"
        :class="{ on: isPublic }"
        @click="isPublic = true"
      >
        <PhGlobe aria-hidden="true" />Público
      </button>
      <button
        type="button"
        role="radio"
        :aria-checked="!isPublic"
        :class="{ on: !isPublic }"
        @click="isPublic = false"
      >
        <PhLock aria-hidden="true" />Só admin
      </button>
    </div>

    <label class="field">
      <span>
        O que aconteceu?
        <span class="hint-public">{{
          isPublic ? 'Aparece para todos, como escrito.' : 'Só admins veem.'
        }}</span>
      </span>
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
        <input type="file" accept="image/*,.heic,.heif" @change="onPhoto" />
      </label>
    </div>
    <p v-if="processingPhoto" class="muted small">Preparando foto…</p>
    <img v-if="photo?.preview" :src="photo.preview" alt="Prévia da foto" class="preview" />
    <p v-else-if="photo" class="muted small">Foto pronta para enviar.</p>

    <label class="check">
      <input type="checkbox" v-model="changeStatus" />
      <span>Atualizar status (agora: {{ statusLabel[animal.status] }})</span>
    </label>
    <select v-if="changeStatus" v-model="newStatus" aria-label="Novo status">
      <option v-for="s in statuses" :key="s" :value="s">{{ statusLabel[s] }}</option>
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
.seg {
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: var(--cream);
  border-radius: 999px;
  padding: 4px;
  margin-bottom: 0.9rem;
}
.seg button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.3rem;
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 40px;
  font: 600 0.95rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.seg button.on {
  background: var(--green);
  color: #fff;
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
  font-weight: 700;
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
