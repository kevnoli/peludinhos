<script setup lang="ts">
import TimelineSkeleton from './TimelineSkeleton.vue'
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
      <TimelineSkeleton />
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
