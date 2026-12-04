<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import FormSkeleton from '@/components/skeletons/FormSkeleton.vue'

/** Invite link (python -m app.cli invite): creates an admin account. The
 * link works once, for 24 hours. */
const props = defineProps<{ token: string }>()
const auth = useAuthStore()
const router = useRouter()

const checking = ref(true)
const invalid = ref('')
const name = ref('')
const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

api
  .checkInvite(props.token)
  .catch((e: Error) => (invalid.value = e.message))
  .finally(() => (checking.value = false))

async function submit() {
  busy.value = true
  error.value = ''
  try {
    await auth.register(props.token, name.value.trim(), email.value.trim(), password.value)
    router.replace('/admin')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="invite card">
    <img src="/brand/logo-192.webp" alt="" width="96" height="96" />
    <h1>Criar conta de <span class="script">admin</span></h1>
    <FormSkeleton v-if="checking" :fields="3" />
    <template v-else-if="invalid">
      <p role="alert">{{ invalid }}</p>
      <RouterLink :to="{ name: 'login' }" class="btn ghost block">Já tenho conta</RouterLink>
    </template>
    <form v-else @submit.prevent="submit">
      <label class="field">
        <span>Nome</span>
        <input v-model="name" autocomplete="name" maxlength="120" required />
      </label>
      <label class="field">
        <span>E-mail</span>
        <input v-model="email" type="email" autocomplete="username" inputmode="email" required />
      </label>
      <label class="field">
        <span>Senha</span>
        <input v-model="password" type="password" autocomplete="new-password" minlength="8" required />
        <small class="muted">Pelo menos 8 caracteres.</small>
      </label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn block" :disabled="busy">{{ busy ? 'Criando…' : 'Criar conta' }}</button>
    </form>
  </div>
</template>

<style scoped>
.invite {
  max-width: 400px;
  margin: 1.5rem auto;
  padding: 1.5rem;
  text-align: center;
}
.invite img {
  margin-bottom: 0.5rem;
}
.field {
  text-align: left;
}
</style>
