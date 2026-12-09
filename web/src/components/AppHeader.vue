<script setup lang="ts">
import { useRoute } from 'vue-router'
import { useNavSection } from '@/lib/navSection'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const section = useNavSection()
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
        <RouterLink to="/" :class="{ on: section === 'animals' }">Animais</RouterLink>
        <RouterLink to="/ajude" :class="{ on: section === 'help' }">Ajude</RouterLink>
        <RouterLink to="/bazar" :class="{ on: section === 'bazaar' }">Bazar</RouterLink>
        <RouterLink to="/prestacao-de-contas" :class="{ on: section === 'finances' }">
          Prestação de contas
        </RouterLink>
      </nav>
      <RouterLink v-if="auth.isAdmin" to="/admin" class="login-link" :class="{ active: route.meta.admin }">
        Admin
      </RouterLink>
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
.desktop-nav a.on,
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
.login-link.active {
  background: #fff;
  color: var(--green);
}
@media (width < 760px) {
  .login-link {
    display: inline-flex;
    align-items: center;
    min-height: 44px;
  }
}
@media (min-width: 760px) {
  .desktop-nav {
    display: flex;
  }
}
</style>
