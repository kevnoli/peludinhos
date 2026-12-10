<script setup lang="ts">
import {
  PhCaretRight,
  PhClockCounterClockwise,
  PhGearSix,
  PhHeart,
  PhPassword,
  PhPlus,
  PhSignOut,
  PhStorefront,
  PhTrash,
  PhUserGear,
  PhUsers,
} from '@phosphor-icons/vue'
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter, type RouteLocationRaw } from 'vue-router'
import AddFundraiser from '@/components/AddFundraiser.vue'
import ExpenseSheet from '@/components/ExpenseSheet.vue'
import NewAnimalSheet from '@/components/NewAnimalSheet.vue'
import { ask } from '@/lib/confirm'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { BazaarItem, Fundraiser } from '@/types/models'

const auth = useAuthStore()
const settingsStore = useSettingsStore()
const route = useRoute()
const router = useRouter()
const { toast, flash } = useToast()

const fundraisers = ref<Fundraiser[] | null>(null)
const trashCount = ref<number | null>(null)
const bazaar = ref<BazaarItem[] | null>(null)
/** Admins with access. */
const admins = ref<number | null>(null)
const addingRequest = ref(false)
const addingExpense = ref(false)
const addingAnimal = computed(() => route.query.novo === 'animal')

async function logout() {
  const ok = await ask({
    title: 'Sair da conta?',
    message: 'Para voltar, você vai precisar da senha.',
    confirm: 'Sair',
  })
  if (!ok) return
  await auth.logout().catch(() => undefined)
  void router.push('/')
}

function setAddingAnimal(open: boolean) {
  const query = { ...route.query }
  if (open) query.novo = 'animal'
  else delete query.novo
  void router.replace({ query })
}

// Each summary loads on its own: a failure only blanks its row's subtitle.
const failed = reactive({ fundraisers: false, trash: false, bazaar: false, admins: false })
function load() {
  api.listFundraisers().then(
    (f) => (fundraisers.value = f),
    () => (failed.fundraisers = true),
  )
  api.adminListBazaar().then(
    (b) => (bazaar.value = b),
    () => (failed.bazaar = true),
  )
  api.listAdmins().then(
    (a) => (admins.value = a.filter((u) => u.is_active).length),
    () => (failed.admins = true),
  )
  api.listTrash().then(
    (t) => (trashCount.value = t.length),
    () => (failed.trash = true),
  )
}
load()
settingsStore.ensure()

function saved(close: () => void, msg: string) {
  close()
  flash(msg)
  load()
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`
const openRequests = computed(() => fundraisers.value?.filter((f) => f.status === 'open') ?? [])
const missingPix = computed(() => !!settingsStore.settings && !settingsStore.settings.pix_key)

interface Row {
  to: RouteLocationRaw
  icon: typeof PhUsers
  title: string
  sub?: string
  badge?: string
  warn?: boolean
  /** Its summary is still loading. */
  pending?: boolean
}

const management = computed<Row[]>(() => [
  { to: { name: 'people' }, icon: PhUsers, title: 'Pessoas', sub: 'Adotantes e lares temporários' },
  {
    to: { name: 'admin-fundraisers' },
    icon: PhHeart,
    title: 'Pedidos de ajuda',
    sub: fundraisers.value ? openRequests.value.map((f) => f.title).join(', ') || 'Nenhum aberto' : undefined,
    badge: openRequests.value.length ? plural(openRequests.value.length, 'aberto', 'abertos') : undefined,
    pending: !fundraisers.value && !failed.fundraisers,
  },
  {
    to: { name: 'admin-bazaar' },
    icon: PhStorefront,
    title: 'Bazar',
    sub: bazaar.value ? bazaarSummary(bazaar.value) : undefined,
    pending: !bazaar.value && !failed.bazaar,
  },
])

function bazaarSummary(items: BazaarItem[]): string {
  const forSale = items.filter((i) => i.status === 'available').length
  const reserved = items.filter((i) => i.status === 'reserved').length
  const parts = [
    forSale ? plural(forSale, 'à venda', 'à venda') : '',
    reserved ? plural(reserved, 'reservado', 'reservados') : '',
  ].filter(Boolean)
  return parts.join(' · ') || 'Nenhum item à venda'
}

const system = computed<Row[]>(() => [
  {
    to: { name: 'settings' },
    icon: PhGearSix,
    title: 'Configurações',
    sub: missingPix.value ? 'Falta a chave Pix' : 'Chave Pix, favorecido, contatos',
    warn: missingPix.value,
  },
  {
    to: { name: 'trash' },
    icon: PhTrash,
    title: 'Lixeira',
    sub:
      trashCount.value === null
        ? undefined
        : trashCount.value
          ? `${plural(trashCount.value, 'item', 'itens')} · guardados por 30 dias`
          : 'Vazia',
    pending: trashCount.value === null && !failed.trash,
  },
  {
    to: { name: 'admins' },
    icon: PhUserGear,
    title: 'Admins',
    sub: admins.value === null ? undefined : plural(admins.value, 'com acesso', 'com acesso'),
    pending: admins.value === null && !failed.admins,
  },
  { to: { name: 'activity' }, icon: PhClockCounterClockwise, title: 'Atividade', sub: 'Quem mudou o quê' },
  { to: { name: 'account' }, icon: PhPassword, title: 'Trocar senha' },
])
</script>

<template>
  <h1>Olá, <span class="script">{{ auth.name }}</span>!</h1>

  <div class="quick">
    <button type="button" class="tile" @click="setAddingAnimal(true)">
      <span class="plus"><PhPlus weight="regular" aria-hidden="true" /></span>Novo animal
    </button>
    <button type="button" class="tile" @click="addingExpense = true">
      <span class="plus"><PhPlus weight="regular" aria-hidden="true" /></span>Lançar gasto
    </button>
    <button type="button" class="tile" @click="addingRequest = true">
      <span class="plus"><PhPlus weight="regular" aria-hidden="true" /></span>Novo pedido
    </button>
  </div>

  <template
    v-for="group in [
      { title: 'Gestão', rows: management },
      { title: 'Sistema', rows: system },
    ]"
    :key="group.title"
  >
    <h2 class="group">{{ group.title }}</h2>
    <nav class="card rows" :aria-label="group.title">
      <RouterLink v-for="row in group.rows" :key="row.title" :to="row.to" class="row">
        <span class="icon"><component :is="row.icon" aria-hidden="true" /></span>
        <span class="text">
          <strong>{{ row.title }}</strong>
          <span v-if="row.sub" class="sub" :class="{ warn: row.warn }">{{ row.sub }}</span>
          <span v-else-if="row.pending" class="sk sk-line pending" aria-hidden="true"></span>
        </span>
        <span v-if="row.badge" class="badge">{{ row.badge }}</span>
        <PhCaretRight class="caret" aria-hidden="true" />
      </RouterLink>
      <button v-if="group.title === 'Sistema'" type="button" class="row" @click="logout">
        <span class="icon"><PhSignOut aria-hidden="true" /></span>
        <span class="text"><strong>Sair</strong></span>
      </button>
    </nav>
  </template>

  <NewAnimalSheet
    v-if="addingAnimal"
    @close="setAddingAnimal(false)"
    @saved="saved(() => setAddingAnimal(false), 'Animal cadastrado!')"
  />
  <ExpenseSheet
    v-if="addingExpense"
    @close="addingExpense = false"
    @saved="saved(() => (addingExpense = false), 'Gasto salvo!')"
  />
  <AddFundraiser
    v-if="addingRequest"
    @close="addingRequest = false"
    @saved="saved(() => (addingRequest = false), 'Pedido publicado!')"
  />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.quick {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.6rem;
  margin: 1rem 0 0.5rem;
}
.tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.45rem;
  padding: 0.9rem 0.3rem 0.8rem;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  font: 600 0.85rem var(--font-head);
  color: var(--ink);
  cursor: pointer;
}
.plus {
  display: grid;
  place-items: center;
  width: 2.6rem;
  height: 2.6rem;
  border-radius: 50%;
  background: var(--green);
  color: #fff;
  font-size: 1.3rem;
}
.group {
  margin: 1.4rem 0 0.5rem;
  font-size: 0.8rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--green-dark);
}
.rows {
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;
}
.row {
  width: 100%;
  border: none;
  background: none;
  font: inherit;
  text-align: left;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 0.8rem;
  padding: 0.75rem 0.9rem;
  color: inherit;
  text-decoration: none;
  border-bottom: 1px solid var(--line);
}
.row:last-child {
  border-bottom: none;
}
.row:active {
  background: var(--cream);
}
.icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 2.3rem;
  height: 2.3rem;
  border-radius: 50%;
  background: var(--peach);
  color: var(--brown);
  font-size: 1.15rem;
}
.text {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-direction: column;
}
.text strong {
  font-family: var(--font-head);
  font-weight: 600;
}
.sub {
  overflow: hidden;
  color: var(--muted);
  font-size: 0.85rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pending {
  width: 10rem;
  max-width: 100%;
  height: 0.75rem;
  margin: 0.3rem 0 0.1rem;
}
.sub.warn {
  color: var(--error);
  font-weight: 700;
}
.badge {
  flex: none;
  padding: 0.15rem 0.6rem;
  border-radius: 999px;
  background: var(--coral-strong);
  color: #fff;
  font-size: 0.78rem;
  font-weight: 700;
}
.caret {
  flex: none;
  color: var(--muted);
}
</style>
