<script setup lang="ts">
import { PhInstagramLogo, PhWhatsappLogo } from '@phosphor-icons/vue'
import { computed, useId } from 'vue'
import { useSettingsStore } from '@/stores/settings'

const store = useSettingsStore()
const titleId = useId()
store.ensure()

const instagramUrl = computed(() => {
  const handle = store.settings?.instagram.replace(/^@/, '').trim()
  return handle ? `https://instagram.com/${handle}` : ''
})
</script>

<template>
  <!-- Donating is the Ajude tab and the Pix card; the footer only links out. -->
  <footer v-if="store.settings?.group_link || instagramUrl" class="footer">
    <div class="container inner">
      <h2 :id="titleId">Acompanhe e ajude</h2>
      <nav class="links" :aria-labelledby="titleId">
        <a v-if="store.settings?.group_link" :href="store.settings.group_link" target="_blank" rel="noopener">
          <PhWhatsappLogo aria-hidden="true" />Grupo no WhatsApp
        </a>
        <a v-if="instagramUrl" :href="instagramUrl" target="_blank" rel="noopener">
          <PhInstagramLogo aria-hidden="true" />{{ store.settings?.instagram }}
        </a>
      </nav>
    </div>
  </footer>
  <!-- Nothing to link to yet: keep room for the fixed bottom nav. -->
  <div v-else class="nav-spacer" aria-hidden="true"></div>
</template>

<style scoped>
.nav-spacer {
  height: calc(4.5rem + env(safe-area-inset-bottom));
}
@media (min-width: 760px) {
  .nav-spacer {
    display: none;
  }
}
h2 {
  margin: 0 0 0.75rem;
  font-size: 1.15rem;
}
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
