<script setup lang="ts">
import { PhStar, PhTrash, PhUploadSimple } from '@phosphor-icons/vue'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import FormSkeleton from '@/components/skeletons/FormSkeleton.vue'
import { ask, useLeaveGuard } from '@/lib/confirm'
import { bazaarWhatsapp } from '@/lib/bazaar'
import { moneyInput, parseMoney } from '@/lib/format'
import { prepareUpload } from '@/lib/image'
import { whatsappDisplay } from '@/lib/people'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useSettingsStore } from '@/stores/settings'
import type { BazaarItem, BazaarItemInput, Photo } from '@/types/models'

/** New item (no id) or edit. Status is changed with one tap on the Bazar list. */
const props = defineProps<{ id?: string }>()
const router = useRouter()
const MAX_PHOTOS = 5
const settings = useSettingsStore()
settings.ensure()

const name = ref('')
const priceText = ref('')
const toCombine = ref(false)
const details = ref('')
const description = ref('')
const phone = ref('')
const item = ref<BazaarItem | null>(null)
const files = ref<File[]>([])
const loading = ref(!!props.id)
const busy = ref(false)
const uploading = ref('')
const error = ref('')
const { toast, flash } = useToast()

const snapshot = () =>
  JSON.stringify([
    name.value,
    priceText.value,
    toCombine.value,
    details.value,
    description.value,
    phone.value,
  ])
const saved = ref(snapshot())
useLeaveGuard(() => snapshot() !== saved.value || (!item.value && files.value.length > 0))

function fill(i: BazaarItem) {
  item.value = i
  name.value = i.name
  priceText.value = i.price_cents ? moneyInput(i.price_cents) : ''
  toCombine.value = i.price_cents === null
  details.value = i.details
  description.value = i.description
  phone.value = i.whatsapp ? whatsappDisplay(i.whatsapp) : ''
  saved.value = snapshot()
}

watch(
  () => props.id,
  async (id) => {
    if (!id) return
    loading.value = true
    try {
      fill(await api.getBazaarItemById(id))
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

const price = computed(() => (toCombine.value ? null : parseMoney(priceText.value)))
const priceInvalid = computed(() => !toCombine.value && !!priceText.value.trim() && !price.value)
const canSave = computed(
  () => !!name.value.trim() && (toCombine.value || !!price.value) && !busy.value && !uploading.value,
)
const defaultPhone = computed(() => {
  const d = bazaarWhatsapp(settings.settings)
  return d ? whatsappDisplay(d) : ''
})
const photos = computed<Photo[]>(() => item.value?.photos ?? [])

function body(): BazaarItemInput {
  return {
    name: name.value.trim(),
    price_cents: price.value,
    details: details.value.trim(),
    description: description.value.trim(),
    // The API normalizes it (DDD → country code) and turns empty into the default.
    whatsapp: phone.value.trim() || null,
  }
}

function selectFiles(ev: Event) {
  const input = ev.target as HTMLInputElement
  const picked = [...(input.files ?? [])]
  error.value =
    picked.length > MAX_PHOTOS ? `Até ${MAX_PHOTOS} fotos: ficaram as ${MAX_PHOTOS} primeiras.` : ''
  files.value = picked.slice(0, MAX_PHOTOS)
}

async function upload(list: File[]) {
  for (const [i, file] of list.entries()) {
    uploading.value = list.length > 1 ? `Enviando ${i + 1} de ${list.length}…` : 'Enviando…'
    const { blob } = await prepareUpload(file)
    await api.uploadPhoto(blob, 'bazaar', item.value!.id)
    files.value = files.value.filter((f) => f !== file)
  }
}

async function save() {
  busy.value = true
  error.value = ''
  try {
    if (item.value) fill(await api.updateBazaarItem(item.value.id, body()))
    else fill(await api.createBazaarItem(body()))
    // A new item's photos go up after it exists; if one fails, the page turns into
    // the edit form so the rest can be sent again.
    if (files.value.length) await upload([...files.value])
    router.push({ name: 'bazaar-item', params: { slug: item.value!.slug } })
  } catch (e) {
    error.value = (e as Error).message
    if (item.value) await reload()
  } finally {
    busy.value = false
    uploading.value = ''
  }
}

async function reload() {
  if (!item.value) return
  const fresh = await api.getBazaarItemById(item.value.id).catch(() => null)
  if (fresh) item.value = { ...item.value, photos: fresh.photos, cover: fresh.cover }
}

async function onFiles(ev: Event) {
  const input = ev.target as HTMLInputElement
  const picked = [...(input.files ?? [])]
  input.value = ''
  if (!picked.length || !item.value) return
  const room = MAX_PHOTOS - photos.value.length
  error.value = picked.length > room ? `Até ${MAX_PHOTOS} fotos por item.` : ''
  try {
    await upload(picked.slice(0, room))
    flash(picked.length > 1 ? 'Fotos adicionadas!' : 'Foto adicionada!')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    uploading.value = ''
    files.value = []
    await reload()
  }
}

async function photoAction(action: () => Promise<unknown>, msg: string) {
  error.value = ''
  try {
    await action()
    flash(msg)
  } catch (e) {
    error.value = (e as Error).message
  }
  await reload()
}
const makeCover = (p: Photo) => photoAction(() => api.updatePhoto(p.id, { is_cover: true }), 'Nova capa!')
async function removePhoto(p: Photo) {
  const ok = await ask({
    title: 'Excluir esta foto?',
    message: 'Dá para restaurar pela Lixeira por 30 dias.',
    confirm: 'Excluir',
    danger: true,
  })
  if (ok) photoAction(() => api.deletePhoto(p.id), 'Foto excluída.')
}

async function removeItem() {
  if (!item.value) return
  const ok = await ask({
    title: `Excluir ${item.value.name}?`,
    message:
      'Sai do bazar, mas dá para restaurar pela Lixeira por 30 dias. Se foi vendido, marque Vendido na lista.',
    confirm: 'Excluir',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteBazaarItem(item.value.id)
    saved.value = snapshot()
    router.replace({ name: 'admin-bazaar' })
  } catch (e) {
    error.value = (e as Error).message
  }
}

const back = computed(() =>
  item.value ? { name: 'bazaar-item', params: { slug: item.value.slug } } : { name: 'admin-bazaar' },
)
</script>

<template>
  <BackLink :to="back" />
  <h1>{{ item ? 'Editar item' : 'Novo item' }}</h1>

  <FormSkeleton v-if="loading" :fields="4" />
  <p v-else-if="id && !item" class="empty">{{ error }}</p>
  <template v-else>
    <section v-if="item" class="card box">
      <div class="photos-head">
        <h2>Fotos <small class="muted">{{ photos.length }}/{{ MAX_PHOTOS }}</small></h2>
        <label v-if="photos.length < MAX_PHOTOS" class="btn small" :class="{ disabled: !!uploading }">
          <PhUploadSimple aria-hidden="true" />{{ uploading || 'Adicionar' }}
          <input
            type="file"
            accept="image/*,.heic,.heif"
            multiple
            class="visually-hidden"
            :disabled="!!uploading"
            @change="onFiles"
          />
        </label>
      </div>
      <p v-if="!photos.length" class="muted small">Sem fotos ainda. Elas aparecem para todos.</p>
      <ul v-else class="photos">
        <li v-for="p in photos" :key="p.id" :class="{ cover: p.is_cover }">
          <img :src="p.thumb_url" :alt="p.caption || 'Foto'" loading="lazy" />
          <span v-if="p.is_cover" class="chip green tag">Capa</span>
          <div class="photo-actions">
            <button v-if="!p.is_cover" type="button" aria-label="Usar como capa" @click="makeCover(p)">
              <PhStar aria-hidden="true" />
            </button>
            <button type="button" aria-label="Excluir foto" @click="removePhoto(p)">
              <PhTrash aria-hidden="true" />
            </button>
          </div>
        </li>
      </ul>
    </section>

    <form class="card box" @submit.prevent="canSave && save()">
      <label class="field">
        <span>Nome</span>
        <input v-model="name" maxlength="80" required placeholder="Coleira de couro" />
      </label>
      <div class="price-row">
        <label class="field" :class="{ off: toCombine }">
          <span>Preço (R$)</span>
          <!-- Kept apart so the typed price comes back if "A combinar" is unchecked. -->
          <input v-if="toCombine" disabled placeholder="A combinar" />
          <input
            v-else
            v-model="priceText"
            inputmode="decimal"
            placeholder="25,00"
            :aria-invalid="priceInvalid"
          />
        </label>
        <label class="check">
          <input v-model="toCombine" type="checkbox" />
          A combinar
        </label>
      </div>
      <p v-if="priceInvalid" class="error small">Preço inválido. Use, por exemplo, 25,00.</p>
      <label class="field">
        <span>Detalhes (opcional)</span>
        <input v-model="details" maxlength="300" placeholder="Tamanho M, pouco uso" />
      </label>
      <label class="field">
        <span>Descrição (opcional)</span>
        <textarea v-model="description" rows="4" maxlength="4000"></textarea>
      </label>
      <label class="field">
        <span>WhatsApp (opcional)</span>
        <input
          v-model="phone"
          type="tel"
          inputmode="tel"
          autocomplete="off"
          :placeholder="defaultPhone || '(77) 99999-0000'"
        />
        <small class="muted small">
          Quem responde por este item.
          {{
            defaultPhone ? `Vazio: ${defaultPhone}, o padrão do bazar.` : 'Vazio: o padrão das Configurações.'
          }}
        </small>
      </label>
      <label v-if="!item" class="field">
        <span>Fotos (até {{ MAX_PHOTOS }})</span>
        <input type="file" accept="image/*,.heic,.heif" multiple :disabled="busy" @change="selectFiles" />
        <small class="hint-public">O item e as fotos aparecem para todos.</small>
      </label>

      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn block" :disabled="!canSave">
        {{ uploading || (busy ? 'Salvando…' : item ? 'Salvar' : 'Publicar no bazar') }}
      </button>
    </form>

    <button v-if="item" type="button" class="danger" @click="removeItem">
      <PhTrash aria-hidden="true" />Excluir item
    </button>
  </template>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.box {
  padding: 1rem;
  margin-bottom: 1rem;
  max-width: 640px;
}
.small {
  font-size: 0.85rem;
}
.price-row {
  display: flex;
  align-items: end;
  gap: 0.8rem;
}
.price-row .field {
  flex: 1;
}
.field.off > span {
  color: var(--muted);
}
.check {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  min-height: 44px;
  margin-bottom: 0.8rem;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
}
.check input {
  width: 1.2rem;
  height: 1.2rem;
  accent-color: var(--green);
}
.photos-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.photos-head h2 {
  margin: 0;
}
.photos-head small {
  font-size: 0.85rem;
  font-weight: 400;
}
.photos-head .disabled {
  opacity: 0.6;
  pointer-events: none;
}
.photos {
  list-style: none;
  margin: 0.8rem 0 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  gap: 0.5rem;
}
.photos li {
  position: relative;
  aspect-ratio: 1;
  border-radius: 12px;
  overflow: hidden;
  background: var(--peach);
}
.photos li.cover {
  outline: 3px solid var(--green);
}
.photos img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.tag {
  position: absolute;
  left: 4px;
  top: 4px;
  font-size: 0.7rem;
  padding: 0 0.45rem;
}
.photo-actions {
  position: absolute;
  right: 4px;
  bottom: 4px;
  display: flex;
  gap: 4px;
}
.photo-actions button {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.92);
  color: var(--brown);
  display: grid;
  place-items: center;
  font-size: 1.05rem;
  cursor: pointer;
}
.danger {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  background: none;
  border: none;
  color: var(--error);
  font: 700 0.9rem var(--font-body);
  cursor: pointer;
  min-height: 44px;
}
</style>
