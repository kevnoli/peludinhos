<script setup lang="ts">
import { PhCaretRight, PhPlus } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import AddFundraiser from '@/components/AddFundraiser.vue'
import BackLink from '@/components/BackLink.vue'
import { progress } from '@/lib/animal'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import type { Fundraiser } from '@/types/models'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'

const fundraisers = ref<Fundraiser[] | null>(null)
const error = ref('')
const adding = ref(false)
const editing = ref<Fundraiser | null>(null)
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

function onCreated() {
  adding.value = false
  flash('Pedido publicado!')
  load()
}

function onEdited(_: Fundraiser, message: string) {
  editing.value = null
  flash(message)
  load() // the animal or status may have changed, which moves it within the list
}

function onDeleted() {
  editing.value = null
  flash('Pedido excluído.')
  load()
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
      <!-- The whole row opens the edit sheet, which also concludes, reopens and updates the amount. -->
      <li v-for="f in g.items" :key="f.id">
        <button type="button" class="row" @click="editing = f">
          <span class="text">
            <strong>{{ f.title }}</strong>
            <span class="muted small">
              <template v-if="f.status === 'closed'">Concluída</template>
              <template v-else>{{ progress(f)?.label ?? 'Aberto' }}</template>
            </span>
          </span>
          <PhCaretRight class="caret" weight="bold" aria-hidden="true" />
        </button>
      </li>
    </ul>
  </section>
  <p v-if="fundraisers && !fundraisers.length" class="muted">Nenhum pedido ainda.</p>

  <AddFundraiser v-if="adding" @close="adding = false" @saved="onCreated" />
  <AddFundraiser
    v-if="editing"
    :fundraiser="editing"
    @close="editing = null"
    @saved="onEdited"
    @deleted="onDeleted"
  />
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
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  min-height: 3.5rem;
  padding: 0.6rem 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.row .text {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.caret {
  flex: none;
  color: var(--muted);
  font-size: 1.1rem;
}
</style>
