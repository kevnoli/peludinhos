<script setup lang="ts">
/** The animal list while it loads: cards shaped like AnimalCard. */
withDefaults(defineProps<{ count?: number }>(), { count: 6 })
</script>

<template>
  <div class="card-grid" role="status" aria-label="Carregando">
    <div v-for="i in count" :key="i" class="card item" aria-hidden="true">
      <span class="sk photo"></span>
      <div class="body">
        <span class="sk sk-title" style="width: 60%"></span>
        <span class="sk sk-line" style="width: 85%"></span>
        <span class="sk sk-line" style="width: 45%"></span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.item {
  overflow: hidden;
}
.photo {
  aspect-ratio: 1;
  border-radius: 0;
}
.body {
  padding: 0.6rem 0.75rem 0.8rem;
}
</style>
