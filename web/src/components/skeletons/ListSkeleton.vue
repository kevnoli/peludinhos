<script setup lang="ts">
/** A list card (people, trash, requests, expenses) while it loads. */
withDefaults(defineProps<{ rows?: number; plain?: boolean }>(), { rows: 4, plain: false })
</script>

<template>
  <div :class="{ card: !plain }" class="list" role="status" aria-label="Carregando">
    <div v-for="i in rows" :key="i" class="row" aria-hidden="true">
      <span class="sk sk-line" :style="{ width: `${[55, 40, 65, 48][i % 4]}%` }"></span>
      <span class="sk sk-line small" :style="{ width: `${[75, 60, 80, 50][i % 4]}%` }"></span>
    </div>
  </div>
</template>

<style scoped>
.list {
  margin-bottom: 1rem;
}
.row {
  padding: 0.75rem 1rem;
}
.row + .row {
  border-top: 1px solid var(--line);
}
.card .row:first-child {
  padding-top: 0.9rem;
}
.small {
  height: 0.7rem;
}
</style>
