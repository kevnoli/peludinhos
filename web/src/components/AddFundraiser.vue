<script setup lang="ts">
import { PhArrowCounterClockwise, PhCheckCircle, PhPlus, PhTrash, PhX } from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { moneyTypes } from '@/lib/animal'
import { ask, choose } from '@/lib/confirm'
import { dateShort, money, moneyInput, parseMoney, toDay } from '@/lib/format'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import { whatsappDisplay } from '@/lib/people'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { Animal, Fundraiser, FundraiserType, RaffleInput } from '@/types/models'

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
// Rifa: only for requests for money. Its sold numbers are marked on the card.
const raffleOn = ref(!!editing?.raffle)
const raffleCount = ref(String(editing?.raffle?.number_count ?? 100))
const rafflePrice = ref(editing?.raffle ? moneyInput(editing.raffle.price_cents) : '')
const raffleDraw = ref(editing?.raffle?.draw_at ? toDay(editing.raffle.draw_at) : '')
const prizes = ref(
  editing?.raffle?.prizes.map((p) => ({ name: p.name, winner: p.winning_number?.toString() ?? '' })) ?? [
    { name: '', winner: '' },
  ],
)
const soldCount = editing?.raffle?.sold_numbers.length ?? 0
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
const showRaffle = computed(() => showGoal.value && raffleOn.value)
// Someone answers for requests that aren't money, and sells the raffle's numbers.
const showContact = computed(() => !showGoal.value || showRaffle.value)
/** The raffle to send, null without one, undefined if a field is invalid. */
const raffleBody = computed<RaffleInput | null | undefined>(() => {
  if (!showRaffle.value) return null
  const count = Number(raffleCount.value)
  const price = parseMoney(rafflePrice.value)
  if (!Number.isInteger(count) || count < 2 || count > 1000 || !price) return undefined
  const list = []
  for (const p of prizes.value) {
    if (!p.name.trim()) continue
    const w = p.winner.trim() ? Number(p.winner) : null
    if (w !== null && (!Number.isInteger(w) || w < 1 || w > count)) return undefined
    list.push({ name: p.name.trim(), winning_number: w })
  }
  return { number_count: count, price_cents: price, draw_on: raffleDraw.value || null, prizes: list }
})

// The amount raised only exists with a goal (spec §4), and is typed by hand
// only without a raffle: with one, it's what the sold numbers add up to.
const showRaised = computed(() => !!editing && !!goalCents.value && !showRaffle.value)
const raffleRaised = computed(() => soldCount * (raffleBody.value?.price_cents ?? 0))
const raisedCents = computed(() => (raised.value.trim() ? parseMoney(raised.value) : 0))
const canSave = computed(
  () =>
    title.value.trim().length > 0 &&
    goalCents.value !== undefined &&
    raffleBody.value !== undefined &&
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
    raffleOn.value,
    raffleCount.value,
    rafflePrice.value,
    raffleDraw.value,
    prizes.value,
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
      contact_name: showContact.value ? contactName.value.trim() : '',
      contact_whatsapp: showContact.value ? contactPhone.value.trim() || null : null,
      raffle: raffleBody.value ?? null,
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
  if (soldCount && !showRaffle.value) {
    const ok = await ask({
      title: 'Remover a rifa?',
      message: `${soldCount === 1 ? '1 número vendido' : `${soldCount} números vendidos`} e os prêmios deixam de aparecer no site.`,
      confirm: 'Remover rifa',
      danger: true,
    })
    if (!ok) return
  }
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
      <small v-else-if="goalCents && showRaffle && editing" class="muted"
        >Faltam {{ money(Math.max(goalCents - raffleRaised, 0)) }} · a rifa conta sozinha:
        {{ soldCount === 1 ? '1 número vendido' : `${soldCount} números vendidos` }}</small
      >
      <small v-else-if="goalCents" class="muted">Mostra quanto falta para {{ money(goalCents) }}</small>
    </template>

    <template v-if="showGoal">
      <label class="check">
        <input v-model="raffleOn" type="checkbox" />
        <span>Tem rifa</span>
      </label>
      <template v-if="raffleOn">
        <div class="amounts">
          <label class="field">
            <span>Quantos números</span>
            <input v-model="raffleCount" inputmode="numeric" placeholder="100" />
          </label>
          <label class="field">
            <span>Valor do número (R$)</span>
            <input v-model="rafflePrice" inputmode="decimal" placeholder="10,00" />
          </label>
        </div>
        <label class="field">
          <span>Data do sorteio (opcional)</span>
          <input v-model="raffleDraw" type="date" />
        </label>
        <fieldset class="prizes">
          <legend>Prêmios <span class="hint-public">Aparecem para todos.</span></legend>
          <div v-for="(p, i) in prizes" :key="i" class="prize" :class="{ drawn: soldCount }">
            <input
              v-model="p.name"
              maxlength="120"
              :aria-label="`Prêmio ${i + 1}`"
              placeholder="Ex.: 1 pizza família"
            />
            <!-- The winner needs a sold number, so it only makes sense once there are some. -->
            <input
              v-if="soldCount"
              v-model="p.winner"
              inputmode="numeric"
              class="winner"
              placeholder="Nº"
              :aria-label="`Número sorteado do prêmio ${i + 1}`"
            />
            <button
              type="button"
              class="remove"
              :aria-label="`Remover prêmio ${i + 1}`"
              @click="prizes.splice(i, 1)"
            >
              <PhX aria-hidden="true" />
            </button>
          </div>
          <button type="button" class="btn small ghost" @click="prizes.push({ name: '', winner: '' })">
            <PhPlus aria-hidden="true" />Prêmio
          </button>
          <small v-if="soldCount" class="muted"
            >Depois do sorteio, ponha o número que ganhou cada prêmio.</small
          >
        </fieldset>
        <small v-if="raffleBody === undefined" class="bad">
          De 2 a 1000 números, com valor; números sorteados dentro da rifa.
        </small>
      </template>
    </template>

    <template v-if="showContact">
      <label v-if="showRaffle" class="field">
        <span>Quem vende os números (opcional) <span class="hint-public">Aparece para todos.</span></span>
        <input v-model="contactName" maxlength="80" autocomplete="off" :placeholder="defaultName" />
      </label>
      <label v-else class="field">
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
.check {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0.8rem 0 0.4rem;
  font-weight: 700;
}
.check input {
  width: 1.2rem;
  min-height: 1.2rem;
  margin: 0;
}
.prizes {
  display: grid;
  gap: 0.4rem;
  margin: 0.4rem 0 0;
  padding: 0;
  border: 0;
}
.prizes legend {
  padding: 0;
  margin-bottom: 0.3rem;
  font-weight: 700;
}
.prize {
  display: grid;
  grid-template-columns: 1fr 2.5rem;
  gap: 0.4rem;
}
.prize.drawn {
  grid-template-columns: 1fr 4rem 2.5rem;
}
.remove {
  display: grid;
  place-items: center;
  border: 0;
  background: none;
  color: var(--muted);
  font-size: 1.1rem;
  cursor: pointer;
}
.prizes .btn {
  justify-self: start;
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
