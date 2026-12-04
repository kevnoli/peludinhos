<script setup lang="ts">
/** Help request cards (Ajude, animal page) while they load. */
withDefaults(defineProps<{ count?: number }>(), { count: 2 })
</script>

<template>
  <div class="stack" role="status" aria-label="Carregando">
    <div v-for="i in count" :key="i" class="card item" aria-hidden="true">
      <span class="sk sk-pill" style="width: 6rem"></span>
      <span class="sk sk-title" :style="{ width: `${[60, 45][i % 2]}%` }"></span>
      <span class="sk sk-line" style="width: 85%"></span>
      <span class="sk bar"></span>
      <span class="sk sk-line" style="width: 40%"></span>
    </div>
  </div>
</template>

<style scoped>
.stack {
  display: grid;
  gap: 0.75rem;
}
.item {
  padding: 1rem;
}
.bar {
  height: 12px;
  border-radius: 999px;
  margin: 0.8rem 0 0.4rem;
}
</style>
