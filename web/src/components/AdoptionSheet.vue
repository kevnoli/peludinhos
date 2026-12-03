<script setup lang="ts">
import { computed, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import PersonPicker from '@/components/PersonPicker.vue'
import { article } from '@/lib/animal'
import { todayISO } from '@/lib/format'
import { api } from '@/services/api'
import { ApiError } from '@/services/errors'
import type { Animal, ID } from '@/types/models'

/** "Registrar adoção" (spec §5): person, date, term and consent, in one step. */
const props = defineProps<{ animal: Animal }>()
const emit = defineEmits<{ saved: []; close: [] }>()

const picker = ref<InstanceType<typeof PersonPicker> | null>(null)
const personReady = ref(false)
const date = ref(todayISO())
const termSigned = ref(false)
const termFile = ref<File | null>(null)
const termId = ref<ID | null>(null)
const notes = ref('')
const consent = ref(false)
const busy = ref(false)
const error = ref('')

const minDate = computed(() => props.animal.current_stay?.since.slice(0, 10))
const canSave = computed(() => personReady.value && consent.value && !!date.value && !busy.value)

function onTerm(ev: Event) {
  termFile.value = (ev.target as HTMLInputElement).files?.[0] ?? null
  termId.value = null
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    const personId = await picker.value!.resolve()
    if (termSigned.value && termFile.value && !termId.value)
      termId.value = (await api.uploadTerm(termFile.value)).id
    await api.registerAdoption(props.animal.id, {
      person_id: personId,
      adopted_at: date.value,
      consent: consent.value,
      term_signed: termSigned.value,
      term_file_id: termSigned.value ? termId.value : null,
      notes: notes.value.trim(),
    })
    emit('saved')
  } catch (e) {
    const missing = e instanceof ApiError ? (e.detail?.missing as string[] | undefined) : undefined
    if (missing) picker.value?.markMissing(missing)
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="`Registrar adoção · ${animal.name}`"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    submit-label="Registrar adoção"
    @submit="save"
    @close="emit('close')"
  >
    <PersonPicker ref="picker" v-model:ready="personReady" label="Adotante" adopter />

    <label class="field">
      <span>Data da adoção</span>
      <input v-model="date" type="date" :min="minDate" :max="todayISO()" required />
    </label>

    <label class="check">
      <input v-model="termSigned" type="checkbox" />
      <span>Termo de adoção assinado</span>
    </label>
    <label v-if="termSigned" class="field">
      <span>Arquivo do termo (opcional) <span class="hint-public">Só admins veem.</span></span>
      <input type="file" accept="application/pdf,image/*,.heic,.heif" @change="onTerm" />
    </label>

    <label class="field">
      <span>Observações <span class="hint-public">Só admins veem.</span></span>
      <textarea v-model="notes" rows="2"></textarea>
    </label>

    <label class="check">
      <input v-model="consent" type="checkbox" required />
      <span>A pessoa concorda que os dados fiquem guardados para o acompanhamento da adoção.</span>
    </label>
    <p class="muted small">
      A linha do tempo ganha um registro público "Adotad{{ article(animal) }}!", sem o nome de quem adotou.
    </p>
  </BottomSheet>
</template>

<style scoped>
.check {
  display: flex;
  gap: 0.5rem;
  align-items: flex-start;
  margin-bottom: 0.8rem;
  font-weight: 700;
}
.check input {
  flex: none;
  width: 22px;
  min-height: 22px;
  height: 22px;
}
.small {
  font-size: 0.85rem;
}
</style>
