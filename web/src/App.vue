<script setup lang="ts">
import AppFooter from '@/components/AppFooter.vue'
import AppHeader from '@/components/AppHeader.vue'
import BottomNav from '@/components/BottomNav.vue'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import OfflineBanner from '@/components/OfflineBanner.vue'
import { pending } from '@/lib/confirm'
</script>

<template>
  <AppHeader />
  <OfflineBanner />
  <main class="container page">
    <RouterView />
  </main>
  <!-- Admin pages skip the public footer but keep room for the fixed bottom nav. -->
  <div v-if="$route.meta.hideFooter" class="nav-spacer" aria-hidden="true"></div>
  <AppFooter v-else />
  <BottomNav />
  <ConfirmDialog v-if="pending" />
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
</style>
