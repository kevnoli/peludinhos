<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import BackLink from '@/components/BackLink.vue'
import CardMaker from '@/components/cards/CardMaker.vue'
import { bazaarItemUrl, priceLabel } from '@/lib/bazaar'
import { availableBazaarTemplates, bazaarTemplates } from '@/lib/cards'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { BazaarItem } from '@/types/models'

const props = defineProps<{ slug: string }>()
const settingsStore = useSettingsStore()

const item = ref<BazaarItem | null>(null)
const loaded = ref(false)
const notice = ref('')

const options = computed(() => (item.value ? availableBazaarTemplates({ item: item.value }) : []))

onMounted(async () => {
  try {
    const [found] = await Promise.all([api.getBazaarItem(props.slug), settingsStore.ensure()])
    item.value = found
  } catch (e) {
    notice.value = (e as Error).message
  }
  loaded.value = true
})

const build = computed(() => {
  const ctx = { item: item.value!, settings: settingsStore.settings! }
  return (id: string) => bazaarTemplates.find((t) => t.id === id)!.build(ctx)
})

const pageUrl = computed(() => (item.value ? bazaarItemUrl(item.value) : ''))
const caption = () =>
  item.value ? `Bazar dos Peludinhos: ${item.value.name} (${priceLabel(item.value)}). ${pageUrl.value}` : ''
</script>

<template>
  <BackLink :to="{ name: 'bazaar-item', params: { slug } }" />
  <h1>Criar <span class="script">imagem</span></h1>

  <p v-if="loaded && !item" class="empty">Não encontramos esse item.</p>
  <p v-else-if="loaded && item && !options.length" class="empty">
    Só dá para criar a imagem de itens disponíveis. Este está
    {{ item.status === 'sold' ? 'vendido' : 'reservado' }}.
  </p>
  <p v-else-if="notice" class="empty">{{ notice }}</p>

  <CardMaker
    v-if="item && options.length && settingsStore.settings"
    :subject="item"
    :templates="options"
    :build="build"
    :caption="caption"
    :page-url="pageUrl"
    :title="item.name"
    :file-slug="slug"
    :instagram="settingsStore.settings.instagram"
  />
</template>
