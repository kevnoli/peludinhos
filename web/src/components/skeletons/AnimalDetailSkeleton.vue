<script setup lang="ts">
/** The animal page while it loads: photo, name, chips, text, timeline. */
</script>

<template>
  <div class="detail" role="status" aria-label="Carregando">
    <div aria-hidden="true">
      <span class="sk photo"></span>
      <div class="info">
        <span class="sk name"></span>
        <div class="chips">
          <span class="sk sk-pill"></span>
          <span class="sk sk-pill"></span>
          <span class="sk sk-pill"></span>
        </div>
        <span class="sk sk-line" style="width: 90%"></span>
        <span class="sk sk-line" style="width: 75%"></span>
        <span class="sk sk-line" style="width: 55%"></span>
      </div>
    </div>
    <div aria-hidden="true" class="timeline">
      <span class="sk sk-title" style="width: 45%"></span>
      <div v-for="i in 3" :key="i" class="entry">
        <span class="sk dot"></span>
        <div class="text">
          <span class="sk sk-line" style="width: 35%"></span>
          <span class="sk sk-line" :style="{ width: `${[80, 65, 70][i - 1]}%` }"></span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.photo {
  aspect-ratio: 1;
  border-radius: var(--radius);
}
.info {
  padding: 1rem 0;
}
.name {
  height: 2.4rem;
  width: 55%;
  margin-bottom: 0.8rem;
  border-radius: 12px;
}
.chips {
  display: flex;
  gap: 0.4rem;
  margin-bottom: 0.8rem;
}
.timeline {
  margin-top: 0.5rem;
}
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
@media (min-width: 760px) {
  .detail > div:first-child {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 1.5rem;
  }
  .info {
    padding-top: 0;
  }
}
</style>
