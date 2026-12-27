<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import PersonFieldsInput from '@/components/PersonFieldsInput.vue'
import { normalizeWhatsapp, type PersonField } from '@/lib/people'
import { api } from '@/services/api'
import { ApiError } from '@/services/errors'
import type { ID, Person, PersonListItem } from '@/types/models'

/** New person, or edit one. Only the name is required; adoption asks for the rest (spec §5). */
const props = defineProps<{ person?: Person; people?: PersonListItem[] }>()
const emit = defineEmits<{ saved: [person: Person]; close: []; existing: [id: ID] }>()

const fields: PersonField[] = [
  'full_name',
  'whatsapp',
  'cpf',
  'cep',
  'street',
  'number',
  'complement',
  'neighborhood',
  'city',
  'notes',
]
const form = reactive<Record<string, string>>(
  Object.fromEntries(
    fields.map((f) => [
      f,
      f === 'cpf' ? '' : String((props.person as Record<string, unknown> | undefined)?.[f] ?? ''),
    ]),
  ),
)
const busy = ref(false)
const error = ref('')
const existingId = ref<ID | null>(null)

const duplicate = computed(() => {
  const w = form.whatsapp ? normalizeWhatsapp(form.whatsapp) : ''
  return w ? props.people?.find((p) => p.whatsapp === w && p.id !== props.person?.id) : undefined
})

async function save() {
  busy.value = true
  error.value = ''
  existingId.value = null
  const body = Object.fromEntries(fields.map((f) => [f, form[f].trim()]))
  // CPF: blank keeps the one on file when editing.
  if (!body.cpf) delete body.cpf
  try {
    const p = props.person
      ? await api.updatePerson(props.person.id, body)
      : await api.createPerson({ ...body, full_name: body.full_name })
    emit('saved', p)
  } catch (e) {
    error.value = (e as Error).message
    if (e instanceof ApiError && e.status === 409) existingId.value = (e.detail?.person_id as ID) ?? null
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="person ? 'Editar pessoa' : 'Nova pessoa'"
    :can-save="!!form.full_name.trim() && !busy"
    :busy="busy"
    :error="error"
    @submit="save"
    @close="emit('close')"
  >
    <p class="hint-public">Só admins veem.</p>
    <PersonFieldsInput :fields="fields" :model="form" />
    <p v-if="person?.cpf_masked" class="muted small compact">
      CPF atual: {{ person.cpf_masked }}. Deixe em branco para manter.
    </p>
    <p v-if="duplicate" class="muted small compact">
      Esse WhatsApp já está cadastrado para {{ duplicate.full_name }}.
    </p>
    <button
      v-if="existingId"
      type="button"
      class="btn small compact ghost"
      @click="emit('existing', existingId)"
    >
      Abrir o cadastro existente
    </button>
  </BottomSheet>
</template>

<style scoped>
.hint-public {
  margin: 0 0 0.6rem;
}
</style>
