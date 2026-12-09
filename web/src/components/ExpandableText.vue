<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

/** Long text (a book's synopsis) cut to a few lines, with "Ver mais" only when it's cut. */
const props = withDefaults(defineProps<{ text: string; lines?: number }>(), { lines: 5 })

const el = ref<HTMLElement | null>(null)
const open = ref(false)
const cut = ref(false)

function measure() {
  if (!el.value || open.value) return
  cut.value = el.value.scrollHeight > el.value.clientHeight + 1
}

let observer: ResizeObserver | undefined
onMounted(() => {
  measure()
  observer = new ResizeObserver(measure)
  if (el.value) observer.observe(el.value)
})
onBeforeUnmount(() => observer?.disconnect())
watch(
  () => props.text,
  async () => {
    open.value = false
    await nextTick()
    measure()
  },
)
</script>

<template>
  <div class="expandable">
    <p ref="el" class="text" :class="{ clamped: !open }" :style="{ '--lines': props.lines }">{{ text }}</p>
    <button v-if="cut" type="button" class="more" :aria-expanded="open" @click="open = !open">
      {{ open ? 'Ver menos' : 'Ver mais' }}
    </button>
  </div>
</template>

<style scoped>
.text {
  margin: 0;
  white-space: pre-line;
}
.clamped {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: var(--lines);
  line-clamp: var(--lines);
  overflow: hidden;
}
.more {
  margin-top: 0.25rem;
  padding: 0.25rem 0;
  border: none;
  background: none;
  color: var(--green);
  font-family: var(--font-head);
  font-weight: 600;
  font-size: 1rem;
  cursor: pointer;
}
</style>
