<script setup lang="ts">
import { ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { todayISO } from '@/lib/format'
import { flowStatuses, statusLabel, statusOrder } from '@/lib/labels'
import type { AnimalStatus } from '@/types/models'

/**
 * "E agora a Luna está…?" Asked when ending a stay, and when deleting an
 * adoption or stay the current status depends on (spec §5).
 */
const props = defineProps<{
  title: string
  question: string
  /** What happens, shown above the question (e.g. when this sheet also confirms a delete). */
  message?: string
  withDate?: boolean
  submitLabel?: string
  danger?: boolean
}>()
const emit = defineEmits<{ choose: [status: AnimalStatus, date: string]; close: [] }>()

const options = statusOrder.filter((s) => !flowStatuses.includes(s))
const status = ref<AnimalStatus>('available')
const date = ref(todayISO())
const busy = ref(false)
const error = ref('')

defineExpose({
  fail(msg: string) {
    busy.value = false
    error.value = msg
  },
})

function submit() {
  busy.value = true
  error.value = ''
  emit('choose', status.value, date.value)
}
</script>

<template>
  <BottomSheet
    :title="props.title"
    :can-save="!busy"
    :busy="busy"
    :error="error"
    :submit-label="submitLabel ?? 'Salvar'"
    :danger="danger"
    @submit="submit"
    @close="emit('close')"
  >
    <p v-if="message" class="message">{{ message }}</p>
    <label v-if="withDate" class="field">
      <span>Data</span>
      <input v-model="date" type="date" :max="todayISO()" required />
    </label>
    <label class="field">
      <span>{{ question }}</span>
      <select v-model="status">
        <option v-for="s in options" :key="s" :value="s">{{ statusLabel[s] }}</option>
      </select>
    </label>
  </BottomSheet>
</template>

<style scoped>
.message {
  margin: 0 0 0.9rem;
}
</style>
