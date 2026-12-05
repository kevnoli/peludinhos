<script setup lang="ts">
import { PhChartBar, PhHandHeart, PhKey, PhPawPrint, PhStorefront, PhUser } from '@phosphor-icons/vue'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
</script>

<template>
  <nav class="bottom" aria-label="Navegação principal">
    <RouterLink to="/" :class="{ on: $route.name === 'animals' || $route.name === 'animal' }">
      <PhPawPrint aria-hidden="true" />Animais
    </RouterLink>
    <RouterLink to="/ajude"><PhHandHeart aria-hidden="true" />Ajude</RouterLink>
    <RouterLink to="/bazar" :class="{ on: $route.name === 'bazaar' || $route.name === 'bazaar-item' }">
      <PhStorefront aria-hidden="true" />Bazar
    </RouterLink>
    <RouterLink to="/prestacao-de-contas" :class="{ on: $route.name === 'finances' }">
      <PhChartBar aria-hidden="true" />Contas
    </RouterLink>
    <RouterLink v-if="auth.isAdmin" to="/admin" :class="{ on: $route.path.startsWith('/admin') }">
      <PhKey aria-hidden="true" />Admin
    </RouterLink>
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
  grid-auto-columns: 1fr; /* 5 items: Entrar becomes Admin when logged in */
  background: #fff;
  border-top: 1px solid var(--line);
  padding-bottom: max(0.25rem, env(safe-area-inset-bottom));
  box-shadow: 0 -4px 16px rgba(62, 42, 32, 0.08);
}
a {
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
a svg {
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
