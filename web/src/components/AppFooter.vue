<script setup lang="ts">
import { computed } from 'vue'
import logo from '@/assets/logo.png'
import { useSettingsStore } from '@/stores/settings'

const store = useSettingsStore()
store.ensure()

const instagramUrl = computed(() => {
  const handle = store.settings?.instagram.replace(/^@/, '').trim()
  return handle ? `https://instagram.com/${handle}` : ''
})
</script>

<template>
  <footer class="footer">
    <div class="container inner">
      <img :src="logo" alt="" width="40" height="40" />
      <p class="name">Peludinhos <span class="script">Causa Animal</span></p>
      <p class="muted">Grupo de voluntários resgatando e cuidando de peludinhos.</p>
      <nav class="links" aria-label="Redes">
        <a v-if="store.settings?.group_link" :href="store.settings.group_link" target="_blank" rel="noopener">
          💬 Grupo no WhatsApp
        </a>
        <a v-if="instagramUrl" :href="instagramUrl" target="_blank" rel="noopener">
          📷 {{ store.settings?.instagram }}
        </a>
        <RouterLink to="/ajude">💸 Doar via Pix</RouterLink>
      </nav>
    </div>
  </footer>
</template>

<style scoped>
.footer {
  border-top: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.6);
  padding: 1.5rem 0 calc(5.5rem + env(safe-area-inset-bottom));
  text-align: center;
}
@media (min-width: 760px) {
  .footer {
    padding-bottom: 1.5rem;
  }
}
.inner img {
  border-radius: 50%;
}
.name {
  margin: 0.25rem 0 0;
  font-family: var(--font-head);
  font-weight: 700;
  font-size: 1.1rem;
}
.name .script {
  font-size: 0.95rem;
}
.muted {
  margin: 0.2rem 0 0.75rem;
  font-size: 0.85rem;
}
.links {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.5rem;
}
.links a {
  display: inline-flex;
  align-items: center;
  min-height: 40px;
  padding: 0.3rem 0.85rem;
  border-radius: 999px;
  border: 2px solid var(--green);
  color: var(--green);
  font: 600 0.9rem var(--font-head);
  text-decoration: none;
  background: #fff;
}
</style>
