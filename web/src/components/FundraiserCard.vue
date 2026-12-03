<script setup lang="ts">
import { PhCheck, PhConfetti, PhPawPrint } from '@phosphor-icons/vue'
import { computed } from 'vue'
import { progress } from '@/lib/animal'
import { dateShort } from '@/lib/format'
import { fundraiserTypeIcon, fundraiserTypeLabel } from '@/lib/labels'
import type { Fundraiser } from '@/types/models'

/** `hideAnimal`: on the animal's own page the link to it is redundant. */
const props = defineProps<{ fundraiser: Fundraiser; hideAnimal?: boolean }>()
const p = computed(() => progress(props.fundraiser))
const closed = computed(() => props.fundraiser.status === 'closed')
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
      <p v-if="fundraiser.raised_updated_at && !closed" class="muted updated">
        atualizado em {{ dateShort(fundraiser.raised_updated_at) }}
      </p>
    </template>
    <slot />
  </article>
</template>

<style scoped>
.fr {
  padding: 1rem;
}
.fr.closed {
  opacity: 0.8;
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
</style>
