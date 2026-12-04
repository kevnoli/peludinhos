<script setup lang="ts">
/** The animal list while it loads: cards shaped like AnimalCard. */
withDefaults(defineProps<{ count?: number }>(), { count: 6 })
</script>

<template>
  <div class="grid" role="status" aria-label="Carregando">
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
.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}
@media (min-width: 640px) {
  .grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
  }
}
@media (min-width: 900px) {
  .grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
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
