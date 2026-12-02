<script setup lang="ts">
import StatusBadge from '@/components/StatusBadge.vue'
import { relativeDays } from '@/lib/format'
import { eventIcon, sexLabel, sizeLabel } from '@/lib/labels'
import type { Dog } from '@/types/models'

defineProps<{ dog: Dog }>()

const settled = (d: Dog) => d.status === 'adopted' || d.status === 'deceased'
</script>

<template>
  <RouterLink :to="{ name: 'dog', params: { slug: dog.slug } }" class="card dog-card" draggable="false">
    <div class="photo">
      <img :src="dog.photos[0]?.url" :alt="`Foto de ${dog.name}`" loading="lazy" draggable="false" />
      <StatusBadge :status="dog.status" class="status" />
      <span v-if="dog.open_requests?.length" class="chip pink help" :title="dog.open_requests.join(' · ')">
        🧡 Precisa de ajuda
      </span>
    </div>
    <div class="body">
      <h3>{{ dog.name }}</h3>
      <p class="muted meta">{{ sexLabel[dog.sex] }} · {{ dog.age_estimate }} · {{ sizeLabel[dog.size] }}</p>
      <p v-if="!settled(dog)" class="where" :title="dog.current_location">📍 {{ dog.current_location }}</p>
      <div v-if="dog.last_entry" class="update" :title="dog.last_entry.text">
        <span class="when">{{ eventIcon[dog.last_entry.type] }} {{ relativeDays(dog.last_entry.date) }}</span>
        <span class="text">{{ dog.last_entry.text }}</span>
      </div>
    </div>
  </RouterLink>
</template>

<style scoped>
.dog-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
  text-decoration: none;
  color: inherit;
  -webkit-user-drag: none;
  user-select: none;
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
  -webkit-user-drag: none;
}
.status {
  position: absolute;
  left: 8px;
  bottom: 8px;
}
.help {
  position: absolute;
  top: 8px;
  right: 8px;
  font-size: 0.72rem;
  padding: 0.15rem 0.55rem;
  box-shadow: 0 2px 6px rgba(232, 87, 122, 0.4);
}
.body {
  padding: 0.6rem 0.8rem 0.8rem;
  min-width: 0;
}
.body h3 {
  margin: 0;
  font-size: 1.2rem;
}
.meta {
  margin: 0;
  font-size: 0.82rem;
}
.where {
  margin: 0.3rem 0 0;
  font-size: 0.82rem;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.update {
  margin-top: 0.35rem;
  font-size: 0.8rem;
  line-height: 1.35;
  background: var(--cream);
  border-radius: 8px;
  padding: 0.3rem 0.45rem;
}
.when {
  display: block;
  color: var(--muted);
  font-weight: 700;
  font-size: 0.75rem;
}
.text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
