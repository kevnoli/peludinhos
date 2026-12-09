<script setup lang="ts">
import {
  PhBag,
  PhCheck,
  PhImage,
  PhNotePencil,
  PhShareNetwork,
  PhTag,
  PhWhatsappLogo,
} from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import BackLink from '@/components/BackLink.vue'
import ExpandableText from '@/components/ExpandableText.vue'
import PhotoCarousel from '@/components/PhotoCarousel.vue'
import AnimalDetailSkeleton from '@/components/skeletons/AnimalDetailSkeleton.vue'
import BazaarStatusBadge from '@/components/bazaar/BazaarStatusBadge.vue'
import { bazaarItemUrl, interestLink, itemWhatsapp, priceLabel } from '@/lib/bazaar'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useBazaarCartStore } from '@/stores/bazaarCart'
import { useSettingsStore } from '@/stores/settings'
import type { BazaarItem } from '@/types/models'

const props = defineProps<{ slug: string }>()
const auth = useAuthStore()
const cart = useBazaarCartStore()
const settings = useSettingsStore()
settings.ensure()
const { toast, flash } = useToast()

const item = ref<BazaarItem | null>(null)
const loading = ref(true)
const error = ref('')
let sequence = 0

async function load() {
  const current = ++sequence
  if (item.value?.slug !== props.slug) item.value = null
  loading.value = true
  error.value = ''
  try {
    const found = await api.getBazaarItem(props.slug)
    if (current !== sequence) return
    item.value = found
    if (found) document.title = `${found.name} · Bazar · Peludinhos`
  } catch (e) {
    if (current === sequence) error.value = (e as Error).message
  } finally {
    if (current === sequence) loading.value = false
  }
}
watch(() => props.slug, load, { immediate: true })

const phone = computed(() => (item.value ? itemWhatsapp(settings.settings, item.value) : ''))
const whatsappHref = computed(() => (item.value && phone.value ? interestLink(phone.value, item.value) : ''))

async function share() {
  if (!item.value) return
  const url = bazaarItemUrl(item.value)
  const data = { title: `${item.value.name} · Bazar dos Peludinhos`, text: item.value.name, url }
  if (navigator.share) {
    try {
      await navigator.share(data)
    } catch {
      /* cancelled */
    }
    return
  }
  try {
    await navigator.clipboard.writeText(url)
    flash('Link copiado!')
  } catch {
    flash(`Não deu para copiar. O link é ${url}`, true)
  }
}
</script>

<template>
  <BackLink :to="{ name: 'bazaar' }" />
  <AnimalDetailSkeleton v-if="loading && !item" />
  <p v-else-if="error && !item" class="empty">{{ error }}</p>
  <div v-else-if="!item" class="empty">
    <PhTag class="empty-icon" aria-hidden="true" />
    <p>Não encontramos esse item.</p>
    <RouterLink :to="{ name: 'bazaar' }" class="btn">Ver o bazar</RouterLink>
  </div>
  <article v-else class="layout">
    <PhotoCarousel v-if="item.photos.length" class="gallery card" :photos="item.photos" :alt="item.name" />
    <div v-else class="gallery card placeholder" aria-hidden="true"><PhTag /></div>

    <div class="info">
      <div class="title">
        <h1>{{ item.name }}</h1>
        <BazaarStatusBadge :status="item.status" />
        <RouterLink
          v-if="auth.isAdmin"
          :to="{ name: 'bazaar-edit', params: { id: item.id } }"
          class="btn small ghost edit"
        >
          <PhNotePencil aria-hidden="true" />Editar
        </RouterLink>
      </div>
      <p class="price" :class="{ open: !item.price_cents, sold: item.status === 'sold' }">
        {{ priceLabel(item) }}
      </p>
      <p v-if="item.details" class="details">{{ item.details }}</p>
      <ExpandableText v-if="item.description" :text="item.description" />

      <div class="actions">
        <template v-if="item.status === 'sold'">
          <RouterLink :to="{ name: 'bazaar' }" class="btn">Ver outros itens do bazar</RouterLink>
        </template>
        <button v-else-if="item.status === 'reserved'" class="btn block" disabled>Reservado</button>
        <a v-else-if="whatsappHref" :href="whatsappHref" class="btn block" target="_blank" rel="noopener">
          <PhWhatsappLogo aria-hidden="true" />Tenho interesse
        </a>
        <template v-if="item.status === 'available'">
          <RouterLink v-if="cart.has(item.id)" :to="{ name: 'bazaar-cart' }" class="btn ghost">
            <PhCheck aria-hidden="true" />Na sacola · ver
          </RouterLink>
          <button v-else class="btn ghost" @click="cart.add(item.id)">
            <PhBag aria-hidden="true" />Adicionar à sacola
          </button>
        </template>
        <button v-if="item.status !== 'sold'" class="btn ghost" @click="share">
          <PhShareNetwork aria-hidden="true" />Compartilhar
        </button>
        <RouterLink
          v-if="item.status === 'available'"
          :to="{ name: 'bazaar-card', params: { slug: item.slug } }"
          class="btn ghost"
        >
          <PhImage aria-hidden="true" />Criar imagem
        </RouterLink>
      </div>
    </div>
  </article>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.layout {
  display: grid;
  gap: 1rem;
}
@media (min-width: 760px) {
  .layout {
    grid-template-columns: 1fr 1fr;
    align-items: start;
  }
}
.gallery {
  overflow: hidden;
}
.placeholder {
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  background: var(--peach);
  color: var(--brown);
  font-size: 5rem;
}
.placeholder svg {
  opacity: 0.35;
}
.title {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}
.title h1 {
  margin: 0;
  font-size: 1.8rem;
  line-height: 1.2;
}
.edit {
  margin-left: auto;
}
.price {
  margin: 0.4rem 0 0.8rem;
  font: 700 1.7rem var(--font-head);
  color: var(--green-dark);
}
.price.open {
  font-size: 1.3rem;
  color: var(--muted);
}
.price.sold {
  color: var(--muted);
  text-decoration: line-through;
}
.details {
  margin: 0 0 0.6rem;
  font-weight: 700;
  white-space: pre-line;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 1rem;
}
.actions .block {
  flex: 1 1 100%;
}
.empty-icon {
  font-size: 2.5rem;
  color: var(--muted);
}
</style>
