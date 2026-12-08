<script setup lang="ts">
import { PhArrowCounterClockwise, PhTrophy, PhX } from '@phosphor-icons/vue'
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import ConfettiBurst from '@/components/ConfettiBurst.vue'
import RaffleTicket from '@/components/RaffleTicket.vue'
import { ask } from '@/lib/confirm'
import { useOverlay } from '@/lib/overlay'
import { whatsappDisplay } from '@/lib/people'
import { buyerOf, raffleDrawn } from '@/lib/raffle'
import { api } from '@/services/api'
import type { Fundraiser, Raffle } from '@/types/models'

/**
 * Admin: the draw, made to be filmed. Full screen, one prize at a time: type
 * the number drawn, the numbers roll and land on it with its buyer and
 * confetti, then confirm the prize and go on to the next one. The phone is
 * only shown if chosen at the start. Sales must be closed first.
 */
const props = defineProps<{ id: string }>()
const router = useRouter()

type Phase = 'intro' | 'enter' | 'rolling' | 'reveal' | 'done'

const fundraiser = ref<(Fundraiser & { raffle: Raffle }) | null>(null)
const loaded = ref(false)
const phase = ref<Phase>('intro')
const current = ref(0)
const typed = ref('')
const shown = ref(0) // the number on screen while rolling
const showPhone = ref(false)
const busy = ref(false)
const error = ref('')
const root = ref<HTMLElement | null>(null)
const input = ref<HTMLInputElement | null>(null)
const confetti = ref<InstanceType<typeof ConfettiBurst> | null>(null)
useOverlay(root)

api
  .listFundraisers()
  .then((list) => {
    const f = list.find((x) => x.id === props.id)
    fundraiser.value = f?.raffle ? { ...f, raffle: f.raffle } : null
  })
  .catch((e) => (error.value = (e as Error).message))
  .finally(() => (loaded.value = true))

const raffle = computed(() => fundraiser.value?.raffle ?? null)
const prizes = computed(() => raffle.value?.prizes ?? [])
const prize = computed(() => prizes.value[current.value])
const number = computed(() => Number(typed.value))
const buyer = computed(() => (raffle.value ? buyerOf(raffle.value, number.value) : undefined))
const nextUndrawn = computed(() => prizes.value.findIndex((p) => p.winning_number === null))
const ordinal = (i: number) => `${i + 1}º prêmio`

function close() {
  if (window.history.state?.back) router.back()
  else router.push({ name: 'fundraisers' })
}

async function start() {
  error.value = ''
  if (nextUndrawn.value < 0) {
    phase.value = 'done'
    return
  }
  await enter(nextUndrawn.value)
}

async function enter(i: number) {
  current.value = i
  typed.value = ''
  error.value = ''
  phase.value = 'enter'
  await nextTick()
  input.value?.focus()
}

/** The typed number must be sold and not have won another prize. */
function problem(): string {
  const r = raffle.value!
  const n = number.value
  if (!Number.isInteger(n) || n < 1 || n > r.number_count) return `Digite um número de 1 a ${r.number_count}.`
  if (!r.sold_numbers.includes(n)) return `O número ${n} não foi vendido. Sorteie outro.`
  const other = r.prizes.find((p, i) => i !== current.value && p.winning_number === n)
  if (other) return `O número ${n} já ganhou ${other.name}. Sorteie outro.`
  return ''
}

let timer: ReturnType<typeof setTimeout> | undefined
onBeforeUnmount(() => clearTimeout(timer))

/** Numbers spin through the sold ones, slowing down, and land on the typed one. */
function check() {
  error.value = problem()
  if (error.value) return
  const sold = raffle.value!.sold_numbers
  const target = number.value
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || sold.length < 2) return reveal()
  phase.value = 'rolling'
  let delay = 45
  const spin = () => {
    if (delay > 260) {
      shown.value = target
      timer = setTimeout(reveal, 250)
      return
    }
    let n = shown.value
    while (n === shown.value) n = sold[Math.floor(Math.random() * sold.length)]
    shown.value = n
    delay *= 1.12
    timer = setTimeout(spin, delay)
  }
  spin()
}

async function reveal() {
  shown.value = number.value
  phase.value = 'reveal'
  await nextTick()
  confetti.value?.burst()
}

async function confirm() {
  busy.value = true
  error.value = ''
  try {
    const f = await api.setRaffleWinner(props.id, current.value, number.value)
    fundraiser.value = { ...f, raffle: f.raffle! }
    if (nextUndrawn.value < 0) {
      phase.value = 'done'
      await nextTick()
      confetti.value?.burst()
    } else await enter(nextUndrawn.value)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

/** Undo one prize and draw it again. */
async function redo(i: number) {
  const p = prizes.value[i]
  const ok = await ask({
    title: `Sortear de novo ${p.name}?`,
    message: `O número ${p.winning_number} deixa de ser o ganhador.`,
    confirm: 'Sortear de novo',
  })
  if (!ok) return
  busy.value = true
  try {
    const f = await api.setRaffleWinner(props.id, i, null)
    fundraiser.value = { ...f, raffle: f.raffle! }
    await enter(i)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

async function closeSales() {
  busy.value = true
  try {
    const f = await api.closeRaffleSales(props.id)
    fundraiser.value = { ...f, raffle: f.raffle! }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

async function reopenSales() {
  const ok = await ask({
    title: 'Reabrir as vendas?',
    message: 'O público volta a escolher números pelo site.',
    confirm: 'Reabrir vendas',
  })
  if (!ok) return
  busy.value = true
  try {
    await api.reopenRaffleSales(props.id)
    close()
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

const winnerOf = (n: number | null) => (n !== null && raffle.value ? buyerOf(raffle.value, n) : undefined)
</script>

<template>
  <div ref="root" class="draw" role="dialog" aria-modal="true" aria-label="Sorteio da rifa" tabindex="-1">
    <ConfettiBurst ref="confetti" />
    <header class="top">
      <button type="button" class="close" aria-label="Sair do sorteio" @click="close">
        <PhX aria-hidden="true" />
      </button>
      <p v-if="fundraiser && phase !== 'intro' && phase !== 'done'" class="title">{{ fundraiser.title }}</p>
    </header>

    <main class="stage">
      <p v-if="!loaded" class="muted">Carregando…</p>
      <p v-else-if="!fundraiser" class="muted">{{ error || 'Esta rifa não foi encontrada.' }}</p>
      <p v-else-if="!prizes.length" class="muted">Esta rifa não tem prêmios. Adicione-os em Editar pedido.</p>

      <!-- Before the draw: what's at stake, and whether to show phones. -->
      <section v-else-if="phase === 'intro'" class="intro">
        <p class="cause">{{ fundraiser.title }}</p>
        <h1>Sorteio <span class="script">da rifa</span></h1>
        <p class="lead">
          {{ raffle!.sold_numbers.length }} números vendidos ·
          {{ prizes.length === 1 ? '1 prêmio' : `${prizes.length} prêmios` }}
        </p>
        <ol class="prize-list">
          <li v-for="(p, i) in prizes" :key="i">
            <span class="ord">{{ i + 1 }}º</span>
            <span class="name">{{ p.name }}</span>
            <span v-if="p.winning_number !== null" class="got"
              ><PhTrophy weight="fill" aria-hidden="true" />{{ p.winning_number }}</span
            >
          </li>
        </ol>
        <template v-if="raffle!.sales_closed_at">
          <label class="switch">
            <input v-model="showPhone" type="checkbox" />
            <span>Mostrar o WhatsApp de quem ganhar</span>
          </label>
          <button type="button" class="btn big" @click="start">
            {{ nextUndrawn < 0 ? 'Ver ganhadores' : raffleDrawn(raffle!) ? 'Continuar' : 'Começar' }}
          </button>
          <button
            v-if="!raffleDrawn(raffle!)"
            type="button"
            class="link"
            :disabled="busy"
            @click="reopenSales"
          >
            Reabrir as vendas
          </button>
        </template>
        <template v-else>
          <p class="note">
            As vendas ainda estão abertas. Encerre-as para que ninguém escolha números durante o sorteio.
          </p>
          <button type="button" class="btn big" :disabled="busy" @click="closeSales">Encerrar vendas</button>
        </template>
      </section>

      <!-- One prize: type the number drawn. -->
      <form v-else-if="phase === 'enter'" class="enter" @submit.prevent="check">
        <p class="ord-big">{{ ordinal(current) }}</p>
        <h1 class="prize-name">{{ prize.name }}</h1>
        <label class="num-label" for="drawn">Número sorteado</label>
        <input
          id="drawn"
          ref="input"
          v-model="typed"
          class="num-input"
          inputmode="numeric"
          pattern="[0-9]*"
          autocomplete="off"
          maxlength="4"
          placeholder="?"
          @input="error = ''"
        />
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <button type="submit" class="btn big" :disabled="!typed.trim()">Conferir</button>
      </form>

      <!-- The roll and the winner. -->
      <section v-else-if="phase === 'rolling' || phase === 'reveal'" class="reveal">
        <p class="ord-big">{{ ordinal(current) }} · {{ prize.name }}</p>
        <RaffleTicket :number="shown" :landed="phase === 'reveal'" aria-live="polite" />
        <template v-if="phase === 'reveal'">
          <p v-if="buyer" class="winner-name">{{ buyer.name }}</p>
          <p v-else class="winner-name nameless">Número vendido sem nome</p>
          <p v-if="showPhone && buyer?.whatsapp" class="phone">{{ whatsappDisplay(buyer.whatsapp) }}</p>
          <p v-if="error" class="error" role="alert">{{ error }}</p>
          <div class="reveal-actions">
            <button type="button" class="btn big" :disabled="busy" @click="confirm">
              {{ busy ? 'Salvando…' : 'Confirmar prêmio' }}
            </button>
            <button type="button" class="btn ghost" :disabled="busy" @click="enter(current)">
              Corrigir número
            </button>
          </div>
        </template>
      </section>

      <!-- Everyone who won. -->
      <section v-else class="done">
        <p class="cause">{{ fundraiser.title }}</p>
        <h1>Ganhadores<PhTrophy weight="fill" aria-hidden="true" /></h1>
        <ol class="winners">
          <li v-for="(p, i) in prizes" :key="i">
            <span class="ticket-small">{{ p.winning_number }}</span>
            <span class="who">
              <span class="name">{{ winnerOf(p.winning_number)?.name ?? 'Sem nome' }}</span>
              <span class="muted">{{ p.name }}</span>
              <span v-if="showPhone && winnerOf(p.winning_number)?.whatsapp" class="muted">{{
                whatsappDisplay(winnerOf(p.winning_number)!.whatsapp!)
              }}</span>
            </span>
            <button
              type="button"
              class="redo"
              :aria-label="`Sortear de novo ${p.name}`"
              title="Sortear de novo"
              :disabled="busy"
              @click="redo(i)"
            >
              <PhArrowCounterClockwise aria-hidden="true" />
            </button>
          </li>
        </ol>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <button type="button" class="btn big" @click="close">Concluir</button>
      </section>
    </main>
  </div>
</template>

<style scoped>
.draw {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  background: radial-gradient(circle at 50% 30%, #fff 0, transparent 60%), var(--cream);
  color: var(--ink);
  outline: none;
  padding: env(safe-area-inset-top) 0 env(safe-area-inset-bottom);
}
.top {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1rem;
}
.close {
  display: grid;
  place-items: center;
  flex: none;
  width: 2.5rem;
  height: 2.5rem;
  border: none;
  border-radius: 999px;
  background: rgba(62, 42, 32, 0.06);
  color: var(--muted);
  font-size: 1.2rem;
  cursor: pointer;
}
.title {
  margin: 0;
  font: 600 1rem var(--font-head);
  color: var(--muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.stage {
  flex: 1;
  display: grid;
  place-items: center;
  padding: 1rem 1.25rem 2.5rem;
  text-align: center;
}
.stage > * {
  width: 100%;
  max-width: 28rem;
}
h1 {
  margin: 0;
  font: 600 2.2rem/1.15 var(--font-head);
}
.cause {
  margin: 0 0 0.3rem;
  font: 600 1.05rem/1.3 var(--font-head);
  color: var(--green-dark);
}
.lead {
  margin: 0.4rem 0 1.2rem;
  color: var(--muted);
}
.prize-list {
  list-style: none;
  margin: 0 0 1.5rem;
  padding: 0;
  text-align: left;
}
.prize-list li {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.65rem 0.9rem;
  margin-bottom: 0.4rem;
  border-radius: 14px;
  background: #fff;
  box-shadow: var(--shadow);
}
.ord {
  font: 600 0.95rem var(--font-head);
  color: var(--coral-strong);
}
.prize-list .name {
  flex: 1;
  font-weight: 700;
}
.got {
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  font: 600 1rem var(--font-head);
  color: var(--green-dark);
}
.got svg {
  color: var(--orange);
}
.switch {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
  margin-bottom: 1.2rem;
  font-weight: 700;
  cursor: pointer;
}
.switch input {
  width: 1.3rem;
  height: 1.3rem;
  min-height: 0;
  accent-color: var(--green);
}
.note {
  margin: 0 0 1rem;
  color: var(--muted);
}
.btn.big {
  width: 100%;
  min-height: 56px;
  font-size: 1.2rem;
}
.link {
  margin-top: 1rem;
  border: none;
  background: none;
  color: var(--muted);
  font: inherit;
  text-decoration: underline;
  cursor: pointer;
}
.ord-big {
  margin: 0;
  font: 600 1.1rem var(--font-head);
  color: var(--coral-strong);
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
.prize-name {
  margin: 0.3rem 0 2rem;
  font-size: 2.4rem;
  overflow-wrap: anywhere;
}
.num-label {
  display: block;
  margin-bottom: 0.5rem;
  font-weight: 700;
  color: var(--muted);
}
.num-input {
  width: 11rem;
  min-height: 0;
  margin: 0 auto 1rem;
  padding: 0.4rem 0.5rem;
  border: 3px solid var(--green);
  border-radius: 24px;
  text-align: center;
  font: 600 4.5rem/1 var(--font-head);
  color: var(--green-dark);
}
.num-input::placeholder {
  color: var(--line);
}
.error {
  margin: 0 0 1rem;
}
.winner-name {
  margin: 0;
  font: 600 2.4rem/1.15 var(--font-head);
  color: var(--green-dark);
  animation: rise 0.5s 0.15s both ease-out;
  overflow-wrap: anywhere;
}
.winner-name.nameless {
  font-size: 1.5rem;
  color: var(--muted);
}
.phone {
  margin: 0.4rem 0 0;
  font: 600 1.4rem var(--font-head);
  color: var(--muted);
  animation: rise 0.5s 0.3s both ease-out;
}
.reveal-actions {
  display: grid;
  gap: 0.6rem;
  margin-top: 2rem;
  animation: rise 0.4s 0.6s both ease-out;
}
.done h1 {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  margin-bottom: 1.2rem;
}
.done h1 svg {
  color: var(--orange);
}
.winners {
  list-style: none;
  margin: 0 0 1.5rem;
  padding: 0;
  text-align: left;
}
.winners li {
  display: flex;
  align-items: center;
  gap: 0.9rem;
  padding: 0.7rem 0.9rem;
  margin-bottom: 0.5rem;
  border-radius: 16px;
  background: #fff;
  box-shadow: var(--shadow);
  animation: rise 0.4s both ease-out;
}
.winners li:nth-child(2) {
  animation-delay: 0.1s;
}
.winners li:nth-child(3) {
  animation-delay: 0.2s;
}
.winners li:nth-child(n + 4) {
  animation-delay: 0.3s;
}
.ticket-small {
  display: grid;
  place-items: center;
  flex: none;
  width: 3.4rem;
  height: 3.4rem;
  border-radius: 12px;
  background: var(--green);
  color: #fff;
  font: 600 1.5rem var(--font-head);
}
.who {
  flex: 1;
  display: grid;
  min-width: 0;
}
.who .name {
  font: 600 1.25rem var(--font-head);
  color: var(--green-dark);
  overflow-wrap: anywhere;
}
.redo {
  display: grid;
  place-items: center;
  flex: none;
  width: 2.5rem;
  height: 2.5rem;
  border: 2px solid var(--line);
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}
@keyframes rise {
  from {
    opacity: 0;
    transform: translateY(14px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .winner-name,
  .phone,
  .reveal-actions,
  .winners li {
    animation: none;
  }
}
</style>
