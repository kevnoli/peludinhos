<script setup lang="ts">
import { PhUserPlus, PhX } from '@/lib/icons'
import { computed, reactive, ref, watch } from 'vue'
import PersonFieldsInput from '@/components/PersonFieldsInput.vue'
import {
  adopterFields,
  badgeLabel,
  fosterFields,
  normalizeWhatsapp,
  isCpf,
  onlyDigits,
  whatsappDisplay,
  uniqueBadges,
  type PersonField,
} from '@/lib/people'
import { api } from '@/services/api'
import { ApiError } from '@/services/errors'
import type { ID, PersonListItem } from '@/types/models'

/**
 * Pick an existing person or create one inline (spec §5). An adopter must have
 * name, CPF, full address and WhatsApp: whatever is missing is asked here and
 * saved by `resolve()`, which the parent calls before sending its flow, so a
 * retry never creates the person twice.
 */
const props = defineProps<{ label: string; adopter?: boolean; exclude?: ID[] }>()
const ready = defineModel<boolean>('ready', { default: false })

const required = computed<PersonField[]>(() => (props.adopter ? adopterFields : fosterFields))
const people = ref<PersonListItem[]>([])
const query = ref('')
const selected = ref<PersonListItem | null>(null)
const creating = ref(false)
const createdId = ref<ID | null>(null)
const missing = ref<PersonField[]>([])
const loadingPerson = ref(false)
const note = ref('')
const form = reactive<Record<string, string>>({})
const byCpf = ref<PersonListItem | null>(null)

api.listPeople().then((list) => (people.value = list))

const fold = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const eligible = (p: PersonListItem) => !p.anonymized_at && !props.exclude?.includes(p.id)
const matches = computed(() => {
  const q = fold(query.value.trim())
  const digits = onlyDigits(query.value)
  const pool = people.value.filter(eligible)
  const found = q
    ? pool.filter((p) => fold(p.full_name).includes(q) || (digits.length >= 4 && p.whatsapp.includes(digits)))
    : pool
  return found.slice(0, 5)
})

// A full CPF (11 digits) is looked up by its hash on the server.
watch(query, async (q) => {
  byCpf.value = null
  const d = onlyDigits(q)
  if (!isCpf(d) || q.replace(/[\d.\-\s]/g, '')) return
  const p = await api.findPersonByCpf(d).catch(() => null)
  if (onlyDigits(query.value) === d && p && eligible(p)) byCpf.value = p
})

const duplicateWhatsapp = computed(() => {
  if (!creating.value || !form.whatsapp) return null
  const w = normalizeWhatsapp(form.whatsapp)
  return people.value.find((p) => eligible(p) && p.whatsapp && p.whatsapp === w) ?? null
})

async function select(p: PersonListItem) {
  clear()
  selected.value = p
  query.value = ''
  if (props.adopter) {
    loadingPerson.value = true
    try {
      const detail = await api.getPerson(p.id)
      missing.value = adopterFields.filter((f) => detail.missing_for_adoption.includes(f))
    } finally {
      loadingPerson.value = false
    }
  } else {
    missing.value = p.whatsapp ? [] : ['whatsapp']
  }
}

function startNew() {
  selected.value = null
  creating.value = true
  note.value = ''
  missing.value = []
  const q = query.value.trim()
  form.full_name = /\d/.test(q) ? '' : q
  form.cpf = onlyDigits(q).length === 11 ? q : ''
  query.value = ''
}

function clear() {
  createdId.value = null
  for (const k of Object.keys(form)) delete form[k]
  selected.value = null
  creating.value = false
  missing.value = []
  note.value = ''
}

const shown = computed<PersonField[]>(() => (creating.value ? required.value : missing.value))
watch(
  [selected, creating, shown, form, loadingPerson],
  () => {
    ready.value =
      !loadingPerson.value &&
      (!!selected.value || creating.value) &&
      shown.value.every((f) => (form[f] ?? '').trim() !== '')
  },
  { immediate: true, deep: true },
)

function filled(fields: PersonField[]) {
  return Object.fromEntries(fields.filter((f) => form[f]?.trim()).map((f) => [f, form[f].trim()]))
}

/** Creates or completes the person; returns their id. */
async function resolve(): Promise<ID> {
  if (selected.value) {
    if (missing.value.length) await api.updatePerson(selected.value.id, filled(missing.value))
    return selected.value.id
  }
  if (createdId.value) {
    await api.updatePerson(createdId.value, filled(required.value))
    return createdId.value
  }
  try {
    const p = await api.createPerson({ full_name: form.full_name.trim(), ...filled(required.value) })
    createdId.value = p.id
    return p.id
  } catch (e) {
    const id = e instanceof ApiError && e.status === 409 ? (e.detail?.person_id as ID | undefined) : undefined
    if (!id || props.exclude?.includes(id)) throw e
    // Same CPF already on file: use that person instead of a duplicate.
    const existing = await api.getPerson(id)
    await select({
      id,
      full_name: existing.full_name,
      whatsapp: existing.whatsapp,
      neighborhood: existing.neighborhood,
      cpf_masked: existing.cpf_masked,
      anonymized_at: existing.anonymized_at,
      badges: [],
    })
    note.value = `Esse CPF já está cadastrado: selecionamos o cadastro de ${existing.full_name}. Confira e salve de novo.`
    throw new Error('Esse CPF já está cadastrado.')
  }
}

/** The API said these adopter fields are missing (422): ask for them. */
function markMissing(fields: string[]) {
  if (selected.value) missing.value = adopterFields.filter((f) => fields.includes(f))
}

defineExpose({ resolve, markMissing })
</script>

<template>
  <fieldset class="picker">
    <legend>{{ label }}</legend>

    <div v-if="selected" class="chosen">
      <div>
        <strong>{{ selected.full_name }}</strong>
        <div class="muted small compact">
          {{ selected.whatsapp ? whatsappDisplay(selected.whatsapp) : 'Sem WhatsApp' }}
          <template v-if="selected.badges.length">
            · {{ uniqueBadges(selected.badges).map(badgeLabel).join(' · ') }}</template
          >
        </div>
      </div>
      <button type="button" class="icon" aria-label="Trocar pessoa" @click="clear"><PhX /></button>
    </div>

    <template v-else-if="!creating">
      <input
        v-model="query"
        type="search"
        placeholder="Buscar por nome, WhatsApp ou CPF"
        aria-label="Buscar pessoa"
      />
      <ul v-if="matches.length || byCpf" class="results">
        <li v-if="byCpf">
          <button type="button" @click="select(byCpf)">
            <strong>{{ byCpf.full_name }}</strong> <span class="muted small compact"
              >CPF {{ byCpf.cpf_masked }}</span
            >
          </button>
        </li>
        <li v-for="p in matches" :key="p.id">
          <button type="button" @click="select(p)">
            <strong>{{ p.full_name }}</strong>
            <span class="muted small compact">
              {{ p.whatsapp ? whatsappDisplay(p.whatsapp) : '' }}
              <template v-if="p.badges.length">
                · {{ uniqueBadges(p.badges).map(badgeLabel).join(' · ') }}</template
              >
            </span>
          </button>
        </li>
      </ul>
      <button type="button" class="btn small compact ghost new" @click="startNew">
        <PhUserPlus aria-hidden="true" />Nova pessoa
      </button>
    </template>

    <div v-else class="chosen">
      <strong>Nova pessoa</strong>
      <button type="button" class="icon" aria-label="Cancelar nova pessoa" @click="clear"><PhX /></button>
    </div>

    <div v-if="loadingPerson" role="status" aria-label="Carregando">
      <span class="sk sk-line" style="width: 60%" aria-hidden="true"></span>
      <span class="sk sk-input" aria-hidden="true"></span>
    </div>
    <p v-if="note" class="muted small compact">{{ note }}</p>
    <p v-if="selected && shown.length" class="muted small compact">
      Para registrar a adoção, complete os dados de {{ selected.full_name }}:
    </p>
    <PersonFieldsInput v-if="shown.length" :fields="shown" :model="form" required />
    <p v-if="duplicateWhatsapp" class="warn small compact">
      Esse WhatsApp já está cadastrado para {{ duplicateWhatsapp.full_name }}.
      <button type="button" class="link" @click="select(duplicateWhatsapp)">Usar esse cadastro</button>
    </p>
  </fieldset>
</template>

<style scoped>
.picker {
  border: none;
  padding: 0;
  margin: 0 0 0.9rem;
  min-width: 0;
}
legend {
  font-weight: 700;
  font-size: 0.9rem;
  margin-bottom: 0.3rem;
  padding: 0;
}
.results {
  list-style: none;
  margin: 0.4rem 0 0;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
  overflow: hidden;
}
.results li + li {
  border-top: 1px dashed var(--line);
}
.results button {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  width: 100%;
  padding: 0.55rem 0.8rem;
  border: none;
  background: none;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;
}
.new {
  margin-top: 0.5rem;
}
.chosen {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
  padding: 0.55rem 0.8rem;
  border-radius: 12px;
  background: var(--cream);
  margin-bottom: 0.6rem;
}
.icon {
  border: none;
  background: none;
  font-size: 1.2rem;
  color: var(--muted);
  cursor: pointer;
  min-width: 44px;
  min-height: 44px;
}
.warn {
  margin: -0.4rem 0 0.8rem;
}
.link {
  border: none;
  background: none;
  padding: 0;
  font: inherit;
  font-weight: 700;
  color: var(--green-dark);
  text-decoration: underline;
  cursor: pointer;
}
</style>
