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
// Items can have their own WhatsApp: one section per number, each with its items
// and its own message. Reserved items stay in their section but not in the message.
const groups = computed(() => {
  const byPhone = new Map<string, BazaarItem[]>()
  for (const i of items.value) {
    const phone = itemWhatsapp(settings.settings, i)
    byPhone.set(phone, [...(byPhone.get(phone) ?? []), i])
  }
  return [...byPhone].map(([phone, list]) => {
    const ready = list.filter((i) => i.status === 'available')
    return {
      phone,
      items: list,
      total: ready.reduce((sum, i) => sum + (i.price_cents ?? 0), 0),
      anyOpen: ready.some((i) => !i.price_cents),
      held: ready.length < list.length,
      href: phone && ready.length ? cartLink(phone, ready) : '',
    }
  })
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
    <p v-if="groups.length > 1" class="split">
      Estes itens são de contatos diferentes. Envie uma mensagem para cada um.
    </p>
    <section v-for="g in groups" :key="g.phone" class="group">
      <ul class="card list">
        <li v-for="item in g.items" :key="item.id" :class="{ off: item.status !== 'available' }">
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
        <span class="amount">
          <strong>{{ g.total ? money(g.total) : 'A combinar' }}</strong>
          <small v-if="g.total && g.anyOpen">+ itens a combinar</small>
        </span>
      </p>
      <p v-if="g.held" class="muted small">Itens reservados não vão na mensagem.</p>

      <a v-if="g.href" :href="g.href" class="btn block" target="_blank" rel="noopener">
        <PhWhatsappLogo aria-hidden="true" />
        {{ groups.length > 1 ? `Enviar para ${whatsappDisplay(g.phone)}` : 'Enviar pelo WhatsApp' }}
      </a>
    </section>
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
.amount {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0 0.4rem;
}
.amount small {
  font: 400 0.85rem var(--font-body);
  color: var(--muted);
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
  margin: 0 0 1rem;
  font-weight: 700;
}
.group + .group {
  margin-top: 2rem;
  padding-top: 1.5rem;
  border-top: 2px dashed var(--line);
}
.empty-icon {
  font-size: 2.5rem;
  color: var(--muted);
}
</style>
