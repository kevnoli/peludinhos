<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)

/** A path on this site: "//host" and "/\host" would point to another origin. */
const isLocalPath = (p: string) => p.startsWith('/') && !p.startsWith('//') && !p.startsWith('/\\')

async function submit() {
  busy.value = true
  error.value = ''
  try {
    await auth.login(email.value.trim(), password.value)
    const next =
      typeof route.query.next === 'string' && isLocalPath(route.query.next) ? route.query.next : '/admin'
    router.replace(next)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BackLink :to="{ name: 'animals' }" />
  <form class="login card" @submit.prevent="submit">
    <img src="/brand/logo-192.webp" alt="" width="96" height="96" />
    <h1>Área dos <span class="script">admins</span></h1>
    <label class="field">
      <span>E-mail</span>
      <input v-model="email" type="email" autocomplete="username" inputmode="email" required />
    </label>
    <label class="field">
      <span>Senha</span>
      <input v-model="password" type="password" autocomplete="current-password" required />
    </label>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <button class="btn block" :disabled="busy">{{ busy ? 'Entrando…' : 'Entrar' }}</button>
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
  margin-bottom: 0.5rem;
}
.field {
  text-align: left;
}
</style>
