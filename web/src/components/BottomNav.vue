<script setup lang="ts">
import { PhChartBar, PhHandHeart, PhKey, PhPawPrint, PhSignOut, PhUser } from '@phosphor-icons/vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

async function logout() {
  await auth.logout().catch(() => undefined)
  // Leave admin-only pages; elsewhere just stay where you are.
  if (route.meta.admin) router.push('/')
}
</script>

<template>
  <nav class="bottom" aria-label="Navegação principal">
    <RouterLink to="/" :class="{ on: $route.name === 'animals' || $route.name === 'animal' }">
      <PhPawPrint aria-hidden="true" />Animais
    </RouterLink>
    <RouterLink to="/ajude"><PhHandHeart aria-hidden="true" />Doar / Pix</RouterLink>
    <RouterLink to="/prestacao-de-contas" :class="{ on: $route.name === 'finances' }">
      <PhChartBar aria-hidden="true" />Contas
    </RouterLink>
    <template v-if="auth.isAdmin">
      <RouterLink to="/admin" :class="{ on: $route.path.startsWith('/admin') }">
        <PhKey aria-hidden="true" />Admin
      </RouterLink>
      <button type="button" @click="logout"><PhSignOut aria-hidden="true" />Sair</button>
    </template>
    <RouterLink v-else to="/entrar"><PhUser aria-hidden="true" />Entrar</RouterLink>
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
  box-shadow: 0 -4px 16px rgba(62, 42, 32, 0.08);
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
  white-space: nowrap;
  color: var(--muted);
  text-decoration: none;
  border: none;
  background: none;
  cursor: pointer;
}
a svg,
button svg {
  display: block;
  width: 1.5rem;
  height: 1.5rem;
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
