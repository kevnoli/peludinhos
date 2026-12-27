<script setup lang="ts">
import {
  PhHeart,
  PhHouse,
  PhImage,
  PhLock,
  PhMagnifyingGlass,
  PhNotePencil,
  PhPawPrint,
  PhPlusRegular,
  PhSealCheck,
  PhShareNetwork,
} from '@/lib/icons'
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import AddTimelineEntry from '@/components/AddTimelineEntry.vue'
import AdoptionSheet from '@/components/AdoptionSheet.vue'
import AnimalTimeline from '@/components/AnimalTimeline.vue'
import BackLink from '@/components/BackLink.vue'
import AnimalDetailSkeleton from '@/components/skeletons/AnimalDetailSkeleton.vue'
import TimelineSkeleton from '@/components/skeletons/TimelineSkeleton.vue'
import ExpenseList from '@/components/ExpenseList.vue'
import ExpenseSheet from '@/components/ExpenseSheet.vue'
import FosterSheet from '@/components/FosterSheet.vue'
import FundraiserCard from '@/components/FundraiserCard.vue'
import PhotoCarousel from '@/components/PhotoCarousel.vue'
import PixCard from '@/components/PixCard.vue'
import ReturnSheet from '@/components/ReturnSheet.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import StatusSheet from '@/components/StatusSheet.vue'
import { ask } from '@/lib/confirm'
import { article } from '@/lib/animal'
import { availableTemplates } from '@/lib/cards'
import { dateLong, money } from '@/lib/format'
import { needsStatus } from '@/lib/people'
import {
  fivFelvLabel,
  sexLabel,
  sizeLabel,
  speciesFallback,
  speciesIcon,
  speciesLabel,
  statusLabel,
} from '@/lib/labels'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { keptAnimal, pageKeeper } from '@/services/keptAnimals'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type {
  Animal,
  AnimalExpenses,
  AnimalStatus,
  Fundraiser,
  ID,
  Photo,
  TimelineEntry,
} from '@/types/models'

const props = defineProps<{ slug: string }>()
const auth = useAuthStore()
const settings = useSettingsStore()
settings.ensure()

const animal = shallowRef<Animal | null>(null)
const timeline = ref<TimelineEntry[]>([])
const fundraisers = ref<Fundraiser[]>([])
const spending = ref<AnimalExpenses | null>(null)
const spendingError = ref('')
const expenseEditor = ref<{ id?: ID } | null>(null)
const loading = ref(true)
/** The timeline, requests and spending on screen are this animal's. */
const complete = ref(false)
/** The list already downloaded this animal's small photo. */
const seen = ref(false)
const error = ref('')
const adding = ref(false)
const addingRequest = ref(false)
const { toast, flash } = useToast()
let loadSequence = 0

const loadRest = (a: Animal) =>
  Promise.all([
    api.listTimeline(a),
    api.listFundraisers({ animalSlug: a.slug }),
    api.animalExpenses(a.slug).then(
      (value) => ({ value, error: '' }),
      (e: Error) => ({ value: null, error: e.message }),
    ),
  ])

async function load(restart = false) {
  const sequence = ++loadSequence
  const slug = props.slug
  if (restart || animal.value?.slug !== slug) {
    // Coming from the list or opened before: the page starts from what it already had.
    const kept = keptAnimal(auth.isAdmin, slug)
    animal.value = kept?.animal ?? null
    timeline.value = kept?.extras?.timeline ?? []
    fundraisers.value = kept?.extras?.fundraisers ?? []
    spending.value = kept?.extras?.spending ?? null
    complete.value = !!kept?.extras
    seen.value = !!kept
    expenseEditor.value = null
  }
  loading.value = true
  error.value = ''
  spendingError.value = ''
  try {
    const keepPage = pageKeeper(auth.isAdmin)
    const known = animal.value
    if (known) document.title = `${known.name} · Peludinhos`
    const early = known && loadRest(known)
    early?.catch(() => {}) // Handled below, unless the animal itself fails or is gone.
    const a = await api.getAnimal(slug)
    if (sequence !== loadSequence) return
    animal.value = a
    if (a) {
      document.title = `${a.name} · Peludinhos`
      const [t, f, e] = await (early ?? loadRest(a))
      if (sequence !== loadSequence) return
      timeline.value = t
      fundraisers.value = f
      spending.value = e.value
      spendingError.value = e.error
      complete.value = true
      // Without the spending, the next visit should ask again before showing it.
      if (e.value) keepPage(a, { timeline: t, fundraisers: f, spending: e.value })
    }
  } catch (e) {
    if (sequence === loadSequence) error.value = (e as Error).message
  } finally {
    if (sequence === loadSequence) loading.value = false
  }
}
watch(
  () => [props.slug, auth.isAdmin] as const,
  ([, admin], old) => {
    const ended = !!old?.[1] && !admin
    void load(ended)
    if (ended) closeAdmin()
  },
  { immediate: true },
)
// Back online: refresh (it may be stale, or never loaded).
const refresh = () => load()
onMounted(() => window.addEventListener('online', refresh))
onBeforeUnmount(() => window.removeEventListener('online', refresh))

// No photo yet: the per-species drawing, so the page never has an empty frame.
const photos = computed<Photo[]>(() => {
  const a = animal.value
  if (!a) return []
  if (a.photos.length) return a.photos
  const url = speciesFallback[a.species]
  return [
    {
      id: 'fallback',
      url,
      thumb_url: url,
      width: 640,
      height: 640,
      caption: '',
      is_cover: true,
      position: 0,
      is_pdf: false,
    },
  ]
})
// Same rule the image page uses to list templates (adoption, missing, open request).
const hasCardTemplate = computed(
  () =>
    !!animal.value &&
    availableTemplates({
      animal: animal.value,
      requests: fundraisers.value,
    }).length > 0,
)
async function onRequestSaved() {
  addingRequest.value = false
  await load()
  flash('Pedido publicado!')
}

function onRequestDeleted(fundraiser: Fundraiser) {
  fundraisers.value = fundraisers.value.filter((item) => item.id !== fundraiser.id)
  void load() // Replaces a refresh that started before this change.
  flash('Pedido excluído.')
}

function onRequestUpdated(fundraiser: Fundraiser, message: string) {
  // An edit can move the request to another animal: then it leaves this page.
  fundraisers.value = fundraisers.value
    .map((item) => (item.id === fundraiser.id ? fundraiser : item))
    .filter((item) => item.animal?.id === animal.value?.id)
  void load()
  flash(message)
}

async function onExpenseChanged(message: string) {
  expenseEditor.value = null
  await load()
  flash(message)
}

async function onSaved() {
  adding.value = false
  await load()
  flash('Registro adicionado!')
}

async function onTimelineChanged(msg: string) {
  await load()
  flash(msg)
}

// --- adoption and foster stays (spec §5) ---
const adopting = ref(false)
const fostering = ref(false)
const returning = ref(false)
function openFlow(flow: 'adoption' | 'foster') {
  adding.value = false
  if (flow === 'adoption') adopting.value = true
  else fostering.value = true
}
async function onFlowSaved(msg: string) {
  adopting.value = fostering.value = returning.value = false
  await load()
  flash(msg)
}

/** The "E agora…?" sheet: ending a stay, or a delete that needs the new status. */
const statusAsk = ref<{
  title: string
  message?: string
  withDate: boolean
  submitLabel: string
  danger?: boolean
  run: (status: AnimalStatus, date: string) => Promise<unknown>
  done: string
} | null>(null)
const statusSheet = ref<InstanceType<typeof StatusSheet> | null>(null)
async function onStatusChosen(status: AnimalStatus, date: string) {
  const ask = statusAsk.value
  if (!ask) return
  try {
    await ask.run(status, date)
    statusAsk.value = null
    await load()
    flash(ask.done)
  } catch (e) {
    statusSheet.value?.fail((e as Error).message)
  }
}

function endStay() {
  const stay = animal.value?.current_stay
  if (!stay) return
  statusAsk.value = {
    title: `Encerrar LT · ${animal.value!.name}`,
    withDate: true,
    submitLabel: 'Encerrar LT',
    run: (status, date) => api.endFosterStay(stay.id, { ended_at: date, next_status: status }),
    done: 'LT encerrado.',
  }
}

async function removeRelation(kind: 'adoption' | 'stay') {
  const a = animal.value
  const rel = kind === 'adoption' ? a?.active_adoption : a?.current_stay
  if (!a || !rel) return
  const what = kind === 'adoption' ? 'a adoção' : 'o LT'
  const message =
    kind === 'adoption'
      ? `Com ${rel.person.full_name}. Use isso só para corrigir um registro feito por engano: o "Adotad${article(a)}!" sai da linha do tempo junto.`
      : `Com ${rel.person.full_name}. Use isso só para corrigir um registro feito por engano.`
  const del = kind === 'adoption' ? api.deleteAdoption : api.deleteFosterStay
  const askStatus = () =>
    (statusAsk.value = {
      title: `Excluir ${what} de ${a.name}?`,
      message,
      withDate: false,
      submitLabel: 'Excluir',
      danger: true,
      run: (status) => del(rel.id, status),
      done: 'Excluído.',
    })
  // The status depends on it (Adotado needs the adoption, Em LT the stay):
  // one sheet confirms and asks "E agora…?" together (spec §5).
  if (a.status === (kind === 'adoption' ? 'adopted' : 'in_foster')) return askStatus()
  const ok = await ask({ title: `Excluir ${what} de ${a.name}?`, message, confirm: 'Excluir', danger: true })
  if (!ok) return
  try {
    await del(rel.id)
    await load()
    flash('Excluído.')
  } catch (e) {
    if (!needsStatus(e)) return flash((e as Error).message)
    askStatus()
  }
}

/** The session ended (401): the admin's data leaves the screen, open sheets too. */
function closeAdmin() {
  adding.value = addingRequest.value = false
  adopting.value = fostering.value = returning.value = false
  statusAsk.value = null
  flash('Sua sessão expirou. Entre de novo.', true)
}

async function share() {
  if (!animal.value) return
  const url = `${location.origin}/animais/${animal.value.slug}`
  const data = {
    title: `${animal.value.name} · Peludinhos`,
    text: `Conheça ${animal.value.name} (${statusLabel[animal.value.status]})`,
    url,
  }
  if (navigator.share) {
    try {
      await navigator.share(data)
    } catch {
      /* cancelled */
    }
  } else {
    try {
      await navigator.clipboard.writeText(url)
      flash('Link copiado!')
    } catch {
      flash(`Não deu para copiar. O link é ${url}`, true)
    }
  }
}
</script>

<template>
  <BackLink :to="{ name: 'animals' }" />
  <AnimalDetailSkeleton v-if="loading && !animal" />
  <p v-else-if="error && !animal" class="empty">{{ error }}</p>
  <div v-else-if="!animal" class="empty">
    <PhPawPrint class="empty-icon" aria-hidden="true" />
    <p>Não encontramos esse peludinho.</p>
    <RouterLink to="/" class="btn">Ver todos</RouterLink>
  </div>
  <article v-else class="detail">
    <div class="layout">
      <PhotoCarousel
        class="gallery card"
        :photos="photos"
        :preview="seen"
        :alt="animal.photos.length ? `Foto de ${animal.name}` : 'Ilustração'"
      />

      <div class="info">
        <div class="title">
          <h1>{{ animal.name }}</h1>
          <StatusBadge :status="animal.status" />
          <RouterLink
            v-if="auth.isAdmin"
            :to="{ name: 'animal-edit', params: { id: animal.id } }"
            class="btn small ghost edit"
          >
            <PhNotePencil aria-hidden="true" />Editar
          </RouterLink>
        </div>
        <div v-if="animal.status === 'missing' && settings.settings" class="missing-alert" role="alert">
          <strong
            ><PhMagnifyingGlass aria-hidden="true" /> {{ animal.name }} está desaparecid{{
              article(animal)
            }}!</strong
          >
          <span v-if="animal.current_location"
            >Vist{{ article(animal) }} por último: {{ animal.current_location }}.</span
          >
          <span v-if="settings.settings.adoption_contact_phone">
            Se você viu, avise{{
              settings.settings.adoption_contact_name ? ` ${settings.settings.adoption_contact_name}` : ''
            }}:
            <a :href="`tel:${settings.settings.adoption_contact_phone}`">{{
              settings.settings.adoption_contact_phone
            }}</a>
          </span>
        </div>
        <div class="chips">
          <span class="chip green">
            <component :is="speciesIcon[animal.species]" aria-hidden="true" />{{
              speciesLabel[animal.species]
            }}
          </span>
          <span class="chip green">{{ sexLabel[animal.sex] }}</span>
          <span v-if="animal.age_estimate" class="chip orange">{{ animal.age_estimate }}</span>
          <span v-if="animal.species === 'dog' && animal.size" class="chip">{{
            sizeLabel[animal.size]
          }}</span>
        </div>
        <ul v-if="animal.traits.length" class="traits">
          <li v-for="t in animal.traits" :key="t"><PhSealCheck aria-hidden="true" /> {{ t }}</li>
        </ul>
        <p class="description">{{ animal.description }}</p>
        <dl class="facts">
          <template v-if="animal.found_location">
            <dt>Encontrado em</dt>
            <dd>{{ animal.found_location }}</dd>
          </template>
          <dt>Resgate</dt>
          <dd>{{ dateLong(animal.rescued_at) }}</dd>
          <template v-if="animal.current_location">
            <dt>{{ animal.status === 'missing' ? `Vist${article(animal)} por último` : 'Onde está' }}</dt>
            <dd>{{ animal.current_location }}</dd>
          </template>
          <template v-if="animal.species === 'cat' && animal.fiv_felv">
            <dt>FIV/FeLV</dt>
            <dd>{{ fivFelvLabel[animal.fiv_felv] }}</dd>
          </template>
        </dl>

        <div v-if="auth.isAdmin && animal.private_notes" class="notes">
          <span class="private-tag"><PhLock aria-hidden="true" />Só admin</span>
          <p>{{ animal.private_notes }}</p>
        </div>

        <div v-if="auth.isAdmin && (animal.active_adoption || animal.current_stay)" class="relations">
          <div v-if="animal.active_adoption" class="relation">
            <span class="private-tag"><PhHeart aria-hidden="true" />Adotante</span>
            <p>
              <RouterLink
                v-if="!animal.active_adoption.person.anonymized"
                :to="{ name: 'person', params: { id: animal.active_adoption.person.id } }"
                >{{ animal.active_adoption.person.full_name }}</RouterLink
              >
              <template v-else>{{ animal.active_adoption.person.full_name }}</template>
              <span class="muted"> · desde {{ dateLong(animal.active_adoption.since) }}</span>
            </p>
            <div class="relation-actions">
              <button v-if="animal.status === 'adopted'" class="btn small ghost" @click="returning = true">
                Registrar devolução
              </button>
              <button class="btn small ghost" @click="removeRelation('adoption')">Excluir</button>
            </div>
          </div>
          <div v-if="animal.current_stay" class="relation">
            <span class="private-tag"><PhHouse aria-hidden="true" />LT atual</span>
            <p>
              <RouterLink
                v-if="!animal.current_stay.person.anonymized"
                :to="{ name: 'person', params: { id: animal.current_stay.person.id } }"
                >{{ animal.current_stay.person.full_name }}</RouterLink
              >
              <template v-else>{{ animal.current_stay.person.full_name }}</template>
              <span class="muted"> · desde {{ dateLong(animal.current_stay.since) }}</span>
            </p>
            <div class="relation-actions">
              <button class="btn small ghost" @click="endStay">Encerrar LT</button>
              <button class="btn small ghost" @click="removeRelation('stay')">Excluir</button>
            </div>
          </div>
        </div>

        <div class="actions">
          <RouterLink
            v-if="hasCardTemplate"
            :to="{ name: 'animal-card', params: { slug: animal.slug } }"
            class="btn orange"
          >
            <PhImage aria-hidden="true" />Criar imagem
          </RouterLink>
          <button class="btn ghost" @click="share"><PhShareNetwork aria-hidden="true" />Compartilhar</button>
        </div>
      </div>
    </div>

    <div class="section-title">
      <h2>Linha do tempo</h2>
    </div>
    <TimelineSkeleton v-if="!complete && !error" />
    <p v-else-if="!complete" class="muted none">{{ error }}</p>
    <AnimalTimeline
      v-else
      :entries="timeline"
      :admin="auth.isAdmin"
      @changed="onTimelineChanged"
      @error="flash"
    />

    <template v-if="fundraisers.length || auth.isAdmin">
      <div class="section-title">
        <h2>Pedidos de ajuda</h2>
        <button v-if="auth.isAdmin" class="btn small" @click="addingRequest = true">
          <PhPlusRegular aria-hidden="true" />Novo<span class="visually-hidden"> pedido</span>
        </button>
      </div>
      <p v-if="complete && !fundraisers.length" class="muted none">Nenhum pedido para {{ animal.name }}.</p>
      <div class="stack">
        <FundraiserCard
          v-for="f in fundraisers"
          :key="f.id"
          :fundraiser="f"
          hide-animal
          @updated="onRequestUpdated"
          @deleted="onRequestDeleted"
        />
      </div>
    </template>

    <template v-if="spending?.expenses.length || spendingError || auth.isAdmin">
      <div class="section-title">
        <h2>Gastos com {{ article(animal) }} {{ animal.name }}</h2>
        <button v-if="auth.isAdmin" class="btn small" @click="expenseEditor = {}">
          <PhPlusRegular aria-hidden="true" />Novo<span class="visually-hidden"> gasto</span>
        </button>
      </div>
      <p v-if="spendingError" class="error" role="alert">{{ spendingError }}</p>
      <template v-else-if="spending?.expenses.length">
        <p class="expense-total">Total <strong>{{ money(spending.total_cents) }}</strong></p>
        <ExpenseList :expenses="spending.expenses" hide-animal class="card">
          <template v-if="auth.isAdmin" #default="{ expense }">
            <button
              class="btn small ghost"
              :aria-label="`Editar gasto: ${expense.description || money(expense.amount_cents)}`"
              @click="expenseEditor = { id: expense.id }"
            >
              Editar
            </button>
          </template>
        </ExpenseList>
      </template>
      <p v-else-if="!loading" class="muted none">Nenhum gasto registrado.</p>
    </template>

    <div class="section-title"><h2>Quer ajudar?</h2></div>
    <PixCard />

    <button v-if="auth.isAdmin && !adding" class="fab" @click="adding = true" aria-label="Adicionar registro">
      <PhPlusRegular aria-hidden="true" />
    </button>
    <AddTimelineEntry
      v-if="adding"
      :animal="animal"
      @close="adding = false"
      @saved="onSaved"
      @flow="openFlow"
    />
    <AdoptionSheet
      v-if="adopting"
      :animal="animal"
      @close="adopting = false"
      @saved="onFlowSaved('Adoção registrada!')"
    />
    <FosterSheet
      v-if="fostering"
      :animal="animal"
      @close="fostering = false"
      @saved="onFlowSaved('LT registrado!')"
    />
    <ReturnSheet
      v-if="returning && animal.active_adoption"
      :animal="animal"
      :adoption="animal.active_adoption"
      @close="returning = false"
      @saved="onFlowSaved('Devolução registrada.')"
    />
    <StatusSheet
      v-if="statusAsk"
      ref="statusSheet"
      :title="statusAsk.title"
      :message="statusAsk.message"
      :question="`E agora ${article(animal)} ${animal.name} está…?`"
      :with-date="statusAsk.withDate"
      :submit-label="statusAsk.submitLabel"
      :danger="statusAsk.danger"
      @choose="onStatusChosen"
      @close="statusAsk = null"
    />
    <AddFundraiser
      v-if="addingRequest"
      :animal="animal"
      @close="addingRequest = false"
      @saved="onRequestSaved"
    />
    <ExpenseSheet
      v-if="auth.isAdmin && expenseEditor"
      :animal-id="animal.id"
      :expense-id="expenseEditor.id"
      @close="expenseEditor = null"
      @saved="onExpenseChanged('Gasto salvo!')"
      @deleted="onExpenseChanged('Gasto excluído.')"
    />
    <div v-if="toast" class="toast" role="status">{{ toast }}</div>
  </article>
</template>

<style scoped src="@/views/detail.css"></style>
<style scoped>
.title h1 {
  font-family: var(--font-script);
  font-weight: 400;
  color: var(--orange);
  font-size: 2.6rem;
  margin: 0;
  /* Pacifico's descenders (p, g, j, q) hang ~0.45em below the baseline. */
  line-height: 1.5;
  padding-bottom: 0.2em;
}
.traits {
  list-style: none;
  padding: 0;
  margin: 0.8rem 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem 1rem;
  font-weight: 700;
}
/* Each trait stays on one line with its icon; the list wraps between them. */
.traits li {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
}
.traits svg {
  flex: none;
  color: var(--green);
  font-size: 1.15em;
}
.facts {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.3rem 0.8rem;
  margin: 0 0 1rem;
  font-size: 0.95rem;
}
.facts dt {
  font-weight: 700;
  color: var(--muted);
}
.facts dd {
  margin: 0;
}
.actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}
.edit {
  margin-left: auto;
}
.description {
  white-space: pre-line;
}
.notes {
  margin: 0 0 1rem;
  padding: 0.6rem 0.8rem;
  border: 1px dashed var(--brown);
  border-radius: 12px;
  background: #fff;
}
.notes p {
  margin: 0.3rem 0 0;
  white-space: pre-line;
}
.relations {
  display: grid;
  gap: 0.6rem;
  margin: 0 0 1rem;
}
.relation {
  padding: 0.6rem 0.8rem;
  border: 1px dashed var(--brown);
  border-radius: 12px;
  background: #fff;
}
.relation p {
  margin: 0.3rem 0 0.4rem;
  font-weight: 700;
}
.relation-actions {
  display: flex;
  gap: 0.4rem;
  flex-wrap: wrap;
}
.missing-alert {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  margin: 0.6rem 0;
  padding: 0.75rem 0.9rem;
  border-radius: 14px;
  background: var(--alert);
  color: var(--brown);
  border: 2px solid var(--brown);
}
.missing-alert strong {
  font-family: var(--font-head);
  font-size: 1.1rem;
}
.missing-alert a {
  color: var(--brown);
  font-weight: 700;
  white-space: nowrap;
}
.none {
  margin: 0;
}
.stack {
  display: grid;
  gap: 0.75rem;
}
.expense-total {
  display: flex;
  justify-content: space-between;
  margin: 0 0 0.5rem;
}
.fab {
  position: fixed;
  right: 16px;
  bottom: calc(80px + env(safe-area-inset-bottom));
  width: 60px;
  height: 60px;
  border-radius: 50%;
  border: none;
  background: var(--orange);
  color: var(--brown);
  font-size: 2rem;
  line-height: 1;
  box-shadow: 0 6px 20px rgba(242, 140, 40, 0.5);
  cursor: pointer;
  z-index: 30;
}
@media (min-width: 760px) {
  .fab {
    bottom: 24px;
  }
}
</style>
