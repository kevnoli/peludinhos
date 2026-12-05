<script setup lang="ts">
import BazaarPhoto from '@/components/bazaar/BazaarPhoto.vue'
import BazaarStatusBadge from '@/components/bazaar/BazaarStatusBadge.vue'
import { priceLabel } from '@/lib/bazaar'
import type { BazaarItem } from '@/types/models'

defineProps<{ item: BazaarItem }>()
</script>

<template>
  <RouterLink
    :to="{ name: 'bazaar-item', params: { slug: item.slug } }"
    class="card bazaar-card"
    draggable="false"
  >
    <div class="photo">
      <BazaarPhoto :key="item.cover?.id" :item="item" />
      <BazaarStatusBadge v-if="item.status !== 'available'" :status="item.status" class="status" />
    </div>
    <div class="body">
      <h3>{{ item.name }}</h3>
      <p class="price" :class="{ open: !item.price_cents }">{{ priceLabel(item) }}</p>
    </div>
  </RouterLink>
</template>

<style scoped>
.bazaar-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
  text-decoration: none;
  color: inherit;
  user-select: none;
}
.photo {
  position: relative;
  aspect-ratio: 1;
  overflow: hidden;
  background: var(--peach);
}
.status {
  position: absolute;
  left: 8px;
  bottom: 8px;
}
.body {
  padding: 0.6rem 0.8rem 0.8rem;
  min-width: 0;
}
.body h3 {
  margin: 0;
  font-size: 1.05rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.price {
  margin: 0.15rem 0 0;
  font: 700 1.05rem var(--font-head);
  color: var(--green-dark);
}
.price.open {
  color: var(--muted);
  font-size: 0.95rem;
}
</style>
