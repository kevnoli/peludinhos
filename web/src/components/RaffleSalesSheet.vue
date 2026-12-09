<script setup lang="ts">
import { PhNotePencil, PhTrophy, PhWhatsappLogo, PhX } from '@phosphor-icons/vue'
import { computed, nextTick, ref, useId } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import RaffleGrid, { type NumberState } from '@/components/RaffleGrid.vue'
import { money } from '@/lib/format'
import { normalizeWhatsapp, whatsappDisplay } from '@/lib/people'
import { buyerLink, listNumbers } from '@/lib/raffle'
import { api } from '@/services/api'
import type { Fundraiser, Raffle, RaffleBuyer } from '@/types/models'

/**
 * Admin: who bought which numbers. Pick numbers on the grid, then say who
 * bought them (a new person or one already on the list); a buyer's numbers
 * light up when one of them is tapped. Names and phones are admin only.
 */
const props = defineProps<{ fundraiser: Fundraiser & { raffle: Raffle } }>()
const emit = defineEmits<{ close: []; saved: [fundraiser: Fundraiser] }>()

const raffle = computed(() => props.fundraiser.raffle)
const price = computed(() => raffle.value.price_cents)
// After "Encerrar vendas" the sold numbers are final: no selling or freeing,
// but the nameless ones can still get a buyer and names can be corrected.
const salesClosed = computed(() => !!raffle.value.sales_closed_at)

const original = raffle.value.buyers ?? []
const buyers = ref<RaffleBuyer[]>(original.map((b) => ({ ...b, numbers: [...b.numbers] })))
const owned = new Set(original.flatMap((b) => b.numbers))
// Sold without a name: marked before names were kept, or not known yet.
const loose = ref(new Set(raffle.value.sold_numbers.filter((n) => !owned.has(n))))

const tab = ref<'numbers' | 'buyers'>('numbers')
const selected = ref(new Set<number>())
const focused = ref<RaffleBuyer | null>(null)
const editing = ref<RaffleBuyer | null>(null)
const name = ref('')
const phone = ref('')
const query = ref('')
const busy = ref(false)
const error = ref('')
const listId = useId()

const prizeOf = computed(() => new Map(raffle.value.prizes.map((p) => [p.winning_number, p.name])))
const ownerOf = computed(() => {
  const m = new Map<number, RaffleBuyer>()
  for (const b of buyers.value) for (const n of b.numbers) m.set(n, b)
  return m
})
const soldCount = computed(() => ownerOf.value.size + loose.value.size)

const states = computed<NumberState[]>(() =>
  Array.from({ length: raffle.value.number_count }, (_, i) => {
    const n = i + 1
    const owner = ownerOf.value.get(n)
    const sold = !!owner || loose.value.has(n)
    return {
      sold,
      disabled: salesClosed.value && !sold,
      loose: loose.value.has(n),
      picked: selected.value.has(n),
      ring: !!owner && owner === focused.value,
      prize: prizeOf.value.get(n),
    }
  }),
)

// --- Picking numbers on the grid -------------------------------------------

/** A buyer's number shows who bought it; free and nameless ones get picked. */
function tap(n: number) {
  const owner = ownerOf.value.get(n)
  if (owner && !selected.value.size) {
    focused.value = focused.value === owner ? null : owner
    return
  }
  if (owner) return // finish the picked numbers first
  if (salesClosed.value && !loose.value.has(n)) return
  focused.value = null
  const next = new Set(selected.value)
  if (!next.delete(n)) next.add(n)
  selected.value = next
}

const picked = computed(() => [...selected.value].sort((a, b) => a - b))
const pickedLoose = computed(() => picked.value.filter((n) => loose.value.has(n)))
const pickedFree = computed(() => picked.value.filter((n) => !loose.value.has(n)))

const key = (s: string) => s.trim().toLocaleLowerCase('pt-BR')
/** The buyer the name typed refers to, to add the numbers to them. */
const match = computed(() => buyers.value.find((b) => key(b.name) === key(name.value)))

function onName() {
  if (match.value?.whatsapp && !phone.value) phone.value = whatsappDisplay(match.value.whatsapp)
}

const validPhone = (s: string) => {
  const d = normalizeWhatsapp(s)
  return !d || (d.length >= 12 && d.length <= 15)
}
const phoneOk = computed(() => validPhone(phone.value))

function clearPick() {
  selected.value = new Set()
  name.value = ''
  phone.value = ''
}

function sell() {
  if (!name.value.trim() || !phoneOk.value) return
  const wa = normalizeWhatsapp(phone.value) || null
  let b = match.value
  if (b) {
    b.numbers = [...b.numbers, ...picked.value].sort((x, y) => x - y)
    if (wa) b.whatsapp = wa
  } else {
    b = { name: name.value.trim(), whatsapp: wa, numbers: picked.value }
    buyers.value.push(b)
  }
  for (const n of picked.value) loose.value.delete(n)
  loose.value = new Set(loose.value)
  focused.value = buyers.value.find((x) => x.name === b.name) ?? null
  clearPick()
}

function sellNameless() {
  loose.value = new Set([...loose.value, ...pickedFree.value])
  clearPick()
}

/** Back to free; winners stay sold. */
function release() {
  loose.value = new Set([...loose.value].filter((n) => !selected.value.has(n) || prizeOf.value.has(n)))
  clearPick()
}

// --- The buyers list --------------------------------------------------------

const visible = computed(() => {
  const q = key(query.value)
  if (!q) return buyers.value
  const num = Number(q)
  return buyers.value.filter((b) => key(b.name).includes(q) || (num && b.numbers.includes(num)))
})

const rows = ref(new Map<RaffleBuyer, HTMLElement>())
function rowRef(b: RaffleBuyer, el: unknown) {
  if (el instanceof HTMLElement) rows.value.set(b, el)
  else rows.value.delete(b)
}

/** From the grid: the buyer's row, open for editing. */
async function edit(b: RaffleBuyer) {
  tab.value = 'buyers'
  query.value = ''
  editing.value = b
  await nextTick()
  rows.value.get(b)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
}

function freeNumber(b: RaffleBuyer, n: number) {
  if (salesClosed.value) return
  b.numbers = b.numbers.filter((x) => x !== n)
  if (!b.numbers.length) removeBuyer(b)
}

function removeBuyer(b: RaffleBuyer) {
  buyers.value = buyers.value.filter((x) => x !== b)
  if (focused.value === b) focused.value = null
  editing.value = null
}

// Stable keys for the rows (names change while editing).
const ids = new WeakMap<RaffleBuyer, number>()
let nextId = 0
function idOf(b: RaffleBuyer) {
  if (!ids.has(b)) ids.set(b, nextId++)
  return ids.get(b)!
}

const hasWinner = (b: RaffleBuyer) => b.numbers.some((n) => prizeOf.value.has(n))
const wonBy = (b: RaffleBuyer) => b.numbers.filter((n) => prizeOf.value.has(n))
const totalOf = (b: RaffleBuyer) =>
  `${b.numbers.length === 1 ? '1 número' : `${b.numbers.length} números`} · ${money(b.numbers.length * price.value)}`
const waHref = (b: RaffleBuyer) => (b.whatsapp ? buyerLink(props.fundraiser.title, raffle.value, b) : '')

// --- Saving -----------------------------------------------------------------

const body = computed(() => ({
  buyers: buyers.value.map((b) => ({
    name: b.name.trim(),
    whatsapp: b.whatsapp ? normalizeWhatsapp(b.whatsapp) : null,
    numbers: [...b.numbers].sort((x, y) => x - y),
  })),
  numbers: [...loose.value].sort((x, y) => x - y),
}))
const start = JSON.stringify({
  buyers: original,
  numbers: raffle.value.sold_numbers.filter((n) => !owned.has(n)),
})
const changed = computed(() => JSON.stringify(body.value) !== start)
const invalid = computed(() => {
  const b = buyers.value.find((x) => !x.name.trim() || !validPhone(x.whatsapp ?? ''))
  return b ? (b.name.trim() ? `WhatsApp inválido de ${b.name}.` : 'Falta o nome de um comprador.') : ''
})

async function submit() {
  error.value = ''
  busy.value = true
  try {
    emit('saved', await api.setRaffleSales(props.fundraiser.id, body.value))
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    title="Vendas da rifa"
    :can-save="changed && !invalid && !selected.size"
    :dirty="changed || selected.size > 0"
    :busy="busy"
    :error="error || invalid"
    @submit="submit"
    @close="emit('close')"
  >
    <p class="summary">
      <strong>{{ soldCount }}</strong> de {{ raffle.number_count }} vendidos ·
      {{ money(soldCount * price) }}
    </p>

    <div class="tabs" role="tablist">
      <button
        type="button"
        role="tab"
        :aria-selected="tab === 'numbers'"
        :class="{ on: tab === 'numbers' }"
        @click="tab = 'numbers'"
      >
        Números
      </button>
      <button
        type="button"
        role="tab"
        :aria-selected="tab === 'buyers'"
        :class="{ on: tab === 'buyers' }"
        @click="tab = 'buyers'"
      >
        Compradores ({{ buyers.length }})
      </button>
    </div>

    <template v-if="tab === 'numbers'">
      <p v-if="salesClosed" class="muted hint">
        Vendas encerradas: os números vendidos não mudam mais. Dá para dizer quem comprou os sem nome.
      </p>
      <p v-else class="muted hint">
        Toque nos números que alguém comprou e diga quem foi. Num número vendido, veja de quem é.
      </p>
      <RaffleGrid :states="states" label="Números da rifa" @tap="tap" />

      <!-- Stays at the bottom while the grid scrolls. -->
      <div v-if="picked.length" class="dock">
        <div class="dock-head">
          <p class="dock-title">
            <strong>{{ picked.length === 1 ? 'Número' : 'Números' }} {{ listNumbers(picked) }}</strong>
            · {{ money(picked.length * price) }}
          </p>
          <button type="button" class="close" aria-label="Desmarcar os números" @click="clearPick">
            <PhX aria-hidden="true" />
          </button>
        </div>
        <div class="who">
          <input
            v-model="name"
            :list="listId"
            maxlength="80"
            placeholder="Quem comprou"
            aria-label="Quem comprou"
            autocomplete="off"
            @change="onName"
          />
          <input
            v-model="phone"
            type="tel"
            inputmode="tel"
            placeholder="WhatsApp (opcional)"
            aria-label="WhatsApp de quem comprou"
            :class="{ bad: !phoneOk }"
          />
          <datalist :id="listId">
            <option v-for="b in buyers" :key="idOf(b)" :value="b.name" />
          </datalist>
        </div>
        <div class="dock-actions">
          <button type="button" class="btn small" :disabled="!name.trim() || !phoneOk" @click="sell">
            {{ match ? `Vender para ${match.name.split(' ')[0]}` : 'Vender' }}
          </button>
          <button v-if="pickedFree.length" type="button" class="btn small ghost" @click="sellNameless">
            Sem nome
          </button>
          <button
            v-if="pickedLoose.length && !salesClosed"
            type="button"
            class="btn small ghost"
            @click="release"
          >
            Liberar
          </button>
        </div>
      </div>

      <div v-else-if="focused" class="dock">
        <p class="dock-title"><strong>{{ focused.name }}</strong> · {{ totalOf(focused) }}</p>
        <p class="muted nums">{{ listNumbers(focused.numbers) }}</p>
        <div class="dock-actions">
          <a v-if="focused.whatsapp" :href="waHref(focused)" target="_blank" rel="noopener" class="btn small">
            <PhWhatsappLogo aria-hidden="true" />{{ whatsappDisplay(focused.whatsapp) }}
          </a>
          <button type="button" class="btn small ghost" @click="edit(focused)">
            <PhNotePencil aria-hidden="true" />Editar
          </button>
          <button type="button" class="btn small ghost" @click="focused = null">Fechar</button>
        </div>
      </div>
    </template>

    <template v-else>
      <input
        v-if="buyers.length > 5"
        v-model="query"
        type="search"
        class="search"
        placeholder="Buscar nome ou número"
        aria-label="Buscar comprador por nome ou número"
      />
      <p v-if="!buyers.length" class="muted hint">
        Ninguém ainda. Na aba Números, toque nos números vendidos e diga quem comprou.
      </p>
      <ul class="buyers">
        <li
          v-for="b in visible"
          :key="idOf(b)"
          :ref="(el) => rowRef(b, el)"
          class="buyer"
          :class="{ open: editing === b }"
        >
          <template v-if="editing === b">
            <label class="field">
              <span>Nome</span>
              <input v-model="b.name" maxlength="80" />
            </label>
            <label class="field">
              <span>WhatsApp</span>
              <input
                :value="b.whatsapp ? whatsappDisplay(b.whatsapp) : ''"
                type="tel"
                inputmode="tel"
                placeholder="Opcional"
                :class="{ bad: !validPhone(b.whatsapp ?? '') }"
                @input="b.whatsapp = normalizeWhatsapp(($event.target as HTMLInputElement).value) || null"
              />
            </label>
            <p v-if="!salesClosed" class="muted small">Toque no × para liberar um número.</p>
            <div class="chips">
              <span v-for="n in b.numbers" :key="n" class="chip">
                {{ n }}
                <PhTrophy v-if="prizeOf.has(n)" weight="fill" aria-label="sorteado" />
                <button
                  v-else-if="!salesClosed"
                  type="button"
                  class="x"
                  :aria-label="`Liberar o número ${n}`"
                  @click="freeNumber(b, n)"
                >
                  <PhX aria-hidden="true" />
                </button>
              </span>
            </div>
            <div class="row-actions">
              <button type="button" class="btn small" @click="editing = null">Pronto</button>
              <button
                v-if="!hasWinner(b) && !salesClosed"
                type="button"
                class="btn small ghost"
                @click="removeBuyer(b)"
              >
                Remover e liberar números
              </button>
            </div>
          </template>
          <template v-else>
            <div class="buyer-head">
              <div>
                <strong>{{ b.name }}</strong>
                <span class="muted"> · {{ totalOf(b) }}</span>
                <p class="muted nums">
                  {{ listNumbers(b.numbers) }}
                  <template v-for="n in wonBy(b)" :key="n">
                    <span class="won"
                      ><PhTrophy weight="fill" aria-hidden="true" /> {{ prizeOf.get(n) }}</span
                    >
                  </template>
                </p>
              </div>
              <div class="icons">
                <a
                  v-if="b.whatsapp"
                  :href="waHref(b)"
                  target="_blank"
                  rel="noopener"
                  class="icon"
                  :aria-label="`WhatsApp de ${b.name}`"
                  :title="whatsappDisplay(b.whatsapp)"
                >
                  <PhWhatsappLogo aria-hidden="true" />
                </a>
                <button type="button" class="icon" :aria-label="`Editar ${b.name}`" @click="editing = b">
                  <PhNotePencil aria-hidden="true" />
                </button>
              </div>
            </div>
          </template>
        </li>
      </ul>
      <p v-if="query && !visible.length" class="muted hint">Ninguém com esse nome ou número.</p>
      <p v-if="loose.size" class="muted loose">
        <strong>Sem nome:</strong> {{ listNumbers([...loose]) }}. Toque neles na aba Números para dizer quem
        comprou.
      </p>
    </template>
  </BottomSheet>
</template>

<style scoped>
.summary {
  margin: 0;
}
.hint {
  margin: 0 0 0.8rem;
  font-size: 0.85rem;
}
.tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: #fff;
  border-radius: 999px;
  padding: 4px;
  margin: 0.7rem 0 0.8rem;
  border: 1px solid var(--line);
}
.tabs button {
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 40px;
  font: 600 0.95rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.tabs button.on {
  background: var(--green);
  color: #fff;
}
/* The sheet's content pads 0.9rem; the dock covers it to sit flush. */
.dock {
  position: sticky;
  bottom: -0.9rem;
  margin: 0.8rem -1rem -0.9rem;
  padding: 0.7rem 1rem 0.9rem;
  background: var(--paper);
  border-top: 1px solid var(--line);
  box-shadow: 0 -6px 12px rgba(62, 42, 32, 0.08);
}
.dock-title {
  margin: 0 0 0.5rem;
}
.dock-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem;
}
.close {
  display: grid;
  place-items: center;
  flex: none;
  width: 2rem;
  height: 2rem;
  margin: -0.3rem -0.4rem 0 0;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 1.1rem;
  cursor: pointer;
}
.who {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.4rem;
  margin-bottom: 0.5rem;
}
@media (max-width: 420px) {
  .who {
    grid-template-columns: 1fr;
  }
}
.dock-actions,
.row-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
input.bad {
  border-color: var(--error);
}
.nums {
  margin: 0.1rem 0 0.5rem;
  font-size: 0.88rem;
}
.search {
  margin-bottom: 0.6rem;
}
.buyers {
  list-style: none;
  margin: 0;
  padding: 0;
}
.buyer {
  padding: 0.6rem 0;
  border-bottom: 1px solid var(--line);
}
.buyer.open {
  padding: 0.8rem 0;
}
.buyer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem;
}
.buyer-head .nums {
  margin: 0.1rem 0 0;
}
.icons {
  display: flex;
  gap: 0.3rem;
  flex: none;
}
.icon {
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
.won {
  margin-left: 0.4rem;
  color: var(--green-dark);
  font-weight: 700;
  white-space: nowrap;
}
.won svg {
  color: var(--orange);
}
.small {
  margin: 0 0 0.4rem;
  font-size: 0.82rem;
}
.chips {
  margin-bottom: 0.7rem;
}
.chip .x {
  display: grid;
  place-items: center;
  width: 1.6rem;
  height: 1.6rem;
  margin-right: -0.45rem;
  padding: 0;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: inherit;
  cursor: pointer;
}
.loose {
  margin-top: 0.8rem;
  font-size: 0.88rem;
}
</style>
