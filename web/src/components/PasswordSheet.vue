<script setup lang="ts">
import { ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'

/** Asks for the admin's own password before a change to the team (spec §3).
 * `run` gets the password; its error is shown here and the sheet stays open. */
const props = defineProps<{
  title: string
  message: string
  submitLabel: string
  danger?: boolean
  run: (password: string) => Promise<void>
}>()
const emit = defineEmits<{ close: []; done: [] }>()

const password = ref('')
const busy = ref(false)
const error = ref('')

async function submit() {
  busy.value = true
  error.value = ''
  try {
    await props.run(password.value)
    emit('done')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="title"
    :can-save="!!password"
    :busy="busy"
    :error="error"
    :submit-label="submitLabel"
    :danger="danger"
    @submit="submit"
    @close="emit('close')"
  >
    <p class="message">{{ message }}</p>
    <label class="field">
      <span>Sua senha</span>
      <input v-model="password" type="password" autocomplete="current-password" required />
    </label>
  </BottomSheet>
</template>

<style scoped>
.message {
  margin-top: 0;
}
</style>
