<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import BackLink from '@/components/BackLink.vue'
import CardMaker from '@/components/cards/CardMaker.vue'
import { availableTemplates, templates, type TemplateId } from '@/lib/cards'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useSettingsStore } from '@/stores/settings'
import type { Animal, Fundraiser, TimelineEntry } from '@/types/models'

const props = defineProps<{ slug: string }>()
const route = useRoute()
const router = useRouter()
const settingsStore = useSettingsStore()

const animal = ref<Animal | null>(null)
const timeline = ref<TimelineEntry[]>([])
const requests = ref<Fundraiser[]>([])
const loaded = ref(false)
const notice = ref('')

const options = computed(() =>
  animal.value ? availableTemplates({ animal: animal.value, requests: requests.value }) : [],
)

// ?r=<request id>: which request the help card is about.
const requestId = computed(() => {
  const r = route.query.r as string | undefined
  return (
    requests.value.find((x) => x.id === r)?.id ??
    requests.value.find((x) => x.status === 'open')?.id ??
    requests.value[0]?.id
  )
})

onMounted(async () => {
  try {
    // Loaded once: wait for the session check so an admin gets the admin data.
    await useAuthStore().ensure()
    const a = await api.getAnimal(props.slug)
    if (a) {
      const [t, f] = await Promise.all([
        api.listTimeline(a),
        api.listFundraisers({ animalSlug: a.slug }),
        settingsStore.ensure(),
      ])
      // Images are public: only public entries, even when an admin makes them (spec §2).
      timeline.value = t.filter((e) => e.is_public)
      requests.value = f
    }
    animal.value = a
  } catch (e) {
    notice.value = (e as Error).message
  }
  loaded.value = true
})

// Reads everything the card depends on up front, so a change (another request) is a new
// function and the card redraws.
const build = computed(() => {
  const ctx = {
    animal: animal.value!,
    settings: settingsStore.settings!,
    timeline: timeline.value,
    requests: requests.value,
    requestId: requestId.value,
  }
  return (id: string) => templates.find((t) => t.id === id)!.build(ctx)
})

const pageUrl = computed(() => `${location.origin}/animais/${props.slug}`)
function caption(templateId: string): string {
  const name = animal.value?.name ?? ''
  const s = settingsStore.settings
  switch (templateId as TemplateId) {
    case 'missing': {
      const contact = [s?.adoption_contact_name, s?.adoption_contact_phone].filter(Boolean).join(' ')
      return `Procura-se ${name}!${contact ? ` Se viu, avise ${contact}.` : ''} ${pageUrl.value}`
    }
    case 'help': {
      const request = requests.value.find((item) => item.id === requestId.value)
      return request?.status === 'closed'
        ? `Pedido concluído: ${request.title}. ${pageUrl.value}`
        : `Ajude ${name}! ${pageUrl.value}`
    }
    default:
      return `Adote ${name}! ${pageUrl.value}`
  }
}
</script>

<template>
  <BackLink :to="{ name: 'animal', params: { slug } }" />
  <h1>Criar <span class="script">imagem</span></h1>

  <p v-if="loaded && !animal" class="empty">Não encontramos esse peludinho.</p>
  <p v-else-if="loaded && !options.length" class="empty">
    Nenhum modelo para {{ animal?.name }} agora. Os modelos aparecem quando o animal está para adoção,
    desaparecido ou tem um pedido de ajuda aberto.
  </p>
  <p v-else-if="notice" class="empty">{{ notice }}</p>

  <CardMaker
    v-if="animal && options.length && settingsStore.settings"
    :subject="animal"
    :templates="options"
    :build="build"
    :caption="caption"
    :page-url="pageUrl"
    :title="animal.name"
    :file-slug="slug"
    :instagram="settingsStore.settings.instagram"
  >
    <template #pickers="{ template }">
      <label v-if="template === 'help' && requests.length > 1" class="field request">
        <span class="visually-hidden">Pedido</span>
        <select
          :value="requestId"
          @change="
            router.replace({ query: { ...route.query, r: ($event.target as HTMLSelectElement).value } })
          "
        >
          <option v-for="r in requests" :key="r.id" :value="r.id">
            {{ r.title }}{{ r.status === 'closed' ? ' (concluída)' : '' }}
          </option>
        </select>
      </label>
    </template>
  </CardMaker>
</template>

<style scoped>
.request {
  margin: 0;
}
</style>
