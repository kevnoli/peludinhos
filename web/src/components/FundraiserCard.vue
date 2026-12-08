<script setup lang="ts">
import {
  PhCheck,
  PhConfetti,
  PhImage,
  PhNotePencil,
  PhPawPrint,
  PhTicket,
  PhTrophy,
  PhWhatsappLogo,
} from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import ExpenseList from '@/components/ExpenseList.vue'
import RaffleSheet from '@/components/RaffleSheet.vue'
import { isMoneyRequest, progress } from '@/lib/animal'
import { dateShort, money } from '@/lib/format'
import { availableCount, raffleDrawn } from '@/lib/raffle'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import { waLink } from '@/lib/people'
import { useAuthStore } from '@/stores/auth'
import type { Fundraiser } from '@/types/models'

/** `hideAnimal`: on the animal's own page the link to it is redundant. */
const props = defineProps<{ fundraiser: Fundraiser; hideAnimal?: boolean }>()
/** `message`: what to tell the admin ("Pedido salvo!", "Pedido concluído."). */
const emit = defineEmits<{
  updated: [fundraiser: Fundraiser, message: string]
  deleted: [fundraiser: Fundraiser]
}>()
const auth = useAuthStore()
const p = computed(() => progress(props.fundraiser))
const closed = computed(() => props.fundraiser.status === 'closed')
const editing = ref(false)
const raffleOpen = ref(false)
const raffle = computed(() => props.fundraiser.raffle)
const drawn = computed(() => !!raffle.value && raffleDrawn(raffle.value))
const raffleAction = computed(() => {
  if (auth.isAdmin) return 'Marcar vendidos'
  const r = raffle.value
  return closed.value || drawn.value || (r && !availableCount(r)) ? 'Ver números' : 'Escolher números'
})
// Requests that aren't money link to whoever answers for them, when one is set.
const helperHref = computed(() => {
  const f = props.fundraiser
  if (closed.value || isMoneyRequest(f) || !f.contact_whatsapp) return ''
  const text = `Oi! Posso ajudar com o pedido *${f.title}* dos Peludinhos.`
  return `${waLink(f.contact_whatsapp)}?text=${encodeURIComponent(text)}`
})

function onEdited(fundraiser: Fundraiser, message: string) {
  editing.value = false
  emit('updated', fundraiser, message)
}

function onRaffleSaved(fundraiser: Fundraiser) {
  raffleOpen.value = false
  emit('updated', fundraiser, 'Números salvos!')
}

function onDeleted(fundraiser: Fundraiser) {
  editing.value = false
  emit('deleted', fundraiser)
}
</script>

<template>
  <article class="card fr" :class="{ closed, admin: auth.isAdmin }">
    <button
      v-if="auth.isAdmin"
      type="button"
      class="edit"
      aria-label="Editar pedido"
      title="Editar pedido"
      @click="editing = true"
    >
      <PhNotePencil aria-hidden="true" />
    </button>
    <div class="chips">
      <span class="chip">
        <component :is="fundraiserTypeIcon[fundraiser.type]" aria-hidden="true" />{{
          fundraiserTypeLabel[fundraiser.type]
        }}
      </span>
      <span v-if="closed" class="chip green">Concluída<PhCheck aria-hidden="true" /></span>
      <RouterLink
        v-if="fundraiser.animal && !hideAnimal"
        :to="{ name: 'animal', params: { slug: fundraiser.animal.slug } }"
        class="chip animal-link"
      >
        <PhPawPrint aria-hidden="true" />{{ fundraiser.animal.name }}
      </RouterLink>
    </div>
    <h3>{{ fundraiser.title }}</h3>
    <p v-if="fundraiser.description" class="muted desc">{{ fundraiser.description }}</p>
    <template v-if="p">
      <div class="progress" role="progressbar" :aria-valuenow="p.pct" aria-valuemin="0" aria-valuemax="100">
        <div :style="{ width: p.pct + '%' }"></div>
      </div>
      <!-- "Concluída" is already the chip above; open requests say what's still missing. -->
      <p v-if="!closed" class="amounts">
        <strong v-if="p.reached"><PhConfetti aria-hidden="true" /> {{ p.label }}</strong>
        <strong v-else>{{ p.label }}</strong>
      </p>
      <p v-if="fundraiser.raised_updated_at" class="muted updated">
        atualizado em {{ dateShort(fundraiser.raised_updated_at) }}
      </p>
    </template>
    <section v-if="raffle" class="raffle">
      <p>
        <strong><PhTicket aria-hidden="true" /> Rifa</strong> · {{ money(raffle.price_cents) }} o número
        <template v-if="!closed && !drawn">
          · {{ availableCount(raffle) }} de {{ raffle.number_count }} livres</template
        >
        <template v-if="raffle.prizes.length && !drawn">
          · {{ raffle.prizes.length === 1 ? '1 prêmio' : `${raffle.prizes.length} prêmios` }}</template
        >
        <template v-if="raffle.draw_at && !drawn"> · sorteio em {{ dateShort(raffle.draw_at) }}</template>
      </p>
      <ul v-if="drawn" class="winners">
        <template v-for="(prize, i) in raffle.prizes" :key="i">
          <li v-if="prize.winning_number">
            <PhTrophy weight="fill" aria-hidden="true" /><strong>nº {{ prize.winning_number }}</strong>
            {{ prize.name }}
          </li>
        </template>
      </ul>
      <div class="raffle-actions">
        <button type="button" class="btn small" :class="{ ghost: auth.isAdmin }" @click="raffleOpen = true">
          {{ raffleAction }}
        </button>
        <RouterLink :to="{ name: 'raffle-card', params: { id: fundraiser.id } }" class="btn small ghost">
          <PhImage aria-hidden="true" />Imagem
        </RouterLink>
      </div>
    </section>
    <a v-if="helperHref" :href="helperHref" class="btn small helper" target="_blank" rel="noopener">
      <PhWhatsappLogo aria-hidden="true" />{{
        fundraiser.contact_name ? `Falar com ${fundraiser.contact_name}` : 'Posso ajudar'
      }}
    </a>
    <section v-if="closed && fundraiser.expenses?.length" class="spending">
      <h4>O que foi feito com a ajuda</h4>
      <ExpenseList :expenses="fundraiser.expenses" :hide-animal="hideAnimal" />
    </section>
    <slot />
  </article>
  <AddFundraiser
    v-if="editing && auth.isAdmin"
    :fundraiser="fundraiser"
    @close="editing = false"
    @saved="onEdited"
    @deleted="onDeleted"
  />
  <RaffleSheet
    v-if="raffleOpen && fundraiser.raffle"
    :fundraiser="{ ...fundraiser, raffle: fundraiser.raffle }"
    @close="raffleOpen = false"
    @saved="onRaffleSaved"
  />
</template>

<style scoped>
.fr {
  position: relative;
  padding: 1rem;
}
/* Admins: a pencil in the corner opens the edit sheet; the chips keep clear of it. */
.edit {
  position: absolute;
  top: 0.6rem;
  right: 0.6rem;
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  border: 2px solid var(--green);
  border-radius: 999px;
  background: var(--paper);
  color: var(--green);
  font-size: 1.15rem;
  cursor: pointer;
}
.admin .chips {
  padding-right: 2.75rem;
}
h3 {
  margin: 0.6rem 0 0.2rem;
}
.desc {
  margin: 0 0 0.75rem;
  font-size: 0.92rem;
  white-space: pre-line;
}
.amounts {
  margin: 0.4rem 0 0;
  font-size: 0.95rem;
}
.updated {
  margin: 0.1rem 0 0;
  font-size: 0.78rem;
}
.animal-link {
  text-decoration: none;
  background: var(--cream);
  border: 1px solid var(--line);
}
.raffle {
  margin-top: 0.75rem;
  padding-top: 0.6rem;
  border-top: 1px dashed var(--line);
}
.raffle p {
  margin: 0 0 0.5rem;
  font-size: 0.92rem;
}
.raffle-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.winners {
  list-style: none;
  margin: 0 0 0.6rem;
  padding: 0;
  font-size: 0.92rem;
}
.winners svg {
  color: var(--orange);
  margin-right: 0.3rem;
  vertical-align: -0.1em;
}
.winners strong {
  margin-right: 0.3rem;
}
.spending,
.helper {
  margin-top: 0.75rem;
}
.spending h4 {
  margin: 0;
}
.spending ul {
  padding: 0;
}
</style>
