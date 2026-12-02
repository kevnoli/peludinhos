<script setup lang="ts">
import StatusBadge from '@/components/StatusBadge.vue'
import { sexLabel, sizeLabel } from '@/lib/labels'
import type { Dog } from '@/types/models'

defineProps<{ dog: Dog }>()
</script>

<template>
  <RouterLink :to="{ name: 'dog', params: { slug: dog.slug } }" class="card dog-card">
    <div class="photo">
      <img :src="dog.photos[0]?.url" :alt="`Foto de ${dog.name}`" loading="lazy" />
      <StatusBadge :status="dog.status" class="status" />
    </div>
    <div class="body">
      <h3>{{ dog.name }}</h3>
      <p class="muted meta">{{ sexLabel[dog.sex] }} · {{ dog.age_estimate }} · {{ sizeLabel[dog.size] }}</p>
    </div>
  </RouterLink>
</template>

<style scoped>
.dog-card {
  display: block;
  overflow: hidden;
  text-decoration: none;
  color: inherit;
  transition: transform 0.15s ease;
}
.dog-card:active {
  transform: scale(0.98);
}
.photo {
  position: relative;
  aspect-ratio: 1;
  background: var(--patch);
}
.photo img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.status {
  position: absolute;
  left: 8px;
  bottom: 8px;
}
.body {
  padding: 0.6rem 0.8rem 0.8rem;
}
.body h3 {
  margin: 0;
  font-size: 1.2rem;
}
.meta {
  margin: 0;
  font-size: 0.85rem;
}
</style>
