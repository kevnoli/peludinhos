<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import AddTimelineEntry from '@/components/AddTimelineEntry.vue'
import DogTimeline from '@/components/DogTimeline.vue'
import FundraiserCard from '@/components/FundraiserCard.vue'
import PhotoCarousel from '@/components/PhotoCarousel.vue'
import PixCard from '@/components/PixCard.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { availableTemplates } from '@/lib/cards'
import { dateLong, money } from '@/lib/format'
import { categoryLabel, sexLabel, sizeLabel, statusLabel, traitLabels } from '@/lib/labels'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { Dog, FinanceEntry, Foster, Fundraiser, TimelineEntry } from '@/types/models'

const props = defineProps<{ slug: string }>()
const auth = useAuthStore()
const settings = useSettingsStore()
settings.ensure()

const dog = ref<Dog | null>(null)
const timeline = ref<TimelineEntry[]>([])
const fundraisers = ref<Fundraiser[]>([])
const expenses = ref<FinanceEntry[]>([])
const foster = ref<Foster | null>(null)
const loading = ref(true)
const adding = ref(false)
const addingRequest = ref(false)
const toast = ref('')

async function load() {
  loading.value = true
  const d = await api.getDog(props.slug)
  dog.value = d
  if (d) {
    document.title = `${d.name} · Peludinhos`
    const [t, f, e] = await Promise.all([
      api.listTimeline(d.id),
      api.listFundraisers({ dogId: d.id }),
      api.listFinances({ dogId: d.id }),
    ])
    timeline.value = t
    fundraisers.value = f
    expenses.value = e
    foster.value = null
    if (auth.isAdmin && d.foster_id) {
      foster.value = (await api.listFosters()).find((x) => x.id === d.foster_id) ?? null
    }
  }
  loading.value = false
}
watch(() => [props.slug, auth.isAdmin], load, { immediate: true })

// Only the traits the dog has (same rule as the adoption card).
const traits = computed(() => {
  const d = dog.value
  if (!d) return []
  return (Object.keys(traitLabels) as (keyof typeof traitLabels)[])
    .filter((k) => d.traits[k])
    .map((k) => (k === 'neutered' && d.sex === 'female' ? 'Castrada' : traitLabels[k]))
})
// Same rule the image page uses to list templates (adoption, missing, open request).
const hasCardTemplate = computed(
  () =>
    !!dog.value &&
    availableTemplates({ dog: dog.value, requests: fundraisers.value.filter((f) => f.status === 'open') })
      .length > 0,
)
const spent = computed(() =>
  expenses.value.filter((e) => e.kind === 'expense').reduce((s, e) => s + e.amount_cents, 0),
)

async function onRequestSaved() {
  addingRequest.value = false
  await load()
  toast.value = 'Pedido publicado! 🧡'
  setTimeout(() => (toast.value = ''), 2500)
}

async function onSaved() {
  adding.value = false
  await load()
  toast.value = 'Registro adicionado! 🐾'
  setTimeout(() => (toast.value = ''), 2500)
}

async function share() {
  if (!dog.value) return
  const data = {
    title: `${dog.value.name} · Peludinhos`,
    text: `Conheça ${dog.value.name} (${statusLabel[dog.value.status]})`,
    url: location.href,
  }
  if (navigator.share) {
    try {
      await navigator.share(data)
    } catch {
      /* cancelled */
    }
  } else {
    await navigator.clipboard?.writeText(location.href)
    toast.value = 'Link copiado!'
    setTimeout(() => (toast.value = ''), 2000)
  }
}
</script>

<template>
  <p v-if="loading && !dog" class="empty">Carregando…</p>
  <div v-else-if="!dog" class="empty">
    <p>Não encontramos esse peludinho. 😢</p>
    <RouterLink to="/" class="btn">Ver todos</RouterLink>
  </div>
  <article v-else class="detail">
    <RouterLink to="/" class="back">← Todos os animais</RouterLink>

    <div class="layout">
      <PhotoCarousel class="gallery card" :photos="dog.photos" :alt="`Foto de ${dog.name}`" />

      <div class="info">
        <div class="title">
          <h1>{{ dog.name }}</h1>
          <StatusBadge :status="dog.status" />
        </div>
        <div v-if="dog.status === 'missing' && settings.settings" class="missing-alert" role="alert">
          <strong
            >🔎 {{ dog.name }} está {{ dog.sex === 'female' ? 'desaparecida' : 'desaparecido' }}!</strong
          >
          <span>
            Visto por último: {{ dog.current_location }}. Se você viu, avise
            {{ settings.settings.adoption_contact_name }}:
            <a :href="`tel:${settings.settings.adoption_contact_phone}`">{{
              settings.settings.adoption_contact_phone
            }}</a>
          </span>
        </div>
        <div class="chips">
          <span class="chip green">{{ sexLabel[dog.sex] }}</span>
          <span class="chip orange">{{ dog.age_estimate }}</span>
          <span class="chip pink">{{ sizeLabel[dog.size] }}</span>
        </div>
        <ul v-if="traits.length" class="traits">
          <li v-for="t in traits" :key="t"><span aria-hidden="true">✅</span> {{ t }}</li>
        </ul>
        <p>{{ dog.description }}</p>
        <dl class="facts">
          <dt>Encontrado em</dt>
          <dd>{{ dog.found_at }}</dd>
          <dt>Resgate</dt>
          <dd>{{ dateLong(dog.rescued_on) }}</dd>
          <dt>{{ dog.status === 'missing' ? 'Visto por último' : 'Onde está' }}</dt>
          <dd>{{ dog.current_location }}</dd>
          <template v-if="foster">
            <dt>LT <span class="chip brown tiny">privado</span></dt>
            <dd>{{ foster.name }} · <a :href="`tel:${foster.phone}`">{{ foster.phone }}</a></dd>
          </template>
        </dl>

        <div class="actions">
          <RouterLink
            v-if="hasCardTemplate"
            :to="{ name: 'dog-card', params: { slug: dog.slug } }"
            class="btn orange"
          >
            🖼️ Criar imagem
          </RouterLink>
          <button class="btn ghost" @click="share">🔗 Compartilhar</button>
        </div>
      </div>
    </div>

    <div class="section-title">
      <h2>Linha do tempo</h2>
      <button v-if="auth.isAdmin" class="btn small" @click="adding = true">+ Registro</button>
    </div>
    <DogTimeline :entries="timeline" />

    <template v-if="fundraisers.length || auth.isAdmin">
      <div class="section-title">
        <h2>Pedidos de ajuda</h2>
        <button v-if="auth.isAdmin" class="btn small" @click="addingRequest = true">+ Pedido</button>
      </div>
      <p v-if="!fundraisers.length" class="muted none">Nenhum pedido para {{ dog.name }}.</p>
      <div class="stack">
        <FundraiserCard v-for="f in fundraisers" :key="f.id" :fundraiser="f" />
      </div>
    </template>

    <template v-if="expenses.length">
      <div class="section-title">
        <h2>Gastos com {{ dog.name }}</h2>
        <strong>{{ money(spent) }}</strong>
      </div>
      <ul class="card expenses">
        <li v-for="e in expenses" :key="e.id">
          <span>{{ categoryLabel[e.category] }} <small class="muted">· {{ e.description }}</small></span>
          <span :class="e.kind">{{ e.kind === 'income' ? '+' : '−' }}{{ money(e.amount_cents) }}</span>
        </li>
      </ul>
    </template>

    <div class="section-title"><h2>Quer ajudar?</h2></div>
    <PixCard />

    <button v-if="auth.isAdmin && !adding" class="fab" @click="adding = true" aria-label="Adicionar registro">
      +
    </button>
    <AddTimelineEntry v-if="adding" :dog="dog" @close="adding = false" @saved="onSaved" />
    <AddFundraiser v-if="addingRequest" :dog="dog" @close="addingRequest = false" @saved="onRequestSaved" />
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
.tiny {
  font-size: 0.65rem;
  padding: 0 0.4rem;
}
.actions {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}
.missing-alert {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  margin: 0.6rem 0;
  padding: 0.75rem 0.9rem;
  border-radius: 14px;
  background: #ffd23f;
  color: var(--brown);
  border: 2px solid var(--brown);
}
.missing-alert strong {
  font-family: var(--font-head);
  font-size: 1.1rem;
}
.missing-alert a {
  color: var(--brown);
  font-weight: 800;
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
.expenses .income {
  color: var(--green);
  font-weight: 700;
}
.expenses .expense {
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
