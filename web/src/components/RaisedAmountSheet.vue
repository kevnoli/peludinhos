<script setup lang="ts">
import { computed, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { moneyInput, parseMoney } from '@/lib/format'
import { api } from '@/services/api'
import type { Fundraiser } from '@/types/models'

const props = defineProps<{ fundraiser: Fundraiser }>()
const emit = defineEmits<{ saved: [fundraiser: Fundraiser]; close: [] }>()
const amount = ref(moneyInput(props.fundraiser.raised_cents ?? 0))
const cents = computed(() => parseMoney(amount.value))
const busy = ref(false)
const error = ref('')

async function save() {
  if (cents.value === null || busy.value) return
  busy.value = true
  error.value = ''
  try {
    emit('saved', await api.updateRaised(props.fundraiser.id, cents.value))
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    title="Atualizar valor"
    :can-save="cents !== null"
    :busy="busy"
    :error="error"
    @submit="save"
    @close="!busy && emit('close')"
  >
    <p>{{ fundraiser.title }}</p>
    <label class="field">
      <span>Arrecadado até agora (R$)</span>
      <input v-model="amount" inputmode="decimal" :disabled="busy" required />
    </label>
  </BottomSheet>
</template>
