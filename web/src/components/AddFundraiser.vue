<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { moneyTypes } from '@/lib/animal'
import { money, parseMoney } from '@/lib/format'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import { whatsappDisplay } from '@/lib/people'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { Animal, Fundraiser, FundraiserType } from '@/types/models'

/** With `animal`, the request is tied to it; otherwise the admin can pick one or leave it general. */
const props = defineProps<{ animal?: Animal | null }>()
const emit = defineEmits<{ saved: [fundraiser: Fundraiser]; close: [] }>()

const types: FundraiserType[] = ['vaquinha', 'medication', 'food', 'transport', 'foster']
const settings = useSettingsStore()

const type = ref<FundraiserType>('vaquinha')
const animalId = ref<string>(props.animal?.id ?? '')
const title = ref('')
const titleEdited = ref(false)
const description = ref('')
const goal = ref('')
const contactName = ref('')
const contactPhone = ref('')
const busy = ref(false)
const error = ref('')

const animals = ref<Animal[]>([])
if (!props.animal) {
  api.listAnimals().then((list) => {
    animals.value = list.filter((x) => x.status !== 'adopted' && x.status !== 'deceased')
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
const canSave = computed(() => title.value.trim().length > 0 && goalCents.value !== undefined)

async function save() {
  busy.value = true
  error.value = ''
  try {
    const created = await api.createFundraiser({
      animal_id: selectedAnimal.value?.id ?? null,
      type: type.value,
      title: title.value.trim(),
      description: description.value.trim(),
      goal_cents: goalCents.value ?? null,
      contact_name: showGoal.value ? '' : contactName.value.trim(),
      contact_whatsapp: showGoal.value ? null : contactPhone.value.trim() || null,
    })
    emit('saved', created)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="animal ? `Novo pedido · ${animal.name}` : 'Novo pedido de ajuda'"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    submit-label="Publicar pedido"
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

    <label v-if="showGoal" class="field">
      <span>Meta em R$ (opcional)</span>
      <input v-model="goal" inputmode="decimal" placeholder="0,00" />
      <small v-if="goalCents === undefined" class="bad">Valor inválido</small>
      <small v-else-if="goalCents" class="muted">Mostra quanto falta para {{ money(goalCents) }}</small>
    </label>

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
  </BottomSheet>
</template>

<style scoped>
.bad {
  color: var(--error);
  font-weight: 700;
}
</style>
