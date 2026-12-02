<script setup lang="ts">
import { useSettingsStore } from '@/stores/settings'

/** `compact`: one-line banner (home). Default: card with a short pitch (Ajude page). */
withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })

const store = useSettingsStore()
store.ensure()
</script>

<template>
  <a
    v-if="store.settings?.group_link"
    :href="store.settings.group_link"
    target="_blank"
    rel="noopener"
    class="group"
    :class="{ compact }"
  >
    <span class="icon" aria-hidden="true">💬</span>
    <span class="words">
      <strong>Participe do grupo no WhatsApp</strong>
      <span v-if="!compact" class="pitch">
        Novos resgates, pedidos de ajuda, caronas e lares temporários: tudo chega primeiro por lá.
      </span>
    </span>
    <span class="cta">{{ compact ? 'Entrar ›' : 'Entrar no grupo ›' }}</span>
  </a>
</template>

<style scoped>
.group {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.9rem 1rem;
  border-radius: var(--radius);
  background: var(--green);
  color: #fff;
  text-decoration: none;
  box-shadow: var(--shadow);
  flex-wrap: wrap;
}
.icon {
  font-size: 1.8rem;
  line-height: 1;
}
.words {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.words strong {
  font-family: var(--font-head);
  font-weight: 600;
  font-size: 1.05rem;
}
.pitch {
  font-size: 0.88rem;
  opacity: 0.9;
}
.cta {
  font-family: var(--font-head);
  font-weight: 600;
  background: #fff;
  color: var(--green);
  border-radius: 999px;
  padding: 0.4rem 0.9rem;
  white-space: nowrap;
}
.group:not(.compact) .cta {
  flex-basis: 100%;
  text-align: center;
  padding: 0.6rem;
}
.compact {
  padding: 0.6rem 0.8rem;
  flex-wrap: nowrap;
}
.compact .icon {
  font-size: 1.4rem;
}
.compact .words strong {
  font-size: 0.95rem;
}
</style>
