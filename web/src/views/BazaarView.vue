<script setup lang="ts">
import { PhBag, PhStorefront } from '@phosphor-icons/vue'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import AdminFab from '@/components/AdminFab.vue'
import BazaarCard from '@/components/bazaar/BazaarCard.vue'
import AnimalGridSkeleton from '@/components/skeletons/AnimalGridSkeleton.vue'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useBazaarCartStore } from '@/stores/bazaarCart'
import type { BazaarItem } from '@/types/models'

const auth = useAuthStore()
const cart = useBazaarCartStore()
const items = ref<BazaarItem[] | null>(null)
const error = ref('')

function load() {
  error.value = ''
  api
    .listBazaar()
    .then((list) => (items.value = list))
    .catch((e: Error) => (error.value = e.message))
}
load()
onMounted(() => window.addEventListener('online', load))
onBeforeUnmount(() => window.removeEventListener('online', load))
</script>

<template>
  <div class="section-title">
    <h1>Nosso <span class="script">bazar</span></h1>
    <RouterLink v-if="cart.count" :to="{ name: 'bazaar-cart' }" class="btn small">
      <PhBag aria-hidden="true" />Sacola ({{ cart.count }})
    </RouterLink>
  </div>
  <AdminFab v-if="auth.isAdmin" :to="{ name: 'bazaar-new' }" label="Novo item" />

  <p v-if="error && !items" class="empty">{{ error }}</p>
  <AnimalGridSkeleton v-else-if="!items" :count="4" />
  <div v-else-if="items.length" class="grid">
    <BazaarCard v-for="item in items" :key="item.id" :item="item" />
  </div>
  <div v-else class="empty">
    <PhStorefront class="empty-icon" aria-hidden="true" />
    <p>Nenhum item no bazar agora. Volte em breve!</p>
  </div>
</template>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}
@media (min-width: 640px) {
  .grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
  }
}
@media (min-width: 900px) {
  .grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
.empty-icon {
  font-size: 2.5rem;
  color: var(--muted);
}
</style>
