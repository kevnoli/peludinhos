<script setup lang="ts">
import { useRoute, useRouter } from 'vue-router'
import { ask } from '@/lib/confirm'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

async function logout() {
  const ok = await ask({
    title: 'Sair da conta?',
    message: 'Para voltar, você vai precisar da senha.',
    confirm: 'Sair',
  })
  if (!ok) return
  await auth.logout().catch(() => undefined)
  if (route.meta.admin) router.push('/')
}
</script>

<template>
  <header class="header">
    <div class="container inner">
      <RouterLink to="/" class="brand" aria-label="Peludinhos – início">
        <img src="/brand/logo-192.webp" alt="" width="48" height="48" />
        <span class="words">
          <span class="name">Peludinhos</span>
          <span class="sub">Causa Animal</span>
        </span>
      </RouterLink>
      <nav class="desktop-nav">
        <RouterLink to="/">Animais</RouterLink>
        <RouterLink to="/ajude">Ajude</RouterLink>
        <RouterLink to="/bazar">Bazar</RouterLink>
        <RouterLink to="/prestacao-de-contas">Prestação de contas</RouterLink>
      </nav>
      <template v-if="auth.isAdmin">
        <RouterLink to="/admin" class="login-link">Admin</RouterLink>
        <button type="button" class="login-link" @click="logout">Sair</button>
      </template>
      <RouterLink v-else to="/entrar" class="login-link">Entrar</RouterLink>
    </div>
  </header>
</template>

<style scoped>
.header {
  position: sticky;
  top: 0;
  z-index: 20;
  background: var(--green);
  color: #fff;
  box-shadow: 0 2px 12px rgba(62, 42, 32, 0.15);
}
.inner {
  display: flex;
  align-items: center;
  gap: 1rem;
  min-height: 64px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  color: #fff;
  text-decoration: none;
  margin-right: auto;
}
.brand img {
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.6);
}
.words {
  display: flex;
  flex-direction: column;
  line-height: 1;
}
.name {
  font-family: var(--font-head);
  font-weight: 600;
  font-size: 1.45rem;
}
/* As in the official logo: orange Fredoka, about as wide as "Peludinhos". */
.sub {
  font-family: var(--font-head);
  font-weight: 600;
  font-size: 1.12rem;
  color: var(--orange);
  margin-top: 1px;
}
.desktop-nav {
  display: none;
  gap: 1.2rem;
}
.desktop-nav a {
  color: #fff;
  text-decoration: none;
  font-family: var(--font-head);
  font-weight: 600;
  opacity: 0.85;
}
.desktop-nav a.router-link-exact-active,
.desktop-nav a:hover {
  opacity: 1;
  text-decoration: underline;
  text-decoration-color: var(--orange);
  text-decoration-thickness: 3px;
  text-underline-offset: 6px;
}
.login-link {
  background: none;
  cursor: pointer;
  color: #fff;
  font-family: var(--font-head);
  font-weight: 600;
  text-decoration: none;
  padding: 0.35rem 0.85rem;
  border-radius: 999px;
  border: 2px solid rgba(255, 255, 255, 0.6);
  font-size: 0.9rem;
}
/* On phones the bottom nav already has Entrar / Admin / Sair; these are only for wide screens. */
.login-link {
  display: none;
}
@media (min-width: 760px) {
  .desktop-nav {
    display: flex;
  }
  .login-link {
    display: inline-block;
  }
}
</style>
