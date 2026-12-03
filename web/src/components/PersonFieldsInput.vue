<script setup lang="ts">
import { personFieldLabel, type PersonField } from '@/lib/people'

/** Inputs for the given person fields, bound to `model` (spec §5). */
defineProps<{ fields: PersonField[]; model: Record<string, string>; required?: boolean }>()

const wide: PersonField[] = ['full_name', 'street', 'complement', 'notes']
const inputmode: Partial<Record<PersonField, 'tel' | 'numeric'>> = {
  whatsapp: 'tel',
  cpf: 'numeric',
  cep: 'numeric',
}
const placeholder: Partial<Record<PersonField, string>> = {
  whatsapp: '(77) 99999-0000',
  cpf: '000.000.000-00',
  cep: '45000-000',
}
const autocomplete: Partial<Record<PersonField, string>> = {
  full_name: 'off',
  whatsapp: 'off',
  cpf: 'off',
}
</script>

<template>
  <div class="person-fields">
    <label v-for="f in fields" :key="f" class="field" :class="{ wide: wide.includes(f) }">
      <span>{{ personFieldLabel[f] }}</span>
      <textarea v-if="f === 'notes'" v-model="model[f]" rows="2"></textarea>
      <input
        v-else
        v-model="model[f]"
        :inputmode="inputmode[f]"
        :placeholder="placeholder[f]"
        :autocomplete="autocomplete[f]"
        :required="required && f !== 'complement'"
      />
    </label>
  </div>
</template>

<style scoped>
.person-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  column-gap: 0.6rem;
}
.wide {
  grid-column: 1 / -1;
}
</style>
