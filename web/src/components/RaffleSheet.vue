<script setup lang="ts">
import { PhTrophy } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import { requestContact } from '@/lib/animal'
import { dateShort, money } from '@/lib/format'
import { availableCount, raffleDrawn, raffleLink } from '@/lib/raffle'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { Fundraiser, Raffle } from '@/types/models'

/**
 * The raffle's numbers. The public picks free numbers and sends them by
 * WhatsApp; the admin marks which ones were sold.
 */
const props = defineProps<{ fundraiser: Fundraiser & { raffle: Raffle } }>()
const emit = defineEmits<{ close: []; saved: [fundraiser: Fundraiser] }>()

const auth = useAuthStore()
const settings = useSettingsStore()
settings.ensure()

const raffle = computed(() => props.fundraiser.raffle)
const numbers = computed(() => Array.from({ length: raffle.value.number_count }, (_, i) => i + 1))
const winners = computed(
  () => new Map(raffle.value.prizes.filter((p) => p.winning_number).map((p) => [p.winning_number!, p.name])),
)
const sold = computed(() => new Set(raffle.value.sold_numbers))
// Nothing left to pick once the request is concluded or the draw happened.
const closed = computed(
  () => props.fundraiser.status === 'closed' || raffleDrawn(raffle.value) || !availableCount(raffle.value),
)

// Admin: the sold numbers being edited. Public: the numbers picked.
const marked = ref<number[]>(auth.isAdmin ? [...raffle.value.sold_numbers] : [])
const busy = ref(false)
const error = ref('')

const changed = computed(
  () =>
    marked.value.length !== raffle.value.sold_numbers.length || marked.value.some((n) => !sold.value.has(n)),
)
const canSave = computed(() => (auth.isAdmin ? changed.value : closed.value || marked.value.length > 0))
const submitLabel = computed(() => {
  if (auth.isAdmin) return 'Salvar'
  if (closed.value) return 'Fechar'
  const n = marked.value.length
  if (!n) return 'Escolha seus números'
  return `Quero ${n === 1 ? '1 número' : `${n} números`} · ${money(n * raffle.value.price_cents)}`
})

/** The number can't be picked (public) or unmarked (admin, a winner). */
function locked(n: number) {
  return auth.isAdmin ? winners.value.has(n) : closed.value || sold.value.has(n)
}

async function submit() {
  error.value = ''
  if (auth.isAdmin) {
    busy.value = true
    try {
      emit('saved', await api.setRaffleSold(props.fundraiser.id, marked.value))
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      busy.value = false
    }
    return
  }
  if (closed.value) return emit('close')
  const phone = requestContact(props.fundraiser, settings.settings).whatsapp
  if (!phone) {
    error.value = 'O contato da rifa ainda não foi configurado.'
    return
  }
  window.open(raffleLink(phone, props.fundraiser.title, raffle.value, marked.value), '_blank', 'noopener')
  emit('close')
}
</script>

<template>
  <BottomSheet
    :title="auth.isAdmin ? 'Números vendidos' : 'Rifa'"
    :can-save="canSave"
    :busy="busy"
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
      <template v-if="auth.isAdmin">Toque nos números para marcar ou desmarcar como vendidos.</template>
      <template v-else-if="raffleDrawn(raffle)">Sorteio realizado!</template>
      <template v-else-if="closed">Esta rifa está encerrada.</template>
      <template v-else>Toque nos números livres e combine o pagamento pelo WhatsApp.</template>
    </p>

    <fieldset
      class="grid"
      :class="{ admin: auth.isAdmin }"
      :aria-label="auth.isAdmin ? 'Números vendidos' : 'Escolha seus números'"
    >
      <label
        v-for="n in numbers"
        :key="n"
        class="num"
        :class="{
          // Admin: what's marked shows as sold, the way the public will see it.
          sold: auth.isAdmin ? marked.includes(n) : sold.has(n),
          picked: !auth.isAdmin && marked.includes(n),
          winner: winners.has(n),
        }"
        :title="winners.get(n)"
      >
        <input v-model="marked" type="checkbox" :value="n" :disabled="locked(n)" />
        <PhTrophy v-if="winners.has(n)" weight="fill" aria-hidden="true" />
        <span>{{ n }}</span>
      </label>
    </fieldset>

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
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(2.75rem, 1fr));
  gap: 0.35rem;
  margin: 0;
  padding: 0;
  border: 0;
}
.num {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 2.75rem;
  border-radius: 10px;
  border: 2px solid var(--green);
  background: #fff;
  color: var(--green-dark);
  font: 600 0.95rem var(--font-head);
  cursor: pointer;
  user-select: none;
}
.num input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}
.num:has(input:focus-visible) {
  outline: 3px solid var(--orange);
  outline-offset: 2px;
}
.num.picked {
  background: var(--coral-strong);
  border-color: var(--coral-strong);
  color: #fff;
}
.num.sold {
  border-color: var(--line);
  background: var(--cream);
  color: var(--muted);
  cursor: default;
}
.admin .num.sold {
  cursor: pointer;
}
.num.sold span {
  text-decoration: line-through;
  text-decoration-color: var(--coral);
  text-decoration-thickness: 2px;
}
.num.winner {
  border-color: var(--orange);
  background: var(--alert);
  color: var(--ink);
}
.num.winner svg {
  position: absolute;
  top: 2px;
  right: 3px;
  font-size: 0.7rem;
}
.num:has(input:disabled):not(.sold, .winner) {
  opacity: 0.55;
  cursor: default;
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
