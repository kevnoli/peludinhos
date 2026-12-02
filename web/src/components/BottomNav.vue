<script setup lang="ts">
import { useAuthStore } from '@/stores/auth'
const auth = useAuthStore()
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
    <RouterLink :to="auth.isAdmin ? '/admin' : '/entrar'">
      <span aria-hidden="true">{{ auth.isAdmin ? '🔑' : '👤' }}</span>{{ auth.isAdmin ? 'Admin' : 'Entrar' }}
    </RouterLink>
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
  grid-template-columns: repeat(4, 1fr);
  background: #fff;
  border-top: 1px solid var(--line);
  padding-bottom: max(0.25rem, env(safe-area-inset-bottom));
  box-shadow: 0 -4px 16px rgba(63, 42, 31, 0.08);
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
  color: var(--muted);
  text-decoration: none;
}
a span {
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
