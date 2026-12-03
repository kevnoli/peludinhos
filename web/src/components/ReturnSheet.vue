<script setup lang="ts">
import { computed, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import PersonPicker from '@/components/PersonPicker.vue'
import { todayISO } from '@/lib/format'
import { api } from '@/services/api'
import type { Animal, RelationBrief } from '@/types/models'

/** "Registrar devolução" (spec §5): the animal goes to a foster home. */
const props = defineProps<{ animal: Animal; adoption: RelationBrief }>()
const emit = defineEmits<{ saved: []; close: [] }>()

const picker = ref<InstanceType<typeof PersonPicker> | null>(null)
const personReady = ref(false)
const date = ref(todayISO())
const reason = ref('')
const busy = ref(false)
const error = ref('')
const canSave = computed(() => personReady.value && !!date.value && !busy.value)

async function save() {
  busy.value = true
  error.value = ''
  try {
    const fosterId = await picker.value!.resolve()
    await api.returnAdoption(props.adoption.id, {
      returned_at: date.value,
      return_reason: reason.value.trim(),
      foster_person_id: fosterId,
    })
    emit('saved')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="`Registrar devolução · ${animal.name}`"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    submit-label="Registrar devolução"
    @submit="save"
    @close="emit('close')"
  >
    <label class="field">
      <span>Data da devolução</span>
      <input v-model="date" type="date" :min="adoption.since.slice(0, 10)" :max="todayISO()" required />
    </label>
    <label class="field">
      <span>Motivo <span class="hint-public">Só admins veem.</span></span>
      <textarea v-model="reason" rows="2"></textarea>
    </label>
    <PersonPicker ref="picker" v-model:ready="personReady" label="Vai para o LT" />
    <p class="muted small">
      A linha do tempo ganha um registro público "Voltou para um LT", sem nomes nem motivo.
    </p>
  </BottomSheet>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
</style>
