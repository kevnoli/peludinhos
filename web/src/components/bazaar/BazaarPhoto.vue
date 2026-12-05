<script setup lang="ts">
import { PhTag } from '@phosphor-icons/vue'
import type { BazaarItem } from '@/types/models'

/** The item's cover (480px), or a tag drawing so the grid never has an empty frame. */
const props = defineProps<{ item: Pick<BazaarItem, 'name' | 'cover' | 'photos'> }>()
const photo = props.item.cover ?? props.item.photos[0] ?? null
</script>

<template>
  <img v-if="photo" :src="photo.thumb_url" :alt="`Foto: ${item.name}`" loading="lazy" draggable="false" />
  <span v-else class="placeholder" aria-hidden="true"><PhTag /></span>
</template>

<style scoped>
img,
.placeholder {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}
img {
  object-fit: cover;
  display: block;
  -webkit-user-drag: none;
}
.placeholder {
  display: grid;
  place-items: center;
  color: var(--brown);
  opacity: 0.35;
}
.placeholder svg {
  width: 40%;
  height: 40%;
}
</style>
