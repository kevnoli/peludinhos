<script setup lang="ts">
import { PhPlus } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import BackLink from '@/components/BackLink.vue'
import BazaarPhoto from '@/components/bazaar/BazaarPhoto.vue'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'
import { bazaarStatuses, bazaarStatusLabel, bazaarWhatsapp, priceLabel } from '@/lib/bazaar'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { BazaarItem, BazaarStatus } from '@/types/models'

const settings = useSettingsStore()
settings.ensure()
const items = ref<BazaarItem[] | null>(null)
const error = ref('')
const saving = ref<string | null>(null)
const { toast, flash } = useToast()

async function load() {
  try {
    items.value = await api.adminListBazaar()
  } catch (e) {
    error.value = (e as Error).message
  }
}
load()

const forSale = computed(() => items.value?.filter((i) => i.status !== 'sold') ?? [])
const sold = computed(() => items.value?.filter((i) => i.status === 'sold') ?? [])
const noPhone = computed(() => !!settings.settings && !bazaarWhatsapp(settings.settings))

/** One tap (spec §6). Marking as sold records no value: income stays in the spreadsheet. */
async function setStatus(item: BazaarItem, status: BazaarStatus) {
  if (item.status === status || saving.value) return
  saving.value = item.id
  error.value = ''
  try {
    const updated = await api.updateBazaarItem(item.id, { status })
    items.value = (items.value ?? []).map((i) => (i.id === updated.id ? updated : i))
    flash(
      status === 'sold'
        ? `${item.name}: vendido! Saiu do bazar.`
        : `${item.name}: ${bazaarStatusLabel[status]}.`,
    )
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    saving.value = null
  }
}
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <div class="section-title">
    <h1>Bazar</h1>
    <RouterLink :to="{ name: 'bazaar-new' }" class="btn small">
      <PhPlus weight="regular" aria-hidden="true" />Novo<span class="visually-hidden"> item</span>
    </RouterLink>
  </div>
  <p v-if="noPhone" class="warn-box">
    Sem WhatsApp para o "Tenho interesse".
    <RouterLink :to="{ name: 'settings' }">Preencha nas Configurações</RouterLink>.
  </p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <ListSkeleton v-if="!items && !error" :rows="3" />
  <template v-else-if="items">
    <p v-if="!items.length" class="muted">Nenhum item ainda.</p>
    <template
      v-for="group in [
        { title: '', list: forSale },
        { title: 'Vendidos', list: sold },
      ]"
      :key="group.title"
    >
      <h2 v-if="group.title && group.list.length" class="group">{{ group.title }}</h2>
      <ul v-if="group.list.length" class="card list">
        <li v-for="item in group.list" :key="item.id">
          <RouterLink :to="{ name: 'bazaar-edit', params: { id: item.id } }" class="item">
            <span class="thumb"><BazaarPhoto :key="item.cover?.id" :item="item" /></span>
            <span class="text">
              <strong>{{ item.name }}</strong>
              <span class="muted">{{ priceLabel(item) }}</span>
            </span>
          </RouterLink>
          <div class="status" role="radiogroup" :aria-label="`Status de ${item.name}`">
            <button
              v-for="s in bazaarStatuses"
              :key="s"
              type="button"
              role="radio"
              :aria-checked="item.status === s"
              :class="[s, { on: item.status === s }]"
              :disabled="saving === item.id"
              @click="setStatus(item, s)"
            >
              {{ bazaarStatusLabel[s] }}
            </button>
          </div>
        </li>
      </ul>
    </template>
  </template>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.warn-box {
  padding: 0.6rem 0.8rem;
  border-radius: 12px;
  background: var(--alert);
  color: var(--brown);
  font-weight: 700;
}
.warn-box a {
  color: inherit;
}
.group {
  margin: 1.4rem 0 0.5rem;
  font-size: 0.8rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--green-dark);
}
.list {
  list-style: none;
  margin: 0;
  padding: 0 0.9rem;
}
.list li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
  padding: 0.7rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.item {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  flex: 1 1 12rem;
  min-width: 0;
  color: inherit;
  text-decoration: none;
}
.thumb {
  position: relative;
  flex: none;
  width: 3.2rem;
  height: 3.2rem;
  border-radius: 10px;
  overflow: hidden;
  background: var(--peach);
}
.text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.text strong {
  font-family: var(--font-head);
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.text .muted {
  font-size: 0.85rem;
}
.status {
  display: inline-flex;
  flex: none;
  margin-left: auto;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px;
}
.status button {
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 36px;
  padding: 0 0.7rem;
  font: 600 0.82rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.status button.on.available {
  background: var(--green);
  color: #fff;
}
.status button.on.reserved {
  background: var(--orange);
  color: var(--brown);
}
.status button.on.sold {
  background: var(--brown);
  color: #fff;
}
.status button:disabled {
  cursor: progress;
}
</style>
