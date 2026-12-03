<script setup lang="ts">
import {
  PhArrowLeft,
  PhImage,
  PhLock,
  PhMagnifyingGlass,
  PhNotePencil,
  PhPawPrint,
  PhSealCheck,
  PhShareNetwork,
} from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import AddTimelineEntry from '@/components/AddTimelineEntry.vue'
import AnimalTimeline from '@/components/AnimalTimeline.vue'
import FundraiserCard from '@/components/FundraiserCard.vue'
import PhotoCarousel from '@/components/PhotoCarousel.vue'
import PixCard from '@/components/PixCard.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { article, traitList } from '@/lib/animal'
import { availableTemplates } from '@/lib/cards'
import { dateLong, money } from '@/lib/format'
import {
  categoryLabel,
  fivFelvLabel,
  sexLabel,
  sizeLabel,
  speciesFallback,
  speciesIcon,
  speciesLabel,
  statusLabel,
} from '@/lib/labels'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { Animal, Expense, Fundraiser, Photo, TimelineEntry } from '@/types/models'

const props = defineProps<{ slug: string }>()
const auth = useAuthStore()
const settings = useSettingsStore()
settings.ensure()

const animal = ref<Animal | null>(null)
const timeline = ref<TimelineEntry[]>([])
const fundraisers = ref<Fundraiser[]>([])
const expenses = ref<Expense[]>([])
const loading = ref(true)
const error = ref('')
const adding = ref(false)
const addingRequest = ref(false)
const toast = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    const a = await api.getAnimal(props.slug)
    animal.value = a
    if (a) {
      document.title = `${a.name} · Peludinhos`
      const [t, f, e] = await Promise.all([
        api.listTimeline(a),
        api.listFundraisers({ animalSlug: a.slug }),
        api.listAnimalExpenses(a.slug),
      ])
      timeline.value = t
      fundraisers.value = f
      expenses.value = e
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
watch(() => [props.slug, auth.isAdmin], load, { immediate: true })

function flash(msg: string) {
  toast.value = msg
  setTimeout(() => (toast.value = ''), 2500)
}

const traits = computed(() => (animal.value ? traitList(animal.value) : []))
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
      width: 800,
      height: 800,
      caption: '',
      is_cover: true,
      position: 0,
    },
  ]
})
// Same rule the image page uses to list templates (adoption, missing, open request).
const hasCardTemplate = computed(
  () =>
    !!animal.value &&
    availableTemplates({
      animal: animal.value,
      requests: fundraisers.value.filter((f) => f.status === 'open'),
    }).length > 0,
)
const spent = computed(() => expenses.value.reduce((s, e) => s + e.amount_cents, 0))

async function onRequestSaved() {
  addingRequest.value = false
  await load()
  flash('Pedido publicado!')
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
    await navigator.clipboard?.writeText(url)
    flash('Link copiado!')
  }
}
</script>

<template>
  <p v-if="loading && !animal" class="empty">Carregando…</p>
  <p v-else-if="error && !animal" class="empty">{{ error }}</p>
  <div v-else-if="!animal" class="empty">
    <PhPawPrint class="empty-icon" aria-hidden="true" />
    <p>Não encontramos esse peludinho.</p>
    <RouterLink to="/" class="btn">Ver todos</RouterLink>
  </div>
  <article v-else class="detail">
    <RouterLink to="/" class="back"><PhArrowLeft aria-hidden="true" /> Todos os animais</RouterLink>

    <div class="layout">
      <PhotoCarousel class="gallery card" :photos="photos" :alt="`Foto de ${animal.name}`" />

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
          <span>
            Visto por último: {{ animal.current_location }}. Se você viu, avise
            {{ settings.settings.adoption_contact_name }}:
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
        <ul v-if="traits.length" class="traits">
          <li v-for="t in traits" :key="t"><PhSealCheck aria-hidden="true" /> {{ t }}</li>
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
            <dt>{{ animal.status === 'missing' ? 'Visto por último' : 'Onde está' }}</dt>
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
    <AnimalTimeline :entries="timeline" :admin="auth.isAdmin" @changed="onTimelineChanged" @error="flash" />

    <template v-if="fundraisers.length || auth.isAdmin">
      <div class="section-title">
        <h2>Pedidos de ajuda</h2>
        <button v-if="auth.isAdmin" class="btn small" @click="addingRequest = true">+ Pedido</button>
      </div>
      <p v-if="!fundraisers.length" class="muted none">Nenhum pedido para {{ animal.name }}.</p>
      <div class="stack">
        <FundraiserCard v-for="f in fundraisers" :key="f.id" :fundraiser="f" hide-animal />
      </div>
    </template>

    <template v-if="expenses.length">
      <div class="section-title">
        <h2>Gastos com {{ animal.name }}</h2>
        <strong>{{ money(spent) }}</strong>
      </div>
      <ul class="card expenses">
        <li v-for="e in expenses" :key="e.id">
          <span>{{ categoryLabel[e.category] }} <small class="muted">· {{ e.description }}</small></span>
          <span class="amount">{{ money(e.amount_cents) }}</span>
        </li>
      </ul>
    </template>

    <div class="section-title"><h2>Quer ajudar?</h2></div>
    <PixCard />

    <button v-if="auth.isAdmin && !adding" class="fab" @click="adding = true" aria-label="Adicionar registro">
      +
    </button>
    <AddTimelineEntry v-if="adding" :animal="animal" @close="adding = false" @saved="onSaved" />
    <AddFundraiser
      v-if="addingRequest"
      :animal="animal"
      @close="addingRequest = false"
      @saved="onRequestSaved"
    />
    <div v-if="toast" class="toast" role="status">{{ toast }}</div>
  </article>
</template>

<style scoped>
.back {
  display: inline-block;
  margin-bottom: 0.75rem;
  font-weight: 700;
  text-decoration: none;
}
.layout {
  display: grid;
  gap: 1rem;
}
@media (min-width: 760px) {
  .layout {
    grid-template-columns: 1fr 1fr;
    align-items: start;
  }
}
.gallery {
  overflow: hidden;
}
.title {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}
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
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.3rem;
  font-weight: 700;
}
.traits svg {
  color: var(--green);
  font-size: 1.15em;
}
.empty-icon {
  font-size: 2.5rem;
  color: var(--muted);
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
.expenses {
  list-style: none;
  margin: 0;
  padding: 0.4rem 0.9rem;
}
.expenses li {
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.45rem 0;
  border-bottom: 1px dashed var(--line);
}
.expenses li:last-child {
  border: none;
}
.expenses .amount {
  font-weight: 700;
  white-space: nowrap;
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
  color: #fff;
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
