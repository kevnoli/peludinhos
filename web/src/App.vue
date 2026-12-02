<script setup lang="ts">
import AppHeader from '@/components/AppHeader.vue'
import BottomNav from '@/components/BottomNav.vue'
</script>

<template>
  <AppHeader />
  <main class="container page">
    <RouterView />
  </main>
  <BottomNav />
</template>
