<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import logo from '@/assets/logo.png'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const password = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = ''
  try {
    await auth.login(password.value)
    const next = typeof route.query.next === 'string' ? route.query.next : '/admin'
    router.replace(next)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="login card" @submit.prevent="submit">
    <img :src="logo" alt="" width="96" height="96" />
    <h1>Área dos <span class="script">admins</span></h1>
    <p class="muted">Só quem organiza a causa precisa entrar. Todo o resto é público.</p>
    <label class="field">
      <span>Senha</span>
      <input v-model="password" type="password" autocomplete="current-password" required />
    </label>
    <p v-if="error" class="error">{{ error }}</p>
    <button class="btn block" :disabled="busy">{{ busy ? 'Entrando…' : 'Entrar' }}</button>
    <p class="hint">Protótipo: a senha é <code>peludinhos</code>.</p>
  </form>
</template>

<style scoped>
.login {
  max-width: 400px;
  margin: 1.5rem auto;
  padding: 1.5rem;
  text-align: center;
}
.login img {
  border-radius: 50%;
  margin-bottom: 0.5rem;
}
.field {
  text-align: left;
}
.error {
  color: var(--pink);
  font-weight: 700;
}
.hint {
  margin: 1rem 0 0;
  font-size: 0.85rem;
  color: var(--muted);
  background: var(--cream);
  border-radius: 10px;
  padding: 0.4rem;
}
</style>
