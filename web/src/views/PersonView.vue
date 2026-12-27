<script setup lang="ts">
import { PhEye, PhFileText, PhNotePencil, PhWhatsappLogo } from '@/lib/icons'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import PersonSheet from '@/components/PersonSheet.vue'
import PhotoViewer from '@/components/PhotoViewer.vue'
import { ask } from '@/lib/confirm'
import { dateLong, dateShort } from '@/lib/format'
import { waLink, whatsappDisplay } from '@/lib/people'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import type { Person } from '@/types/models'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'

/** Person page (spec §5): contact, then adoptions and foster stays. Admin only. */
const props = defineProps<{ id: string }>()
const router = useRouter()
const person = ref<Person | null>(null)
const loading = ref(true)
const error = ref('')
const cpf = ref('')
const editing = ref(false)
const term = ref('')
const { toast, flash } = useToast()

async function load() {
  loading.value = true
  error.value = ''
  cpf.value = ''
  term.value = ''
  try {
    person.value = await api.getPerson(props.id)
    document.title = `${person.value.full_name} · Peludinhos`
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}
watch(() => props.id, load, { immediate: true })

const address = computed(() => {
  const p = person.value
  if (!p) return ''
  const line1 = [p.street, p.number, p.complement].filter(Boolean).join(', ')
  const cep = p.cep ? `CEP ${p.cep.slice(0, 5)}-${p.cep.slice(5)}` : ''
  return [line1, p.neighborhood, p.city, cep].filter(Boolean).join(' · ')
})
const hasHistory = computed(() => !!person.value?.has_history)

async function showCpf() {
  try {
    cpf.value = await api.revealCpf(props.id)
  } catch (e) {
    flash((e as Error).message)
  }
}

async function remove() {
  const p = person.value
  if (!p) return
  if (!hasHistory.value) {
    const ok = await ask({
      title: `Excluir ${p.full_name}?`,
      message: 'Isso não pode ser desfeito.',
      confirm: 'Excluir',
      danger: true,
    })
    if (!ok) return
    try {
      await api.deletePerson(p.id)
      router.replace({ name: 'people' })
    } catch (e) {
      flash((e as Error).message)
    }
    return
  }
  const ok = await ask({
    title: `Remover os dados de ${p.full_name}?`,
    message:
      'Nome, WhatsApp, CPF, endereço, observações e termos são apagados de vez. As adoções e LTs continuam no histórico como "Pessoa removida".',
    confirm: 'Remover dados',
    danger: true,
  })
  if (!ok) return
  try {
    person.value = await api.anonymizePerson(p.id)
    flash('Dados removidos.')
  } catch (e) {
    flash((e as Error).message)
  }
}

function onSaved(p: Person) {
  person.value = p
  editing.value = false
  cpf.value = ''
  flash('Salvo!')
}
</script>

<template>
  <BackLink :to="{ name: 'people' }" />
  <div v-if="loading && !person">
    <span class="sk" style="height: 2rem; width: 55%; margin: 0.5rem 0 1rem"></span>
    <ListSkeleton :rows="3" />
    <ListSkeleton :rows="2" />
  </div>
  <p v-else-if="error && !person" class="empty">{{ error }}</p>
  <article v-else-if="person">
    <div class="title">
      <h1>{{ person.full_name }}</h1>
      <button v-if="!person.anonymized_at" class="btn small compact ghost" @click="editing = true">
        <PhNotePencil aria-hidden="true" />Editar
      </button>
    </div>
    <p v-if="person.anonymized_at" class="muted">Dados removidos em {{ dateLong(person.anonymized_at) }}.</p>

    <dl v-else class="card facts">
      <dt>WhatsApp</dt>
      <dd>
        <a v-if="person.whatsapp" :href="waLink(person.whatsapp)" target="_blank" rel="noopener" class="wa"
          ><PhWhatsappLogo aria-hidden="true" />{{ whatsappDisplay(person.whatsapp) }}</a
        >
        <span v-else class="muted">—</span>
      </dd>
      <dt>CPF</dt>
      <dd>
        <template v-if="person.cpf_masked">
          {{ cpf || person.cpf_masked }}
          <button v-if="!cpf" class="link" @click="showCpf"><PhEye aria-hidden="true" />Mostrar</button>
        </template>
        <span v-else class="muted">—</span>
      </dd>
      <dt>Endereço</dt>
      <dd>{{ address || '—' }}</dd>
      <template v-if="person.notes">
        <dt>Observações</dt>
        <dd class="notes">{{ person.notes }}</dd>
      </template>
    </dl>
    <p v-if="person.consent_at && !person.anonymized_at" class="muted small compact">
      Concordou em guardar os dados em {{ dateShort(person.consent_at) }}.
    </p>

    <template v-if="person.adoptions.length">
      <h2>Adoções</h2>
      <ul class="card list">
        <li v-for="a in person.adoptions" :key="a.id">
          <RouterLink :to="{ name: 'animal', params: { slug: a.animal.slug } }"
            ><strong>{{ a.animal.name }}</strong></RouterLink
          >
          <span class="muted small compact">
            Adotou em {{ dateShort(a.adopted_at) }}
            <template v-if="a.status === 'returned' && a.returned_at">
              · devolução em {{ dateShort(a.returned_at) }}</template
            >
          </span>
          <span v-if="a.return_reason" class="small compact">Motivo: {{ a.return_reason }}</span>
          <span class="small compact">
            <button
              v-if="a.term_file_id"
              type="button"
              class="text-action"
              @click="term = api.termUrl(a.term_file_id)"
            >
              <PhFileText aria-hidden="true" />Ver termo
            </button>
            <template v-else>{{ a.term_signed ? 'Termo assinado' : 'Sem termo assinado' }}</template>
          </span>
          <span v-if="a.notes" class="small compact notes">{{ a.notes }}</span>
        </li>
      </ul>
    </template>

    <template v-if="person.foster_stays.length">
      <h2>Lar temporário</h2>
      <ul class="card list">
        <li v-for="s in person.foster_stays" :key="s.id">
          <RouterLink :to="{ name: 'animal', params: { slug: s.animal.slug } }"
            ><strong>{{ s.animal.name }}</strong></RouterLink
          >
          <span class="muted small compact">
            <template v-if="s.ended_at">{{ dateShort(s.started_at) }} a {{ dateShort(s.ended_at) }}</template>
            <template v-else>Desde {{ dateShort(s.started_at) }} · agora</template>
          </span>
        </li>
      </ul>
    </template>

    <div v-if="!person.anonymized_at" class="danger">
      <button class="btn small compact ghost" @click="remove">
        {{ hasHistory ? 'Remover dados' : 'Excluir pessoa' }}
      </button>
    </div>

    <PersonSheet v-if="editing" :person="person" @close="editing = false" @saved="onSaved" />
    <div v-if="toast" class="toast" role="status">{{ toast }}</div>
  </article>
  <PhotoViewer
    v-if="term"
    :src="term"
    alt="Termo de adoção"
    document
    filename="termo-de-adocao.pdf"
    @close="term = ''"
  />
</template>

<style scoped>
.title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
}
.title h1 {
  margin: 0;
  overflow-wrap: anywhere;
}
.facts {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.45rem 1rem;
  padding: 1rem;
  margin: 1rem 0 0.5rem;
}
.facts dt {
  font-weight: 700;
  color: var(--muted);
}
.facts dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.notes {
  white-space: pre-line;
}
.wa,
.link {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  margin-left: 0.4rem;
  border: none;
  background: none;
  padding: 0;
  font: inherit;
  font-weight: 700;
  color: var(--green-dark);
  cursor: pointer;
}
h2 {
  margin: 1.4rem 0 0.5rem;
}
.list {
  list-style: none;
  margin: 0;
  padding: 0.2rem 0.9rem;
}
.list li {
  display: grid;
  gap: 0.2rem;
  padding: 0.6rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.danger {
  margin-top: 2rem;
}
</style>
