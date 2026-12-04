<script setup lang="ts">
import { PhGlobe, PhLock } from '@phosphor-icons/vue'
import { ref, watch } from 'vue'
import { todayISO } from '@/lib/format'
import { splitTraits } from '@/lib/animal'
import { fivFelvLabel, sexLabel, sizeLabel, speciesIcon, speciesLabel } from '@/lib/labels'
import type { AnimalInput, FivFelv } from '@/types/models'

const form = defineModel<AnimalInput>({ required: true })
const fivOptions: FivFelv[] = ['not_tested', 'negative', 'positive']

// Typed as one comma-separated line, kept as a list. The text is only rebuilt when the
// list changes from outside (the animal loads), so a trailing ", " survives while typing.
const traitsText = ref(form.value.traits.join(', '))
watch(traitsText, (text) => (form.value.traits = splitTraits(text)))
watch(
  () => form.value.traits,
  (traits) => {
    if (splitTraits(traitsText.value).join('\n') !== traits.join('\n')) traitsText.value = traits.join(', ')
  },
)

watch(
  () => form.value.species,
  (species) => {
    if (species === 'cat') form.value.size = null
    else form.value.fiv_felv = null
  },
)
</script>

<template>
  <div class="seg" role="radiogroup" aria-label="Espécie">
    <button
      v-for="s in ['dog', 'cat'] as const"
      :key="s"
      type="button"
      role="radio"
      :aria-checked="form.species === s"
      :class="{ on: form.species === s }"
      @click="form.species = s"
    >
      <component :is="speciesIcon[s]" aria-hidden="true" />{{ speciesLabel[s] }}
    </button>
  </div>

  <label class="field">
    <span>Nome</span>
    <input v-model="form.name" required maxlength="60" />
  </label>

  <div class="row">
    <label class="field">
      <span>Sexo</span>
      <select v-model="form.sex">
        <option v-for="(label, k) in sexLabel" :key="k" :value="k">{{ label }}</option>
      </select>
    </label>
    <label class="field">
      <span>Idade aproximada</span>
      <input v-model="form.age_estimate" maxlength="40" placeholder="Ex.: 2 anos" />
    </label>
  </div>

  <div class="row">
    <label v-if="form.species === 'dog'" class="field">
      <span>Porte (opcional)</span>
      <select v-model="form.size">
        <option :value="null">—</option>
        <option v-for="(label, k) in sizeLabel" :key="k" :value="k">{{ label }}</option>
      </select>
    </label>
    <label v-else class="field">
      <span>FIV/FeLV (opcional)</span>
      <select v-model="form.fiv_felv">
        <option :value="null">—</option>
        <option v-for="k in fivOptions" :key="k" :value="k">{{ fivFelvLabel[k] }}</option>
      </select>
    </label>
    <label class="field">
      <span>Data do resgate</span>
      <input v-model="form.rescued_at" type="date" :max="todayISO()" required />
    </label>
  </div>

  <p class="public-note">
    <PhGlobe aria-hidden="true" /> Os campos abaixo aparecem para todos, como escritos.
  </p>

  <label class="field">
    <span>Características <span class="hint-public">separadas por vírgula</span></span>
    <input v-model="traitsText" maxlength="600" placeholder="Ex.: dócil, castrada, vermifugada" />
  </label>

  <label class="field">
    <span>Encontrado em</span>
    <input v-model="form.found_location" maxlength="200" placeholder="Ex.: Feira do bairro" />
  </label>
  <label class="field">
    <span>Onde está agora <span class="hint-public">só o bairro ou "LT", nada de endereço</span></span>
    <input v-model="form.current_location" maxlength="200" placeholder="Ex.: Lar temporário, Centro" />
  </label>
  <label class="field">
    <span>Descrição</span>
    <textarea v-model="form.description" rows="4" maxlength="5000"></textarea>
  </label>

  <label class="field">
    <span><PhLock aria-hidden="true" /> Notas privadas <span class="hint-public">só admins veem</span></span>
    <textarea v-model="form.private_notes" rows="3" maxlength="5000"></textarea>
  </label>
</template>

<style scoped>
.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.6rem;
  /* When one label wraps, the inputs still line up. */
  align-items: end;
}
.seg {
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: var(--cream);
  border-radius: 999px;
  padding: 4px;
  margin-bottom: 0.9rem;
}
.seg button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.3rem;
  border: none;
  background: transparent;
  border-radius: 999px;
  min-height: 40px;
  font: 600 0.95rem var(--font-head);
  color: var(--muted);
  cursor: pointer;
}
.seg button.on {
  background: var(--green);
  color: #fff;
}
.public-note {
  font-size: 0.85rem;
  color: var(--muted);
  border-top: 1px dashed var(--line);
  padding-top: 0.8rem;
}
</style>
