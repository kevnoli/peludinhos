<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AddTimelineEntry from '@/components/AddTimelineEntry.vue'
import { money, parseMoney, todayISO } from '@/lib/format'
import { categoryLabel, expenseCategories, statusShort } from '@/lib/labels'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { Dog, EntryKind, FinanceCategory, Foster, Fundraiser, Settings } from '@/types/models'

const auth = useAuthStore()
const router = useRouter()
const settingsStore = useSettingsStore()

const dogs = ref<Dog[]>([])
const fundraisers = ref<Fundraiser[]>([])
const fosters = ref<Foster[]>([])
const toast = ref('')
const quickDog = ref<Dog | null>(null)

async function load() {
  const [d, f, fo] = await Promise.all([api.listDogs(), api.listFundraisers(), api.listFosters()])
  dogs.value = d.filter((x) => x.status !== 'deceased')
  fundraisers.value = f
  fosters.value = fo
}
load()
settingsStore.ensure()

function flash(msg: string) {
  toast.value = msg
  setTimeout(() => (toast.value = ''), 2500)
}

// --- finance entry ---
const entry = reactive({
  kind: 'expense' as EntryKind,
  category: 'food' as FinanceCategory,
  amount: '',
  description: '',
  date: todayISO(),
  dog_id: '',
  fundraiser_id: '',
})
const amountCents = computed(() => parseMoney(entry.amount))
const categories = computed<FinanceCategory[]>(() =>
  entry.kind === 'income' ? ['donation', 'other'] : expenseCategories,
)
function setKind(k: EntryKind) {
  entry.kind = k
  entry.category = k === 'income' ? 'donation' : 'food'
}
async function saveEntry() {
  if (!amountCents.value || !entry.description.trim()) return
  await api.addFinanceEntry({
    kind: entry.kind,
    category: entry.category,
    amount_cents: amountCents.value,
    description: entry.description.trim(),
    date: entry.date,
    dog_id: entry.dog_id || null,
    fundraiser_id: entry.fundraiser_id || null,
  })
  flash(`Lançamento de ${money(amountCents.value)} salvo!`)
  entry.amount = ''
  entry.description = ''
  entry.dog_id = ''
  entry.fundraiser_id = ''
  await load()
}

// --- fundraisers ---
async function toggleFundraiser(f: Fundraiser) {
  await api.updateFundraiser(f.id, { status: f.status === 'open' ? 'closed' : 'open' })
  await load()
}

// --- settings ---
const settingsForm = reactive<Partial<Settings>>({})
const editingSettings = ref(false)
function editSettings() {
  Object.assign(settingsForm, settingsStore.settings)
  editingSettings.value = true
}
async function saveSettings() {
  await settingsStore.save({ ...settingsForm })
  editingSettings.value = false
  flash('Configurações salvas!')
}

function logout() {
  auth.logout()
  router.push('/')
}
</script>

<template>
  <div class="head">
    <h1>Olá, <span class="script">{{ auth.name }}</span>!</h1>
    <button class="btn small ghost" @click="logout">Sair</button>
  </div>
  <p class="muted">Modo protótipo: as alterações ficam só na memória e somem ao recarregar a página.</p>

  <section>
    <div class="section-title"><h2>⚡ Registro rápido</h2></div>
    <p class="muted small">Toque num peludinho para adicionar à linha do tempo.</p>
    <div class="quick">
      <button v-for="d in dogs" :key="d.id" class="quick-dog" @click="quickDog = d">
        <img :src="d.photos[0]?.url" alt="" />
        <span>{{ d.name }}</span>
        <small>{{ statusShort[d.status] }}</small>
      </button>
    </div>
  </section>

  <section>
    <div class="section-title"><h2>💰 Novo lançamento</h2></div>
    <form class="card form" @submit.prevent="saveEntry">
      <div class="seg">
        <button type="button" :class="{ on: entry.kind === 'expense' }" @click="setKind('expense')">
          Saída
        </button>
        <button type="button" :class="{ on: entry.kind === 'income' }" @click="setKind('income')">
          Entrada
        </button>
      </div>
      <div class="row">
        <label class="field">
          <span>Valor (R$)</span>
          <input v-model="entry.amount" inputmode="decimal" placeholder="0,00" required />
        </label>
        <label class="field">
          <span>Data</span>
          <input v-model="entry.date" type="date" required />
        </label>
      </div>
      <div class="chips cat-picker">
        <button
          v-for="c in categories"
          :key="c"
          type="button"
          class="chip"
          :class="{ green: entry.category === c }"
          @click="entry.category = c"
        >
          {{ categoryLabel[c] }}
        </button>
      </div>
      <label class="field">
        <span>Descrição</span>
        <input v-model="entry.description" placeholder="Ex.: Ração 20 kg" required />
      </label>
      <div class="row">
        <label class="field">
          <span>Animal (opcional)</span>
          <select v-model="entry.dog_id">
            <option value="">—</option>
            <option v-for="d in dogs" :key="d.id" :value="d.id">{{ d.name }}</option>
          </select>
        </label>
        <label class="field">
          <span>Vaquinha (opcional)</span>
          <select v-model="entry.fundraiser_id">
            <option value="">—</option>
            <option v-for="f in fundraisers.filter((x) => x.status === 'open')" :key="f.id" :value="f.id">
              {{ f.title }}
            </option>
          </select>
        </label>
      </div>
      <button class="btn block" :disabled="!amountCents || !entry.description.trim()">
        Salvar {{ amountCents ? money(amountCents) : '' }}
      </button>
    </form>
  </section>

  <section>
    <div class="section-title"><h2>🧡 Pedidos de ajuda</h2></div>
    <ul class="card list">
      <li v-for="f in fundraisers" :key="f.id">
        <div>
          <strong>{{ f.title }}</strong>
          <div class="muted small" v-if="f.goal_cents">
            {{ money(f.raised_cents) }} de {{ money(f.goal_cents) }}
          </div>
        </div>
        <button class="btn small" :class="{ ghost: f.status === 'closed' }" @click="toggleFundraiser(f)">
          {{ f.status === 'open' ? 'Concluir' : 'Reabrir' }}
        </button>
      </li>
    </ul>
  </section>

  <section>
    <div class="section-title">
      <h2>🏠 Lares temporários <span class="chip brown">privado</span></h2>
    </div>
    <ul class="card list">
      <li v-for="f in fosters" :key="f.id">
        <div>
          <strong>{{ f.name }}</strong> <span class="muted small">· {{ f.neighborhood }}</span>
          <div class="small">
            {{
              dogs
                .filter((d) => d.foster_id === f.id)
                .map((d) => d.name)
                .join(', ') || 'Sem animais no momento'
            }}
          </div>
        </div>
        <a :href="`tel:${f.phone}`" class="btn small ghost">📞 {{ f.phone }}</a>
      </li>
    </ul>
  </section>

  <section v-if="settingsStore.settings">
    <div class="section-title">
      <h2>⚙️ Configurações</h2>
      <button v-if="!editingSettings" class="btn small ghost" @click="editSettings">Editar</button>
    </div>
    <dl v-if="!editingSettings" class="card settings">
      <dt>Chave Pix</dt>
      <dd>{{ settingsStore.settings.pix_key }}</dd>
      <dt>Favorecido</dt>
      <dd>{{ settingsStore.settings.pix_holder }} · {{ settingsStore.settings.pix_city }}</dd>
      <dt>Contato adoção</dt>
      <dd>
        {{ settingsStore.settings.adoption_contact_name }} ·
        {{ settingsStore.settings.adoption_contact_phone }}
      </dd>
      <dt>Instagram</dt>
      <dd>{{ settingsStore.settings.instagram }}</dd>
      <dt>Grupo</dt>
      <dd>{{ settingsStore.settings.group_link || '—' }}</dd>
    </dl>
    <form v-else class="card form" @submit.prevent="saveSettings">
      <label class="field"><span>Chave Pix</span><input v-model="settingsForm.pix_key" required /></label>
      <div class="row">
        <label class="field"
          ><span>Favorecido (como no banco)</span><input v-model="settingsForm.pix_holder" maxlength="25"
        /></label>
        <label class="field"
          ><span>Cidade</span><input v-model="settingsForm.pix_city" maxlength="15" required
        /></label>
      </div>
      <p class="muted small">Nome e cidade entram no QR code do Pix (até 25 e 15 letras).</p>
      <div class="row">
        <label class="field"
          ><span>Contato adoção</span><input v-model="settingsForm.adoption_contact_name"
        /></label>
        <label class="field"
          ><span>Telefone</span><input v-model="settingsForm.adoption_contact_phone" inputmode="tel"
        /></label>
      </div>
      <label class="field"><span>Instagram</span><input v-model="settingsForm.instagram" /></label>
      <label class="field"
        ><span>Link do grupo (WhatsApp)</span
        ><input
          v-model="settingsForm.group_link"
          type="url"
          inputmode="url"
          placeholder="https://chat.whatsapp.com/…"
      /></label>
      <div class="row">
        <button type="button" class="btn ghost" @click="editingSettings = false">Cancelar</button>
        <button class="btn">Salvar</button>
      </div>
    </form>
  </section>

  <AddTimelineEntry
    v-if="quickDog"
    :dog="quickDog"
    @close="quickDog = null"
    @saved="
      () => {
        flash(`Registro de ${quickDog!.name} salvo! 🐾`)
        quickDog = null
        load()
      }
    "
  />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}
.head h1 {
  margin: 0;
}
.small {
  font-size: 0.85rem;
}
.quick {
  display: flex;
  gap: 0.6rem;
  overflow-x: auto;
  padding: 0.25rem 16px 0.75rem;
  margin: 0 -16px;
}
.quick-dog {
  flex: none;
  width: 84px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.15rem;
  border: none;
  background: none;
  cursor: pointer;
  color: inherit;
  font: inherit;
}
.quick-dog img {
  width: 68px;
  height: 68px;
  border-radius: 50%;
  object-fit: cover;
  border: 3px solid var(--orange);
}
.quick-dog span {
  font-family: var(--font-head);
  font-weight: 600;
}
.quick-dog small {
  font-size: 0.7rem;
  color: var(--muted);
  text-align: center;
  line-height: 1.1;
}
.form {
  padding: 1rem;
}
.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
}
.seg {
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: var(--cream);
  border-radius: 999px;
  padding: 4px;
  margin-bottom: 0.9rem;
}
.seg button {
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 40px;
  font: 600 0.95rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.seg button.on {
  background: var(--green);
  color: #fff;
}
.cat-picker {
  margin-bottom: 0.9rem;
}
.cat-picker .chip {
  border: none;
  cursor: pointer;
  min-height: 36px;
  font-size: 0.9rem;
}
.list {
  list-style: none;
  margin: 0;
  padding: 0.3rem 0.9rem;
}
.list li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  padding: 0.6rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.settings {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.4rem 1rem;
  padding: 1rem;
  margin: 0;
}
.settings dt {
  font-weight: 700;
  color: var(--muted);
}
.settings dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.toast {
  position: fixed;
  left: 50%;
  bottom: calc(90px + env(safe-area-inset-bottom));
  transform: translateX(-50%);
  background: var(--brown);
  color: #fff;
  padding: 0.6rem 1.1rem;
  border-radius: 999px;
  font-weight: 700;
  z-index: 60;
  white-space: nowrap;
}
</style>
