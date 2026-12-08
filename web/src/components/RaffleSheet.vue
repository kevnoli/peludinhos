<script setup lang="ts">
import { PhTrophy } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import RaffleGrid, { type NumberState } from '@/components/RaffleGrid.vue'
import { requestContact } from '@/lib/animal'
import { dateShort, money } from '@/lib/format'
import { availableCount, raffleDrawn, raffleLink, salesOpen } from '@/lib/raffle'
import { useSettingsStore } from '@/stores/settings'
import type { Fundraiser, Raffle } from '@/types/models'

/** The raffle's numbers for the public: pick free ones and send them by WhatsApp. */
const props = defineProps<{ fundraiser: Fundraiser & { raffle: Raffle } }>()
const emit = defineEmits<{ close: [] }>()

const settings = useSettingsStore()
settings.ensure()

const raffle = computed(() => props.fundraiser.raffle)
// Nothing left to pick once the request is concluded or the draw happened.
const closed = computed(() => !salesOpen(props.fundraiser) || !availableCount(raffle.value))
const picked = ref(new Set<number>())
const error = ref('')

const states = computed<NumberState[]>(() => {
  const sold = new Set(raffle.value.sold_numbers)
  const prizes = new Map(raffle.value.prizes.map((p) => [p.winning_number, p.name]))
  return Array.from({ length: raffle.value.number_count }, (_, i) => {
    const n = i + 1
    return {
      sold: sold.has(n),
      picked: picked.value.has(n),
      prize: prizes.get(n),
      disabled: closed.value || sold.has(n),
    }
  })
})

function tap(n: number) {
  const next = new Set(picked.value)
  if (!next.delete(n)) next.add(n)
  picked.value = next
}

const submitLabel = computed(() => {
  if (closed.value) return 'Fechar'
  const n = picked.value.size
  if (!n) return 'Escolha seus números'
  return `Quero ${n === 1 ? '1 número' : `${n} números`} · ${money(n * raffle.value.price_cents)}`
})

function submit() {
  error.value = ''
  if (closed.value) return emit('close')
  const phone = requestContact(props.fundraiser, settings.settings).whatsapp
  if (!phone) {
    error.value = 'O contato da rifa ainda não foi configurado.'
    return
  }
  window.open(
    raffleLink(phone, props.fundraiser.title, raffle.value, [...picked.value]),
    '_blank',
    'noopener',
  )
  emit('close')
}
</script>

<template>
  <BottomSheet
    title="Rifa"
    :can-save="closed || picked.size > 0"
    :dirty="picked.size > 0"
    :error="error"
    :submit-label="submitLabel"
    @submit="submit"
    @close="emit('close')"
  >
    <p class="summary">
      <strong>{{ money(raffle.price_cents) }}</strong> o número · {{ availableCount(raffle) }} de
      {{ raffle.number_count }} disponíveis
      <template v-if="raffle.draw_at"> · sorteio em {{ dateShort(raffle.draw_at) }}</template>
    </p>
    <p class="muted hint">
      <template v-if="raffleDrawn(raffle)">Sorteio realizado!</template>
      <template v-else-if="raffle.sales_closed_at && fundraiser.status === 'open'"
        >Vendas encerradas. Agora é esperar o sorteio!</template
      >
      <template v-else-if="closed">Esta rifa está encerrada.</template>
      <template v-else>Toque nos números livres e combine o pagamento pelo WhatsApp.</template>
    </p>

    <RaffleGrid :states="states" label="Escolha seus números" @tap="tap" />

    <section v-if="raffle.prizes.length" class="prizes">
      <h3>Prêmios</h3>
      <ol>
        <li v-for="(p, i) in raffle.prizes" :key="i">
          {{ p.name }}
          <strong v-if="p.winning_number" class="won"
            ><PhTrophy weight="fill" aria-hidden="true" /> nº {{ p.winning_number }}</strong
          >
        </li>
      </ol>
    </section>
  </BottomSheet>
</template>

<style scoped>
.summary {
  margin: 0;
}
.hint {
  margin: 0.2rem 0 0.8rem;
  font-size: 0.85rem;
}
.prizes h3 {
  margin: 1.1rem 0 0.3rem;
}
.prizes ol {
  margin: 0;
  padding-left: 1.4rem;
}
.prizes li {
  margin: 0.15rem 0;
}
.won {
  color: var(--green-dark);
  white-space: nowrap;
}
</style>
