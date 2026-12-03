<script setup lang="ts">
import { PhHandHeart, PhInstagramLogo, PhWhatsappLogo } from '@phosphor-icons/vue'
import { computed } from 'vue'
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
      <img
        src="/brand/logo-horizontal.webp"
        alt="Peludinhos Causa Animal"
        width="220"
        height="76"
        class="lockup"
      />
      <nav class="links" aria-label="Redes">
        <a v-if="store.settings?.group_link" :href="store.settings.group_link" target="_blank" rel="noopener">
          <PhWhatsappLogo aria-hidden="true" />Grupo no WhatsApp
        </a>
        <a v-if="instagramUrl" :href="instagramUrl" target="_blank" rel="noopener">
          <PhInstagramLogo aria-hidden="true" />{{ store.settings?.instagram }}
        </a>
        <RouterLink to="/ajude"><PhHandHeart aria-hidden="true" />Doar via Pix</RouterLink>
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
.lockup {
  display: block;
  margin: 0 auto 0.75rem;
  width: 220px;
  height: auto;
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
  gap: 0.35rem;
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
