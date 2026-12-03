<script setup lang="ts">
import {
  PhArrowCounterClockwise,
  PhGearSix,
  PhHandHeart,
  PhKey,
  PhPawPrint,
  PhPlus,
  PhReceipt,
  PhTrash,
  PhUsers,
} from '@phosphor-icons/vue'
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AddFundraiser from '@/components/AddFundraiser.vue'
import ExpenseSheet from '@/components/ExpenseSheet.vue'
import NewAnimalSheet from '@/components/NewAnimalSheet.vue'
import RaisedAmountSheet from '@/components/RaisedAmountSheet.vue'
import { progress } from '@/lib/animal'
import { dateShort } from '@/lib/format'
import { useUnsaved } from '@/lib/unsaved'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { Fundraiser, Settings, TrashItem } from '@/types/models'

const auth = useAuthStore()
const settingsStore = useSettingsStore()
const route = useRoute()
const router = useRouter()

const fundraisers = ref<Fundraiser[]>([])
const trash = ref<TrashItem[]>([])
const { toast, flash } = useToast()
const error = ref('')
const addingRequest = ref(false)
const addingExpense = ref(false)
const updatingRequest = ref<Fundraiser | null>(null)
const addingAnimal = computed(() => route.query.novo === 'animal')

function setAddingAnimal(open: boolean) {
  const query = { ...route.query }
  if (open) query.novo = 'animal'
  else delete query.novo
  void router.replace({ query })
}

function onAnimalSaved() {
  setAddingAnimal(false)
  flash('Animal cadastrado!')
}

async function load() {
  try {
    const [f, t] = await Promise.all([api.listFundraisers(), api.listTrash()])
    fundraisers.value = f
    trash.value = t
  } catch (e) {
    error.value = (e as Error).message
  }
}
load()
settingsStore.ensure()

async function attempt(action: () => Promise<unknown>, msg: string) {
  error.value = ''
  try {
    await action()
    flash(msg)
  } catch (e) {
    error.value = (e as Error).message
  }
  await load()
}

// --- help requests ---
function toggleFundraiser(f: Fundraiser) {
  return f.status === 'open'
    ? attempt(() => api.closeFundraiser(f.id), 'Pedido concluído.')
    : attempt(() => api.reopenFundraiser(f.id), 'Pedido reaberto.')
}

function onRaisedSaved(fundraiser: Fundraiser) {
  updatingRequest.value = null
  fundraisers.value = fundraisers.value.map((item) => (item.id === fundraiser.id ? fundraiser : item))
  flash('Valor atualizado!')
}

function onExpenseSaved() {
  addingExpense.value = false
  flash('Gasto salvo!')
}

// --- Lixeira ---
const trashLabel: Record<TrashItem['entity'], string> = {
  animal: 'Animal',
  photo: 'Foto',
  timeline: 'Registro',
  expense: 'Gasto',
}
const restore = (item: TrashItem) => attempt(() => api.restore(item), 'Restaurado!')

// --- settings ---
const settingsForm = reactive<Settings>({
  pix_key: '',
  pix_holder: '',
  pix_city: '',
  adoption_contact_name: '',
  adoption_contact_phone: '',
  bazar_whatsapp: null,
  instagram: '',
  group_link: '',
})
const editingSettings = ref(false)
const savingSettings = ref(false)
useUnsaved(
  () => editingSettings.value && JSON.stringify(settingsForm) !== JSON.stringify(settingsStore.settings),
)
function editSettings() {
  if (settingsStore.settings) Object.assign(settingsForm, settingsStore.settings)
  editingSettings.value = true
}
async function saveSettings() {
  savingSettings.value = true
  error.value = ''
  try {
    await settingsStore.save({ ...settingsForm })
    editingSettings.value = false
    flash('Configurações salvas!')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    savingSettings.value = false
  }
}
const settingsEmpty = computed(() => !!settingsStore.settings && !settingsStore.settings.pix_key)
</script>

<template>
  <h1>Olá, <span class="script">{{ auth.name }}</span>!</h1>
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <section>
    <div class="section-title">
      <h2><PhPawPrint aria-hidden="true" /> Animais</h2>
      <button type="button" class="btn small" @click="setAddingAnimal(true)">
        <PhPlus aria-hidden="true" />Novo animal
      </button>
    </div>
    <p class="muted small">Para editar um animal ou registrar algo, abra a página dele.</p>
  </section>

  <section>
    <div class="section-title">
      <h2><PhUsers aria-hidden="true" /> Pessoas</h2>
      <RouterLink :to="{ name: 'people' }" class="btn small ghost">Adotantes e LTs</RouterLink>
    </div>
  </section>

  <section>
    <div class="section-title">
      <h2><PhReceipt aria-hidden="true" /> Gastos</h2>
      <div class="section-actions">
        <RouterLink :to="{ name: 'finances' }" class="btn small ghost">Ver gastos</RouterLink>
        <button class="btn small" @click="addingExpense = true">
          <PhPlus aria-hidden="true" /> Lançar gasto
        </button>
      </div>
    </div>
  </section>

  <section>
    <div class="section-title">
      <h2><PhHandHeart aria-hidden="true" /> Pedidos de ajuda</h2>
      <button class="btn small" @click="addingRequest = true">
        <PhPlus aria-hidden="true" />Novo pedido
      </button>
    </div>
    <ul v-if="fundraisers.length" class="card list">
      <li v-for="f in fundraisers" :key="f.id">
        <div>
          <strong>{{ f.title }}</strong>
          <div class="muted small">
            <template v-if="f.animal">{{ f.animal.name }} · </template>
            <template v-if="f.status === 'closed'">Concluída</template>
            <template v-else>{{ progress(f)?.label ?? 'Aberto' }}</template>
          </div>
        </div>
        <div class="section-actions">
          <button v-if="f.goal_cents !== null" class="btn small ghost" @click="updatingRequest = f">
            Atualizar valor
          </button>
          <button class="btn small" :class="{ ghost: f.status === 'closed' }" @click="toggleFundraiser(f)">
            {{ f.status === 'open' ? 'Concluir' : 'Reabrir' }}
          </button>
        </div>
      </li>
    </ul>
    <p v-else class="muted small">Nenhum pedido ainda.</p>
  </section>

  <section v-if="settingsStore.settings">
    <div class="section-title">
      <h2><PhGearSix aria-hidden="true" /> Configurações</h2>
      <button v-if="!editingSettings" class="btn small ghost" @click="editSettings">Editar</button>
    </div>
    <p v-if="settingsEmpty && !editingSettings" class="muted small">
      Preencha a chave Pix e o contato: sem eles, o Pix não aparece no site.
    </p>
    <dl v-if="!editingSettings" class="card settings">
      <dt>Chave Pix</dt>
      <dd>{{ settingsStore.settings.pix_key || '—' }}</dd>
      <dt>Favorecido</dt>
      <dd>{{ settingsStore.settings.pix_holder || '—' }} · {{ settingsStore.settings.pix_city }}</dd>
      <dt>Contato adoção</dt>
      <dd>
        {{ settingsStore.settings.adoption_contact_name || '—' }} ·
        {{ settingsStore.settings.adoption_contact_phone }}
      </dd>
      <dt>Instagram</dt>
      <dd>{{ settingsStore.settings.instagram || '—' }}</dd>
      <dt>Grupo</dt>
      <dd>{{ settingsStore.settings.group_link || '—' }}</dd>
    </dl>
    <form v-else class="card form" @submit.prevent="saveSettings">
      <p class="hint-public">Tudo aqui aparece para todos no site.</p>
      <label class="field"><span>Chave Pix</span><input v-model="settingsForm.pix_key" required /></label>
      <div class="row">
        <label class="field"
          ><span>Favorecido (como no banco)</span><input v-model="settingsForm.pix_holder" maxlength="25"
        /></label>
        <label class="field"
          ><span>Cidade</span><input v-model="settingsForm.pix_city" maxlength="15" required
        /></label>
      </div>
      <p class="muted small">Nome e cidade entram no QR code do Pix (até 25 e 15 letras, sem acento).</p>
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
        <button class="btn" :disabled="savingSettings">{{ savingSettings ? 'Salvando…' : 'Salvar' }}</button>
      </div>
    </form>
  </section>

  <section v-if="trash.length">
    <div class="section-title">
      <h2><PhTrash aria-hidden="true" /> Lixeira</h2>
    </div>
    <p class="muted small">Excluídos nos últimos 30 dias.</p>
    <ul class="card list">
      <li v-for="t in trash" :key="`${t.entity}-${t.id}`">
        <div>
          <strong>{{ t.label }}</strong>
          <div class="muted small">
            {{ trashLabel[t.entity] }} · excluído em {{ dateShort(t.deleted_at) }}
          </div>
        </div>
        <button class="btn small ghost" @click="restore(t)">
          <PhArrowCounterClockwise aria-hidden="true" />Restaurar
        </button>
      </li>
    </ul>
  </section>

  <section>
    <div class="section-title">
      <h2><PhKey aria-hidden="true" /> Minha conta</h2>
      <RouterLink :to="{ name: 'account' }" class="btn small ghost">Trocar senha</RouterLink>
    </div>
  </section>

  <NewAnimalSheet v-if="addingAnimal" @close="setAddingAnimal(false)" @saved="onAnimalSaved" />
  <AddFundraiser
    v-if="addingRequest"
    @close="addingRequest = false"
    @saved="
      () => {
        addingRequest = false
        flash('Pedido publicado!')
        load()
      }
    "
  />
  <ExpenseSheet v-if="addingExpense" @close="addingExpense = false" @saved="onExpenseSaved" />
  <RaisedAmountSheet
    v-if="updatingRequest"
    :fundraiser="updatingRequest"
    @close="updatingRequest = null"
    @saved="onRaisedSaved"
  />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
.form {
  padding: 1rem;
}
.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
}
.section-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.4rem;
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
.form .hint-public {
  margin: 0 0 0.6rem;
}
.settings dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
