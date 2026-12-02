<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { todayISO } from '@/lib/format'
import { resizeImage } from '@/lib/image'
import { eventIcon, eventLabel, statusLabel, statusOrder } from '@/lib/labels'
import { api } from '@/services/api'
import type { Dog, DogStatus, TimelineEntry, TimelineEventType } from '@/types/models'

const props = defineProps<{ dog: Dog }>()
const emit = defineEmits<{ saved: [entry: TimelineEntry]; close: [] }>()

const types: TimelineEventType[] = [
  'vet',
  'medication',
  'update',
  'foster_change',
  'adoption',
  'rescue',
  'death',
]
const impliedStatus: Partial<Record<TimelineEventType, DogStatus>> = {
  adoption: 'adopted',
  death: 'deceased',
  foster_change: 'in_foster',
  rescue: 'rescued',
}

const type = ref<TimelineEventType>('update')
const date = ref(todayISO())
const text = ref('')
const photoUrl = ref<string | null>(null)
const changeStatus = ref(false)
const newStatus = ref<DogStatus>(props.dog.status)
const busy = ref(false)
const processingPhoto = ref(false)
const error = ref('')

watch(type, (t) => {
  const s = impliedStatus[t]
  if (s && s !== props.dog.status) {
    changeStatus.value = true
    newStatus.value = s
  }
})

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
  if (!canSave.value) return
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
  <div class="backdrop" @click.self="emit('close')">
    <form class="sheet" @submit.prevent="save" aria-labelledby="add-title">
      <div class="grab" aria-hidden="true"></div>
      <h2 id="add-title">Novo registro · {{ dog.name }}</h2>

      <div class="types" role="radiogroup" aria-label="Tipo">
        <button
          v-for="t in types"
          :key="t"
          type="button"
          role="radio"
          :aria-checked="type === t"
          class="type"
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
          placeholder="Ex.: Consulta de retorno, tudo ok!"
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

      <p v-if="error" class="error">{{ error }}</p>

      <div class="actions">
        <button type="button" class="btn ghost" @click="emit('close')">Cancelar</button>
        <button type="submit" class="btn" :disabled="!canSave">{{ busy ? 'Salvando…' : 'Salvar' }}</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.backdrop {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: rgba(63, 42, 31, 0.45);
  display: flex;
  align-items: flex-end;
  justify-content: center;
}
.sheet {
  width: 100%;
  max-width: 560px;
  max-height: 92vh;
  overflow-y: auto;
  background: var(--paper);
  border-radius: 24px 24px 0 0;
  padding: 0.75rem 1rem calc(1rem + env(safe-area-inset-bottom));
  animation: up 0.2s ease-out;
}
@media (min-width: 600px) {
  .backdrop {
    align-items: center;
  }
  .sheet {
    border-radius: 24px;
  }
}
@keyframes up {
  from {
    transform: translateY(40px);
    opacity: 0;
  }
}
.grab {
  width: 44px;
  height: 5px;
  border-radius: 3px;
  background: var(--line);
  margin: 0 auto 0.75rem;
}
.types {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-bottom: 0.9rem;
}
.type {
  display: inline-flex;
  gap: 0.3rem;
  align-items: center;
  border: 2px solid var(--line);
  background: #fff;
  border-radius: 999px;
  padding: 0.35rem 0.75rem;
  font: 600 0.9rem var(--font-head);
  color: var(--ink);
  cursor: pointer;
  min-height: 40px;
}
.type.on {
  border-color: var(--green);
  background: var(--green);
  color: #fff;
}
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
.actions {
  display: grid;
  grid-template-columns: 1fr 2fr;
  gap: 0.6rem;
  margin-top: 1rem;
}
.error {
  color: var(--pink);
  font-weight: 700;
}
.small {
  font-size: 0.85rem;
}
</style>
