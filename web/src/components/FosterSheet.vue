<script setup lang="ts">
import { computed, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import PersonPicker from '@/components/PersonPicker.vue'
import { todayISO } from '@/lib/format'
import { api } from '@/services/api'
import type { Animal } from '@/types/models'

/** Em LT / Mudança de LT (spec §5): opening a stay closes the current one. */
const props = defineProps<{ animal: Animal }>()
const emit = defineEmits<{ saved: []; close: [] }>()

const picker = ref<InstanceType<typeof PersonPicker> | null>(null)
const personReady = ref(false)
const date = ref(todayISO())
const busy = ref(false)
const error = ref('')

const current = computed(() => props.animal.current_stay ?? null)
const canSave = computed(() => personReady.value && !!date.value && !busy.value)

async function save() {
  busy.value = true
  error.value = ''
  try {
    const personId = await picker.value!.resolve()
    await api.openFosterStay(props.animal.id, { person_id: personId, started_at: date.value })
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
    :title="`${current ? 'Mudança de LT' : 'Lar temporário'} · ${animal.name}`"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    @submit="save"
    @close="emit('close')"
  >
    <p v-if="current" class="muted small">
      Hoje com {{ current.person.full_name }}. Esse LT é encerrado na data abaixo.
    </p>
    <PersonPicker
      ref="picker"
      v-model:ready="personReady"
      label="Lar temporário"
      :exclude="current ? [current.person.id] : []"
    />
    <label class="field">
      <span>Desde</span>
      <input v-model="date" type="date" :min="current?.since.slice(0, 10)" :max="todayISO()" required />
    </label>
  </BottomSheet>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
</style>
