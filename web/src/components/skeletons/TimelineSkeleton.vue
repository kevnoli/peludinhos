<template>
  <div role="status" aria-label="Carregando">
    <div v-for="i in 3" :key="i" class="entry" aria-hidden="true">
      <span class="sk dot"></span>
      <div class="text">
        <span class="sk sk-line" style="width: 35%"></span>
        <span class="sk sk-line" :style="{ width: `${[80, 65, 70][i - 1]}%` }"></span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.entry {
  display: flex;
  gap: 0.75rem;
  padding: 0.5rem 0;
}
.dot {
  flex: none;
  width: 36px;
  height: 36px;
  border-radius: 50%;
}
.text {
  flex: 1;
}
</style>
