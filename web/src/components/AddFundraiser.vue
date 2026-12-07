<script setup lang="ts">
import { PhArrowCounterClockwise, PhCheckCircle, PhTrash } from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { moneyTypes } from '@/lib/animal'
import { ask, choose } from '@/lib/confirm'
import { dateShort, money, moneyInput, parseMoney } from '@/lib/format'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import { whatsappDisplay } from '@/lib/people'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { Animal, Fundraiser, FundraiserType } from '@/types/models'

/**
 * New request, or with `fundraiser`, edits it: fields, the amount raised, and
 * concluding or reopening it. With `animal`, a new request is tied to it;
 * otherwise the admin can pick one or leave it general.
 */
const props = defineProps<{ animal?: Animal | null; fundraiser?: Fundraiser | null }>()
const editing = props.fundraiser ?? null
/** `message`: what to tell the admin ("Pedido salvo!", "Pedido concluído."). */
const emit = defineEmits<{
  saved: [fundraiser: Fundraiser, message: string]
  deleted: [fundraiser: Fundraiser]
  close: []
}>()

const types: FundraiserType[] = ['vaquinha', 'medication', 'food', 'transport', 'foster']
const settings = useSettingsStore()

const type = ref<FundraiserType>(editing?.type ?? 'vaquinha')
const animalId = ref<string>(editing ? (editing.animal?.id ?? '') : (props.animal?.id ?? ''))
const title = ref(editing?.title ?? '')
// An existing title is the admin's own: never replace it with a suggestion.
const titleEdited = ref(!!editing)
const description = ref(editing?.description ?? '')
const goal = ref(editing?.goal_cents ? moneyInput(editing.goal_cents) : '')
const contactName = ref(editing?.contact_name ?? '')
const contactPhone = ref(editing?.contact_whatsapp ? whatsappDisplay(editing.contact_whatsapp) : '')
const raised = ref(moneyInput(editing?.raised_cents ?? 0))
const busy = ref(false)
const error = ref('')

const animals = ref<Animal[]>([])
if (!props.animal) {
  api.listAnimals().then((list) => {
    // Keep the request's own animal even if it was adopted since, so saving never unlinks it.
    animals.value = list.filter(
      (x) => (x.status !== 'adopted' && x.status !== 'deceased') || x.id === editing?.animal?.id,
    )
  })
}
const selectedAnimal = computed(
  () => props.animal ?? animals.value.find((a) => a.id === animalId.value) ?? null,
)

function suggestedTitle(t: FundraiserType, name?: string): string {
  const forAnimal = name ? ` para ${name}` : ''
  switch (t) {
    case 'vaquinha':
      return `Vaquinha${forAnimal}`
    case 'medication':
      return `Medicação${forAnimal}`
    case 'food':
      return `Ração${forAnimal}`
    case 'transport':
      return name ? `Carona para ${name}` : 'Precisamos de carona'
    case 'foster':
      return name ? `Lar temporário para ${name}` : 'Procuramos lar temporário'
  }
}
// Keep the title in sync with type/animal until the admin types their own.
watch(
  [type, selectedAnimal],
  ([t, d]) => {
    if (!titleEdited.value) title.value = suggestedTitle(t, d?.name)
  },
  { immediate: true },
)

const showGoal = computed(() => moneyTypes.includes(type.value))
// null = no money goal: no bar, no "Faltam" (spec §4). undefined = invalid input.
const goalCents = computed<number | null | undefined>(() => {
  if (!showGoal.value || !goal.value.trim()) return null
  const c = parseMoney(goal.value)
  return c && c > 0 ? c : undefined
})
// Requests that aren't money name who answers for them; empty = the adoption contact.
const defaultName = computed(() => settings.settings?.adoption_contact_name || 'Ana')
const defaultPhone = computed(() => {
  const p = settings.settings?.adoption_contact_phone
  return p ? whatsappDisplay(p) : '(77) 99999-0000'
})
// The amount raised only exists with a goal (spec §4). Empty counts as zero.
const showRaised = computed(() => !!editing && !!goalCents.value)
const raisedCents = computed(() => (raised.value.trim() ? parseMoney(raised.value) : 0))
const canSave = computed(
  () =>
    title.value.trim().length > 0 &&
    goalCents.value !== undefined &&
    (!showRaised.value || raisedCents.value !== null),
)

// Unsaved edits: compared with how the sheet opened, so undoing a change counts as no change.
const snapshot = () =>
  JSON.stringify([
    type.value,
    animalId.value,
    title.value,
    description.value,
    goal.value,
    contactName.value,
    contactPhone.value,
    raised.value,
  ])
const initial = snapshot()
const dirty = computed(() => snapshot() !== initial)

/** Saves the fields; null if it failed (the error shows in the sheet). */
async function persist(): Promise<Fundraiser | null> {
  error.value = ''
  try {
    const body = {
      animal_id: props.animal?.id ?? (animalId.value || null),
      type: type.value,
      title: title.value.trim(),
      description: description.value.trim(),
      goal_cents: goalCents.value ?? null,
      contact_name: showGoal.value ? '' : contactName.value.trim(),
      contact_whatsapp: showGoal.value ? null : contactPhone.value.trim() || null,
    }
    if (!editing) return await api.createFundraiser(body)
    // Sent only when changed, so "atualizado em" keeps meaning the amount was updated.
    const raisedChanged = showRaised.value && raisedCents.value !== (editing.raised_cents ?? 0)
    return await api.updateFundraiser(
      editing.id,
      raisedChanged ? { ...body, raised_cents: raisedCents.value! } : body,
    )
  } catch (e) {
    error.value = (e as Error).message
    return null
  }
}

async function save() {
  busy.value = true
  const saved = await persist()
  busy.value = false
  if (saved) emit('saved', saved, editing ? 'Pedido salvo!' : 'Pedido publicado!')
}

// Concluir / Reabrir: with unsaved edits, ask whether to keep them first.
async function toggleStatus() {
  if (!editing || busy.value) return
  const closing = editing.status === 'open'
  const verb = closing ? 'concluir' : 'reabrir'
  const effect = closing
    ? 'Concluído, ele deixa de aparecer como aberto no site.'
    : 'Reaberto, ele volta a aparecer como aberto no site.'
  let saveFirst = false
  if (dirty.value) {
    const choice = await choose({
      title: `${closing ? 'Concluir' : 'Reabrir'} com alterações não salvas?`,
      message: `Há alterações neste pedido que ainda não foram salvas. ${effect}`,
      confirm: `Salvar e ${verb}`,
      alternative: `Descartar e ${verb}`,
      cancel: 'Voltar',
    })
    if (choice === 'cancel') return
    saveFirst = choice === 'confirm'
  } else {
    const ok = await ask({
      title: `${closing ? 'Concluir' : 'Reabrir'} "${editing.title}"?`,
      message: closing ? `${effect} Dá para reabrir depois.` : effect,
      confirm: closing ? 'Concluir' : 'Reabrir',
    })
    if (!ok) return
  }
  if (saveFirst && !canSave.value) {
    error.value = 'Corrija os campos antes de salvar.'
    return
  }
  busy.value = true
  try {
    if (saveFirst && !(await persist())) return
    error.value = ''
    const done = closing ? await api.closeFundraiser(editing.id) : await api.reopenFundraiser(editing.id)
    emit('saved', done, closing ? 'Pedido concluído.' : 'Pedido reaberto.')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

// For duplicates and mistakes; a request that happened is concluded, not deleted.
async function remove() {
  if (!editing || busy.value) return
  const ok = await ask({
    title: `Excluir "${editing.title}"?`,
    message: 'Ele some do site. Dá para restaurar na Lixeira por 30 dias.',
    confirm: 'Excluir',
    danger: true,
  })
  if (!ok) return
  busy.value = true
  error.value = ''
  try {
    await api.deleteFundraiser(editing.id)
    emit('deleted', editing)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="editing ? 'Editar pedido' : animal ? `Novo pedido · ${animal.name}` : 'Novo pedido de ajuda'"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    :submit-label="editing ? 'Salvar' : 'Publicar pedido'"
    @submit="save"
    @close="emit('close')"
  >
    <div class="choices" role="radiogroup" aria-label="Do que precisamos?">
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
        <component :is="fundraiserTypeIcon[t]" aria-hidden="true" />{{ fundraiserTypeLabel[t] }}
      </button>
    </div>

    <label v-if="!animal" class="field">
      <span>Para qual peludinho?</span>
      <select v-model="animalId">
        <option value="">Geral (não é de um animal)</option>
        <option v-for="a in animals" :key="a.id" :value="a.id">{{ a.name }}</option>
      </select>
    </label>

    <label class="field">
      <span>Título</span>
      <input v-model="title" required maxlength="80" @input="titleEdited = true" />
    </label>

    <label class="field">
      <span>Detalhes (opcional) <span class="hint-public">Aparece para todos, como escrito.</span></span>
      <textarea
        v-model="description"
        rows="3"
        :placeholder="
          type === 'transport'
            ? 'Ex.: Levar na clínica terça às 9h'
            : type === 'foster'
              ? 'Ex.: Por 2 semanas, o grupo cobre a ração'
              : 'Ex.: Cirurgia + 10 dias de medicação'
        "
      ></textarea>
    </label>

    <template v-if="showGoal">
      <div :class="{ amounts: showRaised }">
        <label class="field">
          <span>Meta em R$ (opcional)</span>
          <input v-model="goal" inputmode="decimal" placeholder="0,00" />
        </label>
        <label v-if="showRaised" class="field">
          <span>Arrecadado (R$)</span>
          <input v-model="raised" inputmode="decimal" placeholder="0,00" />
        </label>
      </div>
      <small v-if="goalCents === undefined" class="bad">Meta inválida</small>
      <small v-else-if="showRaised && raisedCents === null" class="bad">Valor arrecadado inválido</small>
      <small v-else-if="showRaised" class="muted"
        >Faltam {{ money(Math.max(goalCents! - raisedCents!, 0)) }}
        <template v-if="editing?.raised_updated_at">
          · atualizado em {{ dateShort(editing.raised_updated_at) }}</template
        ></small
      >
      <small v-else-if="goalCents" class="muted">Mostra quanto falta para {{ money(goalCents) }}</small>
    </template>

    <template v-else>
      <label class="field">
        <span>Quem combina a ajuda (opcional) <span class="hint-public">Aparece para todos.</span></span>
        <input v-model="contactName" maxlength="80" autocomplete="off" :placeholder="defaultName" />
      </label>
      <label class="field">
        <span>WhatsApp (opcional)</span>
        <input
          v-model="contactPhone"
          type="tel"
          inputmode="tel"
          autocomplete="off"
          :placeholder="defaultPhone"
        />
        <small class="muted">Vazio: o contato de adoção das configurações.</small>
      </label>
    </template>

    <div v-if="editing" class="status-action">
      <!-- Delete first: the farthest from the thumb, away from Salvar. -->
      <button type="button" class="btn ghost block" :disabled="busy" @click="remove">
        <PhTrash aria-hidden="true" />Excluir pedido
      </button>
      <button type="button" class="btn ghost block" :disabled="busy" @click="toggleStatus">
        <template v-if="editing.status === 'open'"
          ><PhCheckCircle aria-hidden="true" />Concluir pedido</template
        >
        <template v-else><PhArrowCounterClockwise aria-hidden="true" />Reabrir pedido</template>
      </button>
    </div>
  </BottomSheet>
</template>

<style scoped>
.amounts {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
}
.status-action {
  display: grid;
  gap: 0.6rem;
  margin-top: 1rem;
  padding-top: 0.9rem;
  border-top: 1px solid var(--line);
}
.bad {
  color: var(--error);
  font-weight: 700;
}
</style>
