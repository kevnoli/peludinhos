<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

function logout() {
  auth.logout()
  // Leave admin-only pages; elsewhere just stay where you are.
  if (route.meta.admin) router.push('/')
}
</script>

<template>
  <nav class="bottom" aria-label="Navegação principal">
    <RouterLink to="/" :class="{ on: $route.name === 'dogs' || $route.name === 'dog' }">
      <span aria-hidden="true">🐶</span>Animais
    </RouterLink>
    <RouterLink to="/ajude"><span aria-hidden="true">💸</span>Doar / Pix</RouterLink>
    <RouterLink to="/prestacao-de-contas" :class="{ on: $route.name === 'finances' }">
      <span aria-hidden="true">📊</span>Contas
    </RouterLink>
    <template v-if="auth.isAdmin">
      <RouterLink to="/admin"><span aria-hidden="true">🔑</span>Admin</RouterLink>
      <button type="button" @click="logout"><span aria-hidden="true">🚪</span>Sair</button>
    </template>
    <RouterLink v-else to="/entrar"><span aria-hidden="true">👤</span>Entrar</RouterLink>
  </nav>
</template>

<style scoped>
.bottom {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 20;
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr; /* 4 items, or 5 when logged in (Admin + Sair) */
  background: #fff;
  border-top: 1px solid var(--line);
  padding-bottom: max(0.25rem, env(safe-area-inset-bottom));
  box-shadow: 0 -4px 16px rgba(63, 42, 31, 0.08);
}
a,
button {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 0.5rem 0 0.4rem;
  line-height: 1.3;
  font-family: var(--font-head);
  font-weight: 600;
  font-size: 0.78rem;
  color: var(--muted);
  text-decoration: none;
  border: none;
  background: none;
  cursor: pointer;
}
a span,
button span {
  font-size: 1.3rem;
  line-height: 1;
}
a.router-link-exact-active,
a.on {
  color: var(--green);
}
@media (min-width: 760px) {
  .bottom {
    display: none;
  }
}
</style>
