<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { PhHeart, PhMapPin } from '@/lib/icons'
import StatusBadge from '@/components/StatusBadge.vue'
import { basicFacts, coverUrl } from '@/lib/animal'
import { relativeDays } from '@/lib/format'
import { eventIcon, eventLabel, speciesIcon, speciesLabel } from '@/lib/labels'
import type { Animal } from '@/types/models'

const props = defineProps<{ animal: Animal; priority: boolean }>()
const photo = ref<HTMLElement | null>(null)
const near = ref(false)
let observer: IntersectionObserver | undefined

// Native lazy loading can fetch the entire grid on a short page.
onMounted(() => {
  if (props.priority || !window.IntersectionObserver) {
    near.value = true
    return
  }
  observer = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return
      near.value = true
      observer?.disconnect()
    },
    { rootMargin: '100px' },
  )
  observer.observe(photo.value!)
})
onBeforeUnmount(() => observer?.disconnect())

const settled = (a: Animal) => a.status === 'adopted' || a.status === 'deceased'
</script>

<template>
  <RouterLink
    :to="{ name: 'animal', params: { slug: animal.slug } }"
    class="card animal-card"
    draggable="false"
  >
    <div ref="photo" class="photo">
      <img
        v-if="priority || near"
        :fetchpriority="priority ? 'high' : 'auto'"
        :src="coverUrl(animal, true)"
        :alt="animal.cover || animal.photos.length ? `Foto de ${animal.name}` : ''"
        draggable="false"
      />
      <StatusBadge :status="animal.status" class="status" />
      <span
        v-if="animal.open_requests.length"
        class="chip coral help"
        :title="animal.open_requests.map((r) => r.title).join(' · ')"
      >
        <PhHeart aria-hidden="true" />Precisa de ajuda
      </span>
    </div>
    <div class="body">
      <h3>
        {{ animal.name }}
        <component
          :is="speciesIcon[animal.species]"
          class="species"
          :aria-label="speciesLabel[animal.species]"
          role="img"
        />
      </h3>
      <p class="muted meta">{{ basicFacts(animal).join(' · ') }}</p>
      <p v-if="!settled(animal) && animal.current_location" class="where" :title="animal.current_location">
        <PhMapPin aria-hidden="true" /> {{ animal.current_location }}
      </p>
      <p
        v-if="animal.last_entry"
        class="update"
        :aria-label="`Última atualização (${eventLabel[animal.last_entry.type]}) ${relativeDays(animal.last_entry.occurred_at)}`"
      >
        <component :is="eventIcon[animal.last_entry.type]" aria-hidden="true" />
        {{ relativeDays(animal.last_entry.occurred_at) }}
      </p>
    </div>
  </RouterLink>
</template>

<style scoped>
.animal-card {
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
  overflow: hidden;
  background: var(--peach);
}
/* absolute so a non-square photo can't stretch the square box (aspect-ratio grows to fit content) */
.photo img {
  position: absolute;
  inset: 0;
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
  box-shadow: 0 2px 6px rgba(232, 87, 106, 0.4);
}
.body {
  padding: 0.6rem 0.8rem 0.8rem;
  min-width: 0;
}
.body h3 {
  margin: 0;
  font-size: 1.2rem;
  display: flex;
  align-items: center;
  gap: 0.3rem;
}
.species {
  font-size: 0.95rem;
  color: var(--green);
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
  margin: 0.2rem 0 0;
  font-size: 0.8rem;
  font-weight: 700;
  color: var(--muted);
}
</style>
