<script setup lang="ts">
import { PhArrowLeft, PhGlobe, PhLock, PhStar, PhTrash, PhUploadSimple } from '@phosphor-icons/vue'
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { todayISO, toDay } from '@/lib/format'
import { prepareUpload } from '@/lib/image'
import {
  fivFelvLabel,
  flowStatuses,
  sexLabel,
  sizeLabel,
  speciesIcon,
  speciesLabel,
  statusLabel,
  statusOrder,
  traitLabels,
} from '@/lib/labels'
import { useUnsaved } from '@/lib/unsaved'
import { api } from '@/services/api'
import type { Animal, AnimalInput, AnimalStatus, FivFelv, PhotoAdmin } from '@/types/models'

/** New animal (no `id`) or edit. Status isn't edited here: it changes through the timeline. */
const props = defineProps<{ id?: string }>()
const router = useRouter()
const route = useRoute()

const blank = (): AnimalInput => ({
  name: '',
  species: 'dog',
  sex: 'female',
  age_estimate: '',
  size: null,
  fiv_felv: null,
  traits: { docile: false, neutered: false, dewormed: false, deparasitized: false },
  found_location: '',
  current_location: '',
  description: '',
  rescued_at: todayISO(),
  private_notes: '',
})

const form = reactive<AnimalInput>(blank())
const status = ref<AnimalStatus>('rescued')
const animal = ref<Animal | null>(null)
const photos = ref<PhotoAdmin[]>([])
const loading = ref(!!props.id)
const busy = ref(false)
const error = ref('')
const uploading = ref('')
const toast = ref('')
let saved = JSON.stringify(form)

const startStatuses = statusOrder.filter((s) => !flowStatuses.includes(s))
const fivOptions: FivFelv[] = ['not_tested', 'negative', 'positive']

useUnsaved(() => JSON.stringify(form) !== saved)

function fill(a: Animal) {
  Object.assign(form, {
    name: a.name,
    species: a.species,
    sex: a.sex,
    age_estimate: a.age_estimate,
    size: a.size,
    fiv_felv: a.fiv_felv,
    traits: { ...a.traits },
    found_location: a.found_location,
    current_location: a.current_location,
    description: a.description,
    rescued_at: toDay(a.rescued_at),
    private_notes: a.private_notes ?? '',
  } satisfies AnimalInput)
  saved = JSON.stringify(form)
}

async function loadPhotos(id: string) {
  photos.value = (await api.listAnimalPhotos(id)).filter((p) => p.owner_kind === 'animal')
}

watch(
  () => props.id,
  async (id) => {
    if (!id) {
      Object.assign(form, blank())
      saved = JSON.stringify(form)
      return
    }
    loading.value = true
    try {
      const a = await api.getAnimalById(id)
      animal.value = a
      fill(a)
      await loadPhotos(id)
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

// Porte is for dogs, FIV/FeLV for cats (spec §10): switching species clears the other one.
watch(
  () => form.species,
  (s) => {
    if (s === 'cat') form.size = null
    else form.fiv_felv = null
  },
)

const canSave = computed(() => form.name.trim().length > 0 && !!form.rescued_at && !busy.value)

function flash(msg: string) {
  toast.value = msg
  setTimeout(() => (toast.value = ''), 2500)
}

async function save() {
  busy.value = true
  error.value = ''
  const body: AnimalInput = { ...form, name: form.name.trim(), traits: { ...form.traits } }
  try {
    if (props.id) {
      const a = await api.updateAnimal(props.id, body)
      saved = JSON.stringify(form)
      router.push({ name: 'animal', params: { slug: a.slug } })
    } else {
      const a = await api.createAnimal({ ...body, status: status.value })
      saved = JSON.stringify(form)
      router.replace({ name: 'animal-edit', params: { id: a.id }, query: { novo: '1' } })
    }
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}

async function onFiles(ev: Event) {
  const input = ev.target as HTMLInputElement
  const files = [...(input.files ?? [])]
  input.value = ''
  if (!props.id || !files.length) return
  error.value = ''
  try {
    for (const [i, file] of files.entries()) {
      uploading.value = files.length > 1 ? `Enviando ${i + 1} de ${files.length}…` : 'Enviando…'
      const { blob } = await prepareUpload(file)
      await api.uploadPhoto(blob, 'animal', props.id)
    }
    flash(files.length > 1 ? 'Fotos adicionadas!' : 'Foto adicionada!')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    uploading.value = ''
    await loadPhotos(props.id)
  }
}

async function photoAction(action: () => Promise<unknown>, msg: string) {
  if (!props.id) return
  error.value = ''
  try {
    await action()
    flash(msg)
  } catch (e) {
    error.value = (e as Error).message
  }
  await loadPhotos(props.id)
}
const makeCover = (p: PhotoAdmin) =>
  photoAction(() => api.updatePhoto(p.id, { is_cover: true }), 'Nova capa!')
function removePhoto(p: PhotoAdmin) {
  if (!confirm('Excluir esta foto? Dá para restaurar pela Lixeira por 30 dias.')) return
  photoAction(() => api.deletePhoto(p.id), 'Foto excluída.')
}

async function removeAnimal() {
  if (!props.id || !animal.value) return
  if (!confirm(`Excluir ${animal.value.name}? Some do site, mas dá para restaurar pela Lixeira por 30 dias.`))
    return
  try {
    await api.deleteAnimal(props.id)
    saved = JSON.stringify(form)
    router.replace('/admin')
  } catch (e) {
    error.value = (e as Error).message
  }
}

const back = computed(() =>
  animal.value ? { name: 'animal', params: { slug: animal.value.slug } } : { name: 'admin' },
)
</script>

<template>
  <RouterLink :to="back" class="back"><PhArrowLeft aria-hidden="true" /> Voltar</RouterLink>
  <h1 v-if="id">Editar <span class="script">{{ animal?.name ?? '' }}</span></h1>
  <h1 v-else>Novo <span class="script">peludinho</span></h1>

  <p v-if="loading" class="empty">Carregando…</p>
  <template v-else>
    <section v-if="id" class="card box">
      <div class="photos-head">
        <h2>Fotos</h2>
        <label class="btn small" :class="{ disabled: !!uploading }">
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
      <p v-if="route.query.novo && !photos.length" class="muted small">
        Cadastrado! Agora adicione as fotos. Elas aparecem para todos.
      </p>
      <p v-else-if="!photos.length" class="muted small">Sem fotos ainda. Elas aparecem para todos.</p>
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
      <div class="seg" role="radiogroup" aria-label="Espécie">
        <button
          v-for="s in ['dog', 'cat'] as const"
          :key="s"
          type="button"
          role="radio"
          :aria-checked="form.species === s"
          :class="{ on: form.species === s }"
          @click="form.species = s"
        >
          <component :is="speciesIcon[s]" aria-hidden="true" />{{ speciesLabel[s] }}
        </button>
      </div>

      <label class="field">
        <span>Nome</span>
        <input v-model="form.name" required maxlength="60" />
      </label>

      <div class="row">
        <label class="field">
          <span>Sexo</span>
          <select v-model="form.sex">
            <option v-for="(label, k) in sexLabel" :key="k" :value="k">{{ label }}</option>
          </select>
        </label>
        <label class="field">
          <span>Idade aproximada</span>
          <input v-model="form.age_estimate" maxlength="40" placeholder="Ex.: 2 anos" />
        </label>
      </div>

      <div class="row">
        <label v-if="form.species === 'dog'" class="field">
          <span>Porte (opcional)</span>
          <select v-model="form.size">
            <option :value="null">—</option>
            <option v-for="(label, k) in sizeLabel" :key="k" :value="k">{{ label }}</option>
          </select>
        </label>
        <label v-else class="field">
          <span>FIV/FeLV (opcional)</span>
          <select v-model="form.fiv_felv">
            <option :value="null">—</option>
            <option v-for="k in fivOptions" :key="k" :value="k">{{ fivFelvLabel[k] }}</option>
          </select>
        </label>
        <label class="field">
          <span>Data do resgate</span>
          <input v-model="form.rescued_at" type="date" :max="todayISO()" required />
        </label>
      </div>

      <fieldset class="traits">
        <legend>Cuidados</legend>
        <label v-for="(label, k) in traitLabels" :key="k" class="check">
          <input v-model="form.traits[k]" type="checkbox" />
          <span>{{ k === 'neutered' && form.sex === 'female' ? 'Castrada' : label }}</span>
        </label>
      </fieldset>

      <p class="public-note">
        <PhGlobe aria-hidden="true" /> Os campos abaixo aparecem para todos, como escritos.
      </p>

      <label class="field">
        <span>Encontrado em</span>
        <input v-model="form.found_location" maxlength="200" placeholder="Ex.: Feira do bairro" />
      </label>
      <label class="field">
        <span>Onde está agora <span class="hint-public">só o bairro ou "LT", nada de endereço</span></span>
        <input v-model="form.current_location" maxlength="200" placeholder="Ex.: Lar temporário, Centro" />
      </label>
      <label class="field">
        <span>Descrição</span>
        <textarea v-model="form.description" rows="4" maxlength="5000"></textarea>
      </label>

      <label class="field">
        <span
          ><PhLock aria-hidden="true" /> Notas privadas <span class="hint-public">só admins veem</span></span
        >
        <textarea v-model="form.private_notes" rows="3" maxlength="5000"></textarea>
      </label>

      <label v-if="!id" class="field">
        <span>Status</span>
        <select v-model="status">
          <option v-for="s in startStatuses" :key="s" :value="s">{{ statusLabel[s] }}</option>
        </select>
      </label>
      <p v-else-if="animal" class="muted small">
        Status: {{ statusLabel[animal.status] }}. Ele muda pela linha do tempo.
      </p>

      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn block" :disabled="!canSave">
        {{ busy ? 'Salvando…' : id ? 'Salvar' : 'Cadastrar' }}
      </button>
    </form>

    <button v-if="id && animal" type="button" class="danger" @click="removeAnimal">
      <PhTrash aria-hidden="true" />Excluir {{ animal.name }}
    </button>
  </template>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.back {
  display: inline-block;
  margin-bottom: 0.75rem;
  font-weight: 700;
  text-decoration: none;
}
.box {
  padding: 1rem;
  margin-bottom: 1rem;
  max-width: 640px;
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
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.3rem;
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
.traits {
  border: none;
  padding: 0;
  margin: 0 0 0.9rem;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.3rem;
}
.traits legend {
  font-weight: 700;
  font-size: 0.9rem;
  margin-bottom: 0.3rem;
}
.check {
  display: flex;
  gap: 0.5rem;
  align-items: center;
  font-weight: 600;
}
.check input {
  width: 22px;
  min-height: 22px;
  height: 22px;
}
.public-note {
  font-size: 0.85rem;
  color: var(--muted);
  border-top: 1px dashed var(--line);
  padding-top: 0.8rem;
}
.small {
  font-size: 0.85rem;
}
.photos-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.photos-head h2 {
  margin: 0;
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
