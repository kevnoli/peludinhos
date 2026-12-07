<script setup lang="ts">
import { PhCheck, PhConfetti, PhPawPrint, PhWhatsappLogo } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import ExpenseList from '@/components/ExpenseList.vue'
import RaisedAmountSheet from '@/components/RaisedAmountSheet.vue'
import { isMoneyRequest, progress } from '@/lib/animal'
import { dateShort } from '@/lib/format'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import { waLink } from '@/lib/people'
import { useAuthStore } from '@/stores/auth'
import type { Fundraiser } from '@/types/models'

/** `hideAnimal`: on the animal's own page the link to it is redundant. */
const props = defineProps<{ fundraiser: Fundraiser; hideAnimal?: boolean }>()
const emit = defineEmits<{ updated: [fundraiser: Fundraiser] }>()
const auth = useAuthStore()
const p = computed(() => progress(props.fundraiser))
const closed = computed(() => props.fundraiser.status === 'closed')
const updating = ref(false)
// Requests that aren't money link to whoever answers for them, when one is set.
const helperHref = computed(() => {
  const f = props.fundraiser
  if (closed.value || isMoneyRequest(f) || !f.contact_whatsapp) return ''
  const text = `Oi! Posso ajudar com o pedido *${f.title}* dos Peludinhos.`
  return `${waLink(f.contact_whatsapp)}?text=${encodeURIComponent(text)}`
})

function onSaved(fundraiser: Fundraiser) {
  updating.value = false
  emit('updated', fundraiser)
}
</script>

<template>
  <article class="card fr" :class="{ closed }">
    <div class="chips">
      <span class="chip">
        <component :is="fundraiserTypeIcon[fundraiser.type]" aria-hidden="true" />{{
          fundraiserTypeLabel[fundraiser.type]
        }}
      </span>
      <span v-if="closed" class="chip green">Concluída<PhCheck aria-hidden="true" /></span>
      <RouterLink
        v-if="fundraiser.animal && !hideAnimal"
        :to="{ name: 'animal', params: { slug: fundraiser.animal.slug } }"
        class="chip animal-link"
      >
        <PhPawPrint aria-hidden="true" />{{ fundraiser.animal.name }}
      </RouterLink>
    </div>
    <h3>{{ fundraiser.title }}</h3>
    <p v-if="fundraiser.description" class="muted desc">{{ fundraiser.description }}</p>
    <template v-if="p">
      <div class="progress" role="progressbar" :aria-valuenow="p.pct" aria-valuemin="0" aria-valuemax="100">
        <div :style="{ width: p.pct + '%' }"></div>
      </div>
      <!-- "Concluída" is already the chip above; open requests say what's still missing. -->
      <p v-if="!closed" class="amounts">
        <strong v-if="p.reached"><PhConfetti aria-hidden="true" /> {{ p.label }}</strong>
        <strong v-else>{{ p.label }}</strong>
      </p>
      <p v-if="fundraiser.raised_updated_at" class="muted updated">
        atualizado em {{ dateShort(fundraiser.raised_updated_at) }}
      </p>
    </template>
    <a v-if="helperHref" :href="helperHref" class="btn small helper" target="_blank" rel="noopener">
      <PhWhatsappLogo aria-hidden="true" />{{
        fundraiser.contact_name ? `Falar com ${fundraiser.contact_name}` : 'Posso ajudar'
      }}
    </a>
    <section v-if="closed && fundraiser.expenses?.length" class="spending">
      <h4>O que foi feito com a ajuda</h4>
      <ExpenseList :expenses="fundraiser.expenses" :hide-animal="hideAnimal" />
    </section>
    <button v-if="auth.isAdmin && p" class="btn small ghost update" @click="updating = true">
      Atualizar valor
    </button>
    <slot />
  </article>
  <RaisedAmountSheet
    v-if="updating && auth.isAdmin"
    :fundraiser="fundraiser"
    @close="updating = false"
    @saved="onSaved"
  />
</template>

<style scoped>
.fr {
  padding: 1rem;
}
h3 {
  margin: 0.6rem 0 0.2rem;
}
.desc {
  margin: 0 0 0.75rem;
  font-size: 0.92rem;
  white-space: pre-line;
}
.amounts {
  margin: 0.4rem 0 0;
  font-size: 0.95rem;
}
.updated {
  margin: 0.1rem 0 0;
  font-size: 0.78rem;
}
.animal-link {
  text-decoration: none;
  background: var(--cream);
  border: 1px solid var(--line);
}
.spending,
.helper,
.update {
  margin-top: 0.75rem;
}
.spending h4 {
  margin: 0;
}
.spending ul {
  padding: 0;
}
</style>
