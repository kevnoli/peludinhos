<script setup lang="ts">
import { PhCheck, PhCopy, PhQrCode } from '@/lib/icons'
import { pixQrUrl } from '@/lib/qr'
import { computed, ref } from 'vue'
import { pixPayload } from '@/lib/pix'
import { useSettingsStore } from '@/stores/settings'

/** `open`: QR always visible (Ajude page). Otherwise behind a "Mostrar QR code" toggle. */
const props = withDefaults(defineProps<{ open?: boolean }>(), { open: false })

const store = useSettingsStore()
store.ensure()

const showQr = ref(props.open)
const copied = ref<'' | 'code' | 'key'>('')
const copyFailed = ref(false)

const key = computed(() => store.settings?.pix_key.trim() ?? '')
const payload = computed(() =>
  store.settings
    ? pixPayload({
        key: key.value,
        name: store.settings.pix_holder,
        city: store.settings.pix_city,
      })
    : '',
)

const qrUrl = computed(() => (showQr.value && payload.value ? pixQrUrl(payload.value, 512, 2) : ''))

async function copy(what: 'code' | 'key') {
  if (!store.settings) return
  try {
    await navigator.clipboard.writeText(what === 'code' ? payload.value : key.value)
    copyFailed.value = false
    copied.value = what
    setTimeout(() => (copied.value = ''), 2000)
  } catch {
    // Clipboard blocked (some in-app browsers): say so instead of doing nothing.
    copyFailed.value = true
  }
}
</script>

<template>
  <section class="pix card" v-if="store.settings && key" id="pix">
    <div class="head">
      <PhQrCode class="emoji" aria-hidden="true" />
      <h3>Doe via <span class="script">Pix</span></h3>
    </div>

    <button v-if="payload" class="btn coral block main" @click="copy('code')">
      <template v-if="copied === 'code'"
        ><PhCheck aria-hidden="true" />Copiado! Cole no app do banco</template
      >
      <template v-else><PhCopy aria-hidden="true" />Copiar Pix copia e cola</template>
    </button>

    <p v-if="copyFailed" class="error" role="alert">
      Não deu para copiar aqui. Toque e segure a chave abaixo para copiar.
    </p>

    <div class="key">
      <span class="muted label">Chave</span>
      <code>{{ key }}</code>
      <button class="btn small ghost" @click="copy('key')">
        <template v-if="copied === 'key'"><PhCheck aria-hidden="true" />Copiado</template
        ><template v-else>Copiar</template>
      </button>
    </div>

    <div v-if="payload && showQr" class="qr">
      <img v-if="qrUrl" :src="qrUrl" alt="QR code Pix para doação" width="220" height="220" />
      <p class="muted">Aponte a câmera do app do banco</p>
    </div>
    <button v-else-if="payload" class="link" @click="showQr = true">Mostrar QR code</button>

    <p class="muted holder">Favorecido: {{ store.settings.pix_holder }}</p>
  </section>
</template>

<style scoped>
.pix {
  padding: 1rem;
  background: linear-gradient(135deg, #fff, var(--cream));
  border: 2px dashed var(--orange);
  scroll-margin-top: 80px;
}
.head {
  display: flex;
  gap: 0.75rem;
  align-items: center;
}
.head h3 {
  margin: 0;
}
.emoji {
  font-size: 2rem;
  color: var(--orange);
}
.main {
  margin-top: 0.75rem;
}
.key {
  margin-top: 0.6rem;
  display: flex;
  gap: 0.5rem;
  align-items: center;
  background: #fff;
  border-radius: 12px;
  padding: 0.35rem 0.35rem 0.35rem 0.8rem;
  border: 1px solid var(--line);
}
.key .label {
  font-size: 0.75rem;
  font-weight: 700;
}
.key code {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
  font-family: var(--font-body);
  font-size: 0.9rem;
  font-weight: 700;
  line-height: 1.25;
}
.qr {
  margin-top: 0.75rem;
  text-align: center;
}
.qr img {
  width: 220px;
  max-width: 100%;
  height: auto;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: #fff;
}
.qr p {
  margin: 0.2rem 0 0;
  font-size: 0.8rem;
}
.link {
  display: block;
  margin: 0.6rem auto 0;
  background: none;
  border: none;
  color: var(--green);
  font: 700 0.9rem var(--font-body);
  text-decoration: underline;
  cursor: pointer;
  min-height: 36px;
}
.holder {
  margin: 0.4rem 0 0;
  font-size: 0.8rem;
  text-align: center;
}
</style>
