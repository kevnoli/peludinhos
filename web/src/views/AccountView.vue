<script setup lang="ts">
import { PhArrowLeft } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import { useUnsaved } from '@/lib/unsaved'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'

/** Minha conta: only the password changes here (spec §3). */
const auth = useAuthStore()
const current = ref('')
const next = ref('')
const confirmNext = ref('')
const busy = ref(false)
const error = ref('')
const done = ref(false)

useUnsaved(() => !!(current.value || next.value || confirmNext.value))

const mismatch = computed(() => !!confirmNext.value && next.value !== confirmNext.value)
const canSave = computed(() => !!current.value && next.value.length >= 10 && next.value === confirmNext.value)

async function save() {
  busy.value = true
  error.value = ''
  done.value = false
  try {
    await api.changePassword(current.value, next.value)
    current.value = next.value = confirmNext.value = ''
    done.value = true
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <RouterLink to="/admin" class="back"><PhArrowLeft aria-hidden="true" /> Admin</RouterLink>
  <h1>Minha <span class="script">conta</span></h1>
  <p class="muted">{{ auth.user?.name }} · {{ auth.user?.email }}</p>

  <form class="card form" @submit.prevent="canSave && !busy && save()">
    <h2>Trocar senha</h2>
    <label class="field">
      <span>Senha atual</span>
      <input v-model="current" type="password" autocomplete="current-password" required />
    </label>
    <label class="field">
      <span>Nova senha <span class="hint-public">pelo menos 10 caracteres</span></span>
      <input v-model="next" type="password" autocomplete="new-password" minlength="10" required />
    </label>
    <label class="field">
      <span>Repita a nova senha</span>
      <input v-model="confirmNext" type="password" autocomplete="new-password" required />
      <small v-if="mismatch" class="error">As senhas não são iguais.</small>
    </label>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="done" class="ok" role="status">Senha trocada. Os outros aparelhos precisam entrar de novo.</p>
    <button class="btn block" :disabled="!canSave || busy">{{ busy ? 'Salvando…' : 'Trocar senha' }}</button>
  </form>
</template>

<style scoped>
.back {
  display: inline-block;
  margin-bottom: 0.75rem;
  font-weight: 700;
  text-decoration: none;
}
.form {
  padding: 1rem;
  max-width: 480px;
}
.ok {
  color: var(--green);
  font-weight: 700;
}
</style>
