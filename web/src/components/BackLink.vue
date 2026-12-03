<script setup lang="ts">
import { PhArrowLeft } from '@phosphor-icons/vue'
import type { RouteLocationRaw } from 'vue-router'

defineProps<{ to: RouteLocationRaw }>()
</script>

<template>
  <RouterLink :to="to" class="back-link page-back"> <PhArrowLeft aria-hidden="true" />Voltar </RouterLink>
</template>
