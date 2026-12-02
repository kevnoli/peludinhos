<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { money, parseMoney } from '@/lib/format'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import { api } from '@/services/api'
import type { Dog, Fundraiser, FundraiserType } from '@/types/models'

/** With `dog`, the request is tied to that dog; otherwise the admin can pick one or leave it general. */
const props = defineProps<{ dog?: Dog | null }>()
const emit = defineEmits<{ saved: [fundraiser: Fundraiser]; close: [] }>()

const types: FundraiserType[] = ['vaquinha', 'medication', 'food', 'transport', 'foster']
// Transport and foster requests are usually for a person/car/home, not money.
const moneyTypes: FundraiserType[] = ['vaquinha', 'medication', 'food']

const type = ref<FundraiserType>('vaquinha')
const dogId = ref<string>(props.dog?.id ?? '')
const title = ref('')
const titleEdited = ref(false)
const description = ref('')
const goal = ref('')
const busy = ref(false)
const error = ref('')

const dogs = ref<Dog[]>([])
if (!props.dog) {
  api.listDogs().then((d) => {
    dogs.value = d.filter((x) => x.status !== 'adopted' && x.status !== 'deceased')
  })
}
const selectedDog = computed(() => props.dog ?? dogs.value.find((d) => d.id === dogId.value) ?? null)

function suggestedTitle(t: FundraiserType, name?: string): string {
  const forDog = name ? ` para ${name}` : ''
  switch (t) {
    case 'vaquinha':
      return `Vaquinha${forDog}`
    case 'medication':
      return `Medicação${forDog}`
    case 'food':
      return `Ração${forDog}`
    case 'transport':
      return name ? `Carona para ${name}` : 'Precisamos de carona'
    case 'foster':
      return name ? `Lar temporário para ${name}` : 'Procuramos lar temporário'
  }
}
// Keep the title in sync with type/dog until the admin types their own.
watch(
  [type, selectedDog],
  ([t, d]) => {
    if (!titleEdited.value) title.value = suggestedTitle(t, d?.name)
  },
  { immediate: true },
)

const showGoal = computed(() => moneyTypes.includes(type.value))
const goalCents = computed(() => (showGoal.value && goal.value.trim() ? parseMoney(goal.value) : 0))
const canSave = computed(() => title.value.trim().length > 0 && goalCents.value !== null)

async function save() {
  busy.value = true
  error.value = ''
  try {
    const created = await api.createFundraiser({
      dog_id: selectedDog.value?.id ?? null,
      type: type.value,
      title: title.value.trim(),
      description: description.value.trim(),
      goal_cents: goalCents.value ?? 0,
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
    :title="dog ? `Novo pedido · ${dog.name}` : 'Novo pedido de ajuda'"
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
        <span aria-hidden="true">{{ fundraiserTypeIcon[t] }}</span>{{ fundraiserTypeLabel[t] }}
      </button>
    </div>

    <label v-if="!dog" class="field">
      <span>Para qual peludinho?</span>
      <select v-model="dogId">
        <option value="">Geral (não é de um animal)</option>
        <option v-for="d in dogs" :key="d.id" :value="d.id">{{ d.name }}</option>
      </select>
    </label>

    <label class="field">
      <span>Título</span>
      <input v-model="title" required maxlength="80" @input="titleEdited = true" />
    </label>

    <label class="field">
      <span>Detalhes (opcional)</span>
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
      <small v-if="goal.trim() && goalCents === null" class="bad">Valor inválido</small>
      <small v-else-if="goalCents" class="muted">Barra de progresso até {{ money(goalCents) }}</small>
    </label>
  </BottomSheet>
</template>

<style scoped>
.bad {
  color: var(--pink);
  font-weight: 700;
}
</style>
