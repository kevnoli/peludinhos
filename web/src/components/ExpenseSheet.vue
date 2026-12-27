<script setup lang="ts">
import { PhFilePdf, PhLock, PhReceipt } from '@/lib/icons'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import BottomSheet from '@/components/BottomSheet.vue'
import PhotoViewer from '@/components/PhotoViewer.vue'
import { ask } from '@/lib/confirm'
import { moneyInput, parseMoney, toDay, todayISO } from '@/lib/format'
import { prepareUpload } from '@/lib/image'
import { categoryLabel } from '@/lib/labels'
import { api } from '@/services/api'
import type {
  Animal,
  ExpenseAdmin,
  ExpenseCategory,
  Fundraiser,
  ID,
  NewExpense,
  PhotoAdmin,
} from '@/types/models'
import FormSkeleton from '@/components/skeletons/FormSkeleton.vue'

const props = defineProps<{ expenseId?: ID; animalId?: ID }>()
const emit = defineEmits<{ close: []; saved: [expense: ExpenseAdmin]; deleted: [] }>()
const original = ref<ExpenseAdmin | null>(null)
const animals = ref<Animal[]>([])
const fundraisers = ref<Fundraiser[]>([])
const loading = ref(true)
const ready = ref(false)
const busy = ref(false)
const error = ref('')
const date = ref(todayISO())
const category = ref<ExpenseCategory | ''>('')
const amount = ref('')
const description = ref('')
const animalId = ref<ID | null>(props.animalId ?? null)
const fundraiserId = ref<ID | null>(null)
const receiptPublic = ref(false)
const viewingReceipt = ref<PhotoAdmin | null>(null)
const removeReceipt = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const file = ref<File | null>(null)
const preview = ref('')
let uploadedReceiptId: ID | null = null

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [animalOptions, fundraiserOptions, expense] = await Promise.all([
      api.listAnimals(),
      api.listFundraisers(),
      props.expenseId ? api.getExpense(props.expenseId) : null,
    ])
    animals.value = animalOptions.slice().sort((a, b) => a.name.localeCompare(b.name, 'pt-BR'))
    fundraisers.value = fundraiserOptions
    original.value = expense
    if (expense) {
      date.value = toDay(expense.spent_at)
      category.value = expense.category
      amount.value = moneyInput(expense.amount_cents)
      description.value = expense.description
      animalId.value = expense.animal_id
      fundraiserId.value = expense.fundraiser_id
      receiptPublic.value = !!expense.receipt && expense.receipt_public
    }
    ready.value = true
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
load()

const amountCents = computed(() => parseMoney(amount.value))
const canSave = computed(() => ready.value && !!date.value && !!category.value && !!amountCents.value)
const existingReceipt = computed(() => (removeReceipt.value ? null : original.value?.receipt))

function clearPreview() {
  if (preview.value) URL.revokeObjectURL(preview.value)
}
const filePdf = computed(() => file.value?.type === 'application/pdf' || !!file.value?.name.match(/\.pdf$/i))
watch(file, (selected) => {
  clearPreview()
  preview.value = selected && !filePdf.value ? URL.createObjectURL(selected) : ''
})
onBeforeUnmount(clearPreview)

function chooseReceipt(event: Event) {
  const selected = (event.target as HTMLInputElement).files?.[0]
  if (!selected) return
  file.value = selected
  uploadedReceiptId = null
  receiptPublic.value = false
}

function detachReceipt() {
  file.value = null
  uploadedReceiptId = null
  removeReceipt.value = true
  receiptPublic.value = false
  if (fileInput.value) fileInput.value.value = ''
}

function close() {
  if (!busy.value) emit('close')
}

async function receiptUpload(selected: File) {
  // Only resize large JPEG photos. Keep PNG screenshots and PDFs intact.
  if (filePdf.value || selected.type !== 'image/jpeg' || selected.size < 1024 * 1024) return selected
  const prepared = await prepareUpload(selected)
  return prepared.size < selected.size ? prepared : selected
}

async function save() {
  const amount_cents = amountCents.value
  if (!canSave.value || !amount_cents || !category.value || busy.value) return
  busy.value = true
  error.value = ''
  const spent_at = date.value
  const expenseCategory = category.value
  const expenseDescription = description.value.trim()
  const previous = original.value
  try {
    // Reuse the upload if saving the expense fails and the admin retries.
    if (file.value && !uploadedReceiptId) {
      const upload = await receiptUpload(file.value)
      uploadedReceiptId = (await api.uploadPhoto(upload, 'receipt', null)).id
    }
    const receipt: Pick<NewExpense, 'receipt_photo_id' | 'receipt_public'> = {}
    if (uploadedReceiptId) {
      receipt.receipt_photo_id = uploadedReceiptId
      receipt.receipt_public = receiptPublic.value
    } else if (removeReceipt.value && previous?.receipt) {
      receipt.receipt_photo_id = null
    } else if (previous?.receipt && previous.receipt_public !== receiptPublic.value) {
      // Tie the visibility change to the receipt the admin reviewed.
      receipt.receipt_photo_id = previous.receipt.id
      receipt.receipt_public = receiptPublic.value
    }
    const saved = previous
      ? await api.updateExpense(previous.id, {
          ...(toDay(previous.spent_at) !== spent_at && { spent_at }),
          ...(previous.category !== expenseCategory && { category: expenseCategory }),
          ...(previous.amount_cents !== amount_cents && { amount_cents }),
          ...(previous.description !== expenseDescription && { description: expenseDescription }),
          ...(previous.animal_id !== animalId.value && { animal_id: animalId.value }),
          ...(previous.fundraiser_id !== fundraiserId.value && { fundraiser_id: fundraiserId.value }),
          ...receipt,
        })
      : await api.createExpense({
          spent_at,
          category: expenseCategory,
          amount_cents,
          description: expenseDescription,
          animal_id: animalId.value,
          fundraiser_id: fundraiserId.value,
          ...receipt,
        })
    emit('saved', saved)
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

async function remove() {
  if (!original.value || busy.value) return
  const ok = await ask({
    title: 'Excluir este gasto?',
    message: 'Você pode restaurá-lo na Lixeira.',
    confirm: 'Excluir',
    danger: true,
  })
  if (!ok) return
  busy.value = true
  error.value = ''
  try {
    await api.deleteExpense(original.value.id)
    emit('deleted')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BottomSheet
    :title="expenseId ? 'Editar gasto' : 'Lançar gasto'"
    :can-save="canSave"
    :busy="busy"
    :error="error"
    @submit="save"
    @close="close"
  >
    <FormSkeleton v-if="loading" :fields="4" />
    <button v-else-if="!ready" type="button" class="btn ghost" @click="load">Tentar de novo</button>
    <fieldset v-else :disabled="busy">
      <div class="form-pair">
        <label class="field"><span>Data</span><input v-model="date" type="date" required /></label>
        <label class="field">
          <span>Valor em R$</span>
          <input v-model="amount" inputmode="decimal" placeholder="0,00" required />
        </label>
      </div>
      <small v-if="amount && !amountCents" class="error amount-error">Informe um valor maior que zero.</small>
      <label class="field">
        <span>Categoria</span>
        <select v-model="category" required>
          <option value="" disabled>Selecione</option>
          <option v-for="(label, key) in categoryLabel" :key="key" :value="key">{{ label }}</option>
        </select>
      </label>
      <label class="field">
        <span>Descrição (opcional) <span class="hint-public">Pública</span></span>
        <textarea v-model="description" rows="2" maxlength="500"></textarea>
      </label>
      <label class="field">
        <span>Animal (opcional)</span>
        <select v-model="animalId">
          <option :value="null">Nenhum</option>
          <option v-for="animal in animals" :key="animal.id" :value="animal.id">{{ animal.name }}</option>
        </select>
      </label>
      <label class="field">
        <span>Pedido de ajuda (opcional)</span>
        <select v-model="fundraiserId">
          <option :value="null">Nenhum</option>
          <option v-for="request in fundraisers" :key="request.id" :value="request.id">
            {{ request.title }}{{ request.status === 'closed' ? ' (concluído)' : '' }}
          </option>
        </select>
      </label>

      <label class="field">
        <span>{{ existingReceipt ? 'Trocar recibo' : 'Recibo: foto ou PDF (opcional)' }}</span>
        <input
          ref="fileInput"
          type="file"
          accept="application/pdf,image/*,.heic,.heif"
          @change="chooseReceipt"
        />
      </label>
      <div v-if="file || existingReceipt" class="receipt">
        <img v-if="preview" :src="preview" alt="Prévia do recibo" />
        <span v-else-if="file" class="pdf-name"><PhFilePdf aria-hidden="true" /> {{ file.name }}</span>
        <button
          v-else-if="existingReceipt"
          type="button"
          class="text-action"
          @click="viewingReceipt = existingReceipt"
        >
          <PhReceipt aria-hidden="true" /> Ver recibo
        </button>
        <button type="button" class="btn small ghost" @click="detachReceipt">Remover recibo</button>
      </div>
      <template v-if="file || existingReceipt">
        <label class="check">
          <input v-model="receiptPublic" type="checkbox" />
          <span>Mostrar recibo publicamente</span>
        </label>
        <p class="muted note">
          <PhLock aria-hidden="true" /> O recibo é privado por padrão. Ao publicar, nomes e partes do CPF
          podem ficar visíveis para todos.
        </p>
      </template>
      <button v-if="original" type="button" class="btn small ghost delete" @click="remove">
        Excluir gasto
      </button>
    </fieldset>
  </BottomSheet>
  <PhotoViewer
    v-if="viewingReceipt"
    :src="viewingReceipt.url"
    alt="Recibo do gasto"
    :document="viewingReceipt.is_pdf"
    filename="recibo.pdf"
    @close="viewingReceipt = null"
  />
</template>

<style scoped>
fieldset {
  min-width: 0;
  padding: 0;
  margin: 0;
  border: 0;
}
.form-pair .field,
.form-pair input {
  min-width: 0;
}
.amount-error {
  display: block;
  margin: -0.4rem 0 0.8rem;
}
.receipt,
.check {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin: 0.6rem 0;
}
.check input {
  width: 1.2rem;
  min-height: 1.2rem;
  margin: 0;
}
.pdf-name {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  min-width: 0;
  overflow-wrap: anywhere;
}
.receipt img {
  width: 6rem;
  max-height: 6rem;
  object-fit: contain;
}
.note {
  font-size: 0.85rem;
}
.delete {
  margin-top: 0.4rem;
}
</style>
