<script setup lang="ts">
import { PhBag, PhWhatsappLogo, PhX } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import BackLink from '@/components/BackLink.vue'
import BazaarPhoto from '@/components/bazaar/BazaarPhoto.vue'
import BazaarStatusBadge from '@/components/bazaar/BazaarStatusBadge.vue'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'
import { cartLink, itemWhatsapp, priceLabel } from '@/lib/bazaar'
import { money } from '@/lib/format'
import { whatsappDisplay } from '@/lib/people'
import { api } from '@/services/api'
import { useBazaarCartStore } from '@/stores/bazaarCart'
import { useSettingsStore } from '@/stores/settings'
import type { BazaarItem } from '@/types/models'

const cart = useBazaarCartStore()
const settings = useSettingsStore()
settings.ensure()

const shop = ref<BazaarItem[] | null>(null)
const error = ref('')
const gone = ref(0)

// The public list has every item still for sale (available or reserved). An item
// missing from it was sold or removed, so it leaves the bag.
api
  .listBazaar()
  .then((list) => {
    shop.value = list
    const before = cart.count
    cart.keepOnly(list.map((i) => i.id))
    gone.value = before - cart.count
  })
  .catch((e: Error) => (error.value = e.message))

const items = computed(() => (shop.value ?? []).filter((i) => cart.has(i.id)))
const ready = computed(() => items.value.filter((i) => i.status === 'available'))
const total = computed(() => ready.value.reduce((sum, i) => sum + (i.price_cents ?? 0), 0))
const anyOpen = computed(() => ready.value.some((i) => !i.price_cents))
// Items can have their own WhatsApp: one message per number, each with its items.
const groups = computed(() => {
  const byPhone = new Map<string, BazaarItem[]>()
  for (const i of ready.value) {
    const phone = itemWhatsapp(settings.settings, i)
    if (phone) byPhone.set(phone, [...(byPhone.get(phone) ?? []), i])
  }
  return [...byPhone].map(([phone, list]) => ({
    phone,
    names: list.map((i) => i.name).join(', '),
    href: cartLink(phone, list),
  }))
})
</script>

<template>
  <BackLink :to="{ name: 'bazaar' }" />
  <h1>Sacola</h1>

  <p v-if="gone" class="notice">
    {{
      gone === 1
        ? 'Um item saiu do bazar e foi tirado da sacola.'
        : `${gone} itens saíram do bazar e foram tirados da sacola.`
    }}
  </p>

  <p v-if="error && !shop" class="empty">{{ error }}</p>
  <ListSkeleton v-else-if="!shop" :rows="2" />
  <div v-else-if="!items.length" class="empty">
    <PhBag class="empty-icon" aria-hidden="true" />
    <p>Sua sacola está vazia.</p>
    <RouterLink :to="{ name: 'bazaar' }" class="btn">Ver o bazar</RouterLink>
  </div>
  <template v-else>
    <ul class="card list">
      <li v-for="item in items" :key="item.id" :class="{ off: item.status !== 'available' }">
        <RouterLink :to="{ name: 'bazaar-item', params: { slug: item.slug } }" class="item">
          <span class="thumb"><BazaarPhoto :key="item.cover?.id" :item="item" /></span>
          <span class="text">
            <strong>{{ item.name }}</strong>
            <span class="muted">{{ priceLabel(item) }}</span>
          </span>
        </RouterLink>
        <BazaarStatusBadge v-if="item.status !== 'available'" :status="item.status" />
        <button
          type="button"
          class="remove"
          :aria-label="`Tirar ${item.name} da sacola`"
          @click="cart.remove(item.id)"
        >
          <PhX aria-hidden="true" />
        </button>
      </li>
    </ul>

    <p class="total">
      <span>Total</span>
      <strong>{{ total ? money(total) : 'A combinar' }}</strong>
    </p>
    <p v-if="total && anyOpen" class="muted small">+ itens com preço a combinar</p>
    <p v-if="ready.length < items.length" class="muted small">Itens reservados não vão na mensagem.</p>

    <a v-if="groups.length === 1" :href="groups[0]!.href" class="btn block" target="_blank" rel="noopener">
      <PhWhatsappLogo aria-hidden="true" />Enviar pelo WhatsApp
    </a>
    <template v-else-if="groups.length > 1">
      <p class="split">Estes itens são de contatos diferentes. Envie uma mensagem para cada um:</p>
      <a
        v-for="g in groups"
        :key="g.phone"
        :href="g.href"
        class="btn block ghost group"
        target="_blank"
        rel="noopener"
      >
        <PhWhatsappLogo aria-hidden="true" />
        <span>
          {{ whatsappDisplay(g.phone) }}
          <small>{{ g.names }}</small>
        </span>
      </a>
    </template>
  </template>
</template>

<style scoped>
.notice {
  padding: 0.6rem 0.8rem;
  border-radius: 12px;
  background: var(--cream);
  border: 1px solid var(--line);
}
.list {
  list-style: none;
  margin: 0 0 1rem;
  padding: 0 0.9rem;
}
.list li {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.7rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.list li.off .item {
  opacity: 0.55;
}
.item {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  flex: 1;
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
.remove {
  flex: none;
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border: none;
  background: none;
  color: var(--muted);
  font-size: 1.2rem;
  cursor: pointer;
}
.total {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin: 0;
  font: 600 1.1rem var(--font-head);
}
.total strong {
  font-size: 1.5rem;
  color: var(--green-dark);
}
.small {
  font-size: 0.85rem;
  margin: 0.2rem 0 0;
}
.btn.block {
  margin-top: 1rem;
}
.split {
  margin: 1rem 0 0;
  font-weight: 700;
}
.btn.group {
  margin-top: 0.5rem;
  height: auto;
  padding-block: 0.5rem;
}
.btn.group span {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  min-width: 0;
}
.btn.group small {
  font-weight: 400;
  font-size: 0.8rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}
.empty-icon {
  font-size: 2.5rem;
  color: var(--muted);
}
</style>
