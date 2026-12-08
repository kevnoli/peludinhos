<script setup lang="ts">
import { PhTrophy } from '@phosphor-icons/vue'

/** The raffle's numbers as a grid of toggle buttons. What each state means
 * is up to the sheet that shows it. */
export interface NumberState {
  /** Crossed out, like on the flyer. */
  sold?: boolean
  /** Picked by whoever is using the sheet. */
  picked?: boolean
  /** Ringed: e.g. the numbers of the buyer being looked at. */
  ring?: boolean
  /** Sold without a buyer's name (admin). */
  loose?: boolean
  /** The prize this number won. */
  prize?: string
  disabled?: boolean
}

/** `states[i]` is number i + 1. */
defineProps<{ states: NumberState[]; label: string }>()
const emit = defineEmits<{ tap: [n: number] }>()
</script>

<template>
  <div class="grid" role="group" :aria-label="label">
    <button
      v-for="(s, i) in states"
      :key="i"
      type="button"
      class="num"
      :class="{ sold: s.sold, picked: s.picked, ring: s.ring, loose: s.loose, winner: s.prize }"
      :aria-pressed="!!s.picked"
      :disabled="s.disabled"
      :title="s.prize"
      @click="emit('tap', i + 1)"
    >
      <PhTrophy v-if="s.prize" weight="fill" aria-hidden="true" />
      <span>{{ i + 1 }}</span>
    </button>
  </div>
</template>

<style scoped>
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(2.75rem, 1fr));
  gap: 0.35rem;
}
.num {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 2.75rem;
  padding: 0;
  border-radius: 10px;
  border: 2px solid var(--green);
  background: #fff;
  color: var(--green-dark);
  font: 600 0.95rem var(--font-head);
  cursor: pointer;
  user-select: none;
}
.num:focus-visible {
  outline: 3px solid var(--orange);
  outline-offset: 2px;
}
.num.sold {
  border-color: var(--line);
  background: var(--cream);
  color: var(--muted);
}
.num.sold span {
  text-decoration: line-through;
  text-decoration-color: var(--coral);
  text-decoration-thickness: 2px;
}
.num.loose {
  border-style: dashed;
  border-color: var(--muted);
}
.num.winner {
  border-color: var(--orange);
  background: var(--alert);
  color: var(--ink);
}
.num.winner svg {
  position: absolute;
  top: 2px;
  right: 3px;
  font-size: 0.7rem;
}
.num.ring {
  border-color: var(--green-dark);
  box-shadow: 0 0 0 2px var(--green-dark);
}
.num.picked {
  background: var(--coral-strong);
  border-color: var(--coral-strong);
  color: #fff;
}
.num.picked span {
  text-decoration: none;
}
.num:disabled {
  cursor: default;
}
.num:disabled:not(.sold, .winner) {
  opacity: 0.55;
}
</style>
