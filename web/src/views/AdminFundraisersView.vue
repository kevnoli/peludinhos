<script setup lang="ts">
import { PhPlus } from '@phosphor-icons/vue'
import { ref } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import BackLink from '@/components/BackLink.vue'
import RaisedAmountSheet from '@/components/RaisedAmountSheet.vue'
import { progress } from '@/lib/animal'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import type { Fundraiser } from '@/types/models'

const fundraisers = ref<Fundraiser[] | null>(null)
const error = ref('')
const adding = ref(false)
const updating = ref<Fundraiser | null>(null)
const { toast, flash } = useToast()

async function load() {
  try {
    fundraisers.value = await api.listFundraisers()
  } catch (e) {
    error.value = (e as Error).message
  }
}
load()

async function toggle(f: Fundraiser) {
  error.value = ''
  try {
    if (f.status === 'open') await api.closeFundraiser(f.id)
    else await api.reopenFundraiser(f.id)
    flash(f.status === 'open' ? 'Pedido concluído.' : 'Pedido reaberto.')
  } catch (e) {
    error.value = (e as Error).message
  }
  await load()
}

function onCreated() {
  adding.value = false
  flash('Pedido publicado!')
  load()
}

function onRaisedSaved(fundraiser: Fundraiser) {
  updating.value = null
  fundraisers.value = (fundraisers.value ?? []).map((f) => (f.id === fundraiser.id ? fundraiser : f))
  flash('Valor atualizado!')
}
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <div class="section-title head">
    <h1>Pedidos de <span class="script">ajuda</span></h1>
    <button class="btn small" @click="adding = true"><PhPlus aria-hidden="true" />Novo pedido</button>
  </div>
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <ul v-if="fundraisers?.length" class="card list">
    <li v-for="f in fundraisers" :key="f.id">
      <div>
        <strong>{{ f.title }}</strong>
        <div class="muted small">
          <template v-if="f.animal">{{ f.animal.name }} · </template>
          <template v-if="f.status === 'closed'">Concluída</template>
          <template v-else>{{ progress(f)?.label ?? 'Aberto' }}</template>
        </div>
      </div>
      <div class="actions">
        <button v-if="f.goal_cents !== null" class="btn small ghost" @click="updating = f">
          Atualizar valor
        </button>
        <button class="btn small" :class="{ ghost: f.status === 'closed' }" @click="toggle(f)">
          {{ f.status === 'open' ? 'Concluir' : 'Reabrir' }}
        </button>
      </div>
    </li>
  </ul>
  <p v-else-if="fundraisers" class="muted">Nenhum pedido ainda.</p>

  <AddFundraiser v-if="adding" @close="adding = false" @saved="onCreated" />
  <RaisedAmountSheet v-if="updating" :fundraiser="updating" @close="updating = null" @saved="onRaisedSaved" />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.head {
  margin-top: 0;
}
.small {
  font-size: 0.85rem;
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
.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.4rem;
}
</style>
