<script setup lang="ts">
/** A form (animal, expense, settings) while its data loads. */
withDefaults(defineProps<{ fields?: number; card?: boolean }>(), { fields: 4, card: false })
</script>

<template>
  <div :class="{ 'card padded': card }" role="status" aria-label="Carregando">
    <div v-for="i in fields" :key="i" class="field" aria-hidden="true">
      <span class="sk sk-line" :style="{ width: `${[30, 22, 38, 26][i % 4]}%` }"></span>
      <span class="sk sk-input"></span>
    </div>
  </div>
</template>

<style scoped>
.padded {
  padding: 1rem;
}
.field {
  margin-bottom: 0.9rem;
}
</style>
