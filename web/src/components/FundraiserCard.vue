<script setup lang="ts">
import { computed } from 'vue'
import { money, percent } from '@/lib/format'
import { fundraiserTypeLabel } from '@/lib/labels'
import type { Dog, Fundraiser } from '@/types/models'

const props = defineProps<{ fundraiser: Fundraiser; dog?: Pick<Dog, 'name' | 'slug'> | null }>()
const pct = computed(() => percent(props.fundraiser.raised_cents, props.fundraiser.goal_cents))
const hasGoal = computed(() => props.fundraiser.goal_cents > 0)
const typeColor: Record<Fundraiser['type'], string> = {
  vaquinha: 'pink',
  transport: 'brown',
  foster: 'green',
  food: 'orange',
  medication: 'pink',
}
</script>

<template>
  <article class="card fr" :class="{ closed: fundraiser.status === 'closed' }">
    <div class="chips">
      <span class="chip" :class="typeColor[fundraiser.type]">{{ fundraiserTypeLabel[fundraiser.type] }}</span>
      <span v-if="fundraiser.status === 'closed'" class="chip">Concluída ✓</span>
      <RouterLink v-if="dog" :to="{ name: 'dog', params: { slug: dog.slug } }" class="chip dog-link">
        🐾 {{ dog.name }}
      </RouterLink>
    </div>
    <h3>{{ fundraiser.title }}</h3>
    <p class="muted desc">{{ fundraiser.description }}</p>
    <template v-if="hasGoal">
      <div class="progress" role="progressbar" :aria-valuenow="pct" aria-valuemin="0" aria-valuemax="100">
        <div :style="{ width: pct + '%' }"></div>
      </div>
      <p class="amounts">
        <strong>{{ money(fundraiser.raised_cents) }}</strong>
        <span class="muted"> de {{ money(fundraiser.goal_cents) }} · {{ pct }}%</span>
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
  opacity: 0.75;
}
h3 {
  margin: 0.6rem 0 0.2rem;
}
.desc {
  margin: 0 0 0.75rem;
  font-size: 0.92rem;
}
.amounts {
  margin: 0.4rem 0 0;
  font-size: 0.92rem;
}
.dog-link {
  text-decoration: none;
  background: var(--cream);
  border: 1px solid var(--line);
}
</style>
