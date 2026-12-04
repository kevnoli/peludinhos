<script setup lang="ts">
import { PhPlus } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import BackLink from '@/components/BackLink.vue'
import RaisedAmountSheet from '@/components/RaisedAmountSheet.vue'
import { progress } from '@/lib/animal'
import { ask } from '@/lib/confirm'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import type { Fundraiser } from '@/types/models'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'

const fundraisers = ref<Fundraiser[] | null>(null)
const error = ref('')
const adding = ref(false)
const updating = ref<Fundraiser | null>(null)
const { toast, flash } = useToast()

// One card per animal (alphabetical), requests without an animal last; open ones first.
const groups = computed(() => {
  const byKey = new Map<string, { animal: Fundraiser['animal']; items: Fundraiser[] }>()
  for (const f of fundraisers.value ?? []) {
    const key = f.animal?.id ?? ''
    if (!byKey.has(key)) byKey.set(key, { animal: f.animal, items: [] })
    byKey.get(key)!.items.push(f)
  }
  const list = [...byKey.values()]
  for (const g of list) g.items.sort((a, b) => Number(a.status === 'closed') - Number(b.status === 'closed'))
  return list.sort((a, b) =>
    !a.animal ? 1 : !b.animal ? -1 : a.animal.name.localeCompare(b.animal.name, 'pt-BR'),
  )
})

async function load() {
  try {
    fundraisers.value = await api.listFundraisers()
  } catch (e) {
    error.value = (e as Error).message
  }
}
load()

async function toggle(f: Fundraiser) {
  if (f.status === 'open') {
    const ok = await ask({
      title: `Concluir "${f.title}"?`,
      message: 'O pedido deixa de aparecer como aberto no site. Dá para reabrir depois.',
      confirm: 'Concluir',
    })
    if (!ok) return
  }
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
  <div class="section-title">
    <h1>Pedidos de <span class="script">ajuda</span></h1>
    <button class="btn small" @click="adding = true">
      <PhPlus weight="regular" aria-hidden="true" />Novo<span class="visually-hidden"> pedido</span>
    </button>
  </div>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <ListSkeleton v-else-if="!fundraisers" :rows="4" />

  <section v-for="g in groups" :key="g.animal?.id ?? 'none'">
    <h2 class="group">
      <RouterLink v-if="g.animal" :to="{ name: 'animal', params: { slug: g.animal.slug } }">{{
        g.animal.name
      }}</RouterLink>
      <template v-else>Sem animal</template>
    </h2>
    <ul class="card list">
      <li v-for="f in g.items" :key="f.id">
        <div>
          <strong>{{ f.title }}</strong>
          <div class="muted small">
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
  </section>
  <p v-if="fundraisers && !fundraisers.length" class="muted">Nenhum pedido ainda.</p>

  <AddFundraiser v-if="adding" @close="adding = false" @saved="onCreated" />
  <RaisedAmountSheet v-if="updating" :fundraiser="updating" @close="updating = null" @saved="onRaisedSaved" />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
.group {
  margin: 1.2rem 0 0.5rem;
  font-size: 1.1rem;
}
.group a {
  color: inherit;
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
