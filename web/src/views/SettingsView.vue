<script setup lang="ts">
import { validPixKey } from '@/lib/pix'
import { computed, reactive, ref, watchEffect } from 'vue'
import BackLink from '@/components/BackLink.vue'
import { useToast } from '@/lib/toast'
import { useLeaveGuard } from '@/lib/confirm'
import { normalizeWhatsapp, whatsappDisplay } from '@/lib/people'
import { useSettingsStore } from '@/stores/settings'
import type { Settings } from '@/types/models'
import FormSkeleton from '@/components/skeletons/FormSkeleton.vue'

const store = useSettingsStore()
const { toast, flash } = useToast()
const form = reactive<Settings>({
  pix_key: '',
  pix_holder: '',
  pix_city: '',
  adoption_contact_name: '',
  adoption_contact_phone: '',
  bazar_whatsapp: null,
  instagram: '',
  group_link: '',
})
// Typed as the person writes it; stored as digits with the country code (empty = adoption contact).
const bazarPhone = ref('')
const bazarDigits = () => normalizeWhatsapp(bazarPhone.value) || null
const loaded = ref(false)
const busy = ref(false)
const error = ref('')

store.ensure()
watchEffect(() => {
  if (store.settings && !loaded.value) {
    fill()
    loaded.value = true
  }
})
function fill() {
  if (!store.settings) return
  Object.assign(form, store.settings)
  bazarPhone.value = store.settings.bazar_whatsapp ? whatsappDisplay(store.settings.bazar_whatsapp) : ''
}
const current = (): Settings => ({ ...form, bazar_whatsapp: bazarDigits() })
const dirty = computed(() => loaded.value && JSON.stringify(current()) !== JSON.stringify(store.settings))
useLeaveGuard(() => dirty.value)

async function save() {
  if (!dirty.value) {
    flash('Nada para salvar: nada mudou.')
    return
  }
  busy.value = true
  error.value = ''
  try {
    await store.save({ ...current(), bazar_whatsapp: bazarPhone.value.trim() || null })
    fill()
    flash('Configurações salvas!')
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <h1>Configurações</h1>
  <p v-if="loaded && !store.settings?.pix_key" class="muted">
    Preencha a chave Pix e o contato: sem eles, o Pix não aparece no site.
  </p>

  <FormSkeleton v-if="!loaded" card :fields="6" />
  <form v-else class="card form" @submit.prevent="busy || save()">
    <p class="hint-public">Tudo aqui aparece para todos no site.</p>
    <p v-if="form.pix_key && !validPixKey(form.pix_key)" class="error" role="alert">
      Para gerar o QR code, use uma chave de até 77 caracteres sem espaços ou acentos.
    </p>
    <label class="field"><span>Chave Pix</span><input v-model="form.pix_key" required /></label>
    <div class="form-pair">
      <label class="field"
        ><span>Favorecido (como no banco)</span><input v-model="form.pix_holder" maxlength="120"
      /></label>
      <label class="field"
        ><span>Cidade</span><input v-model="form.pix_city" maxlength="15" required
      /></label>
    </div>
    <p class="muted small compact">
      Nome e cidade entram no QR code do Pix sem acento. O nome vai nele só até a 25ª letra; a cidade tem até
      15.
    </p>
    <div class="form-pair">
      <label class="field"><span>Contato adoção</span><input v-model="form.adoption_contact_name" /></label>
      <label class="field"
        ><span>Telefone</span><input v-model="form.adoption_contact_phone" inputmode="tel"
      /></label>
    </div>
    <label class="field"
      ><span>WhatsApp padrão do bazar (opcional)</span
      ><input
        v-model="bazarPhone"
        inputmode="tel"
        :placeholder="form.adoption_contact_phone || '(77) 99999-0000'"
    /></label>
    <p class="muted small compact">
      Cada item pode ter o seu. Vazio: o "Tenho interesse" vai para o telefone do contato de adoção.
    </p>
    <label class="field"><span>Instagram</span><input v-model="form.instagram" /></label>
    <label class="field"
      ><span>Link do grupo (WhatsApp)</span
      ><input
        v-model.trim="form.group_link"
        type="url"
        inputmode="url"
        placeholder="https://chat.whatsapp.com/…"
        pattern="https://chat\.whatsapp\.com/[A-Za-z0-9]{10,40}(\?[A-Za-z0-9_=&.\-]*)?"
        title="Só o link do grupo, no formato https://chat.whatsapp.com/…"
    /></label>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <button class="btn block" :disabled="busy">{{ busy ? 'Salvando…' : 'Salvar' }}</button>
  </form>
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.form {
  padding: 1rem;
}
.form .hint-public {
  margin: 0 0 0.6rem;
}
</style>
