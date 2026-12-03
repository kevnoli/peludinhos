<script setup lang="ts">
import { PhCheck, PhCopy, PhQrCode } from '@phosphor-icons/vue'
import QRCode from 'qrcode'
import { computed, ref, watch } from 'vue'
import { pixPayload } from '@/lib/pix'
import { useSettingsStore } from '@/stores/settings'

/** `open`: QR always visible (Ajude page). Otherwise behind a "Mostrar QR code" toggle. */
const props = withDefaults(defineProps<{ open?: boolean }>(), { open: false })

const store = useSettingsStore()
store.ensure()

const showQr = ref(props.open)
const qrUrl = ref('')
const copied = ref<'' | 'code' | 'key'>('')
const copyFailed = ref(false)

const payload = computed(() =>
  store.settings
    ? pixPayload({
        key: store.settings.pix_key,
        name: store.settings.pix_holder,
        city: store.settings.pix_city,
      })
    : '',
)

watch(
  [payload, showQr],
  async ([p, show]) => {
    if (!p || !show) return
    qrUrl.value = await QRCode.toDataURL(p, {
      errorCorrectionLevel: 'M',
      margin: 2,
      width: 512,
      color: { dark: '#3E2A20', light: '#FFFFFF' },
    })
  },
  { immediate: true },
)

async function copy(what: 'code' | 'key') {
  if (!store.settings) return
  try {
    await navigator.clipboard.writeText(what === 'code' ? payload.value : store.settings.pix_key)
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
  <section class="pix card" v-if="store.settings?.pix_key" id="pix">
    <div class="head">
      <PhQrCode class="emoji" aria-hidden="true" />
      <h3>Doe via <span class="script">Pix</span></h3>
    </div>

    <button class="btn coral block main" @click="copy('code')">
      <template v-if="copied === 'code'"
        ><PhCheck aria-hidden="true" />Copiado! Cole no app do banco</template
      >
      <template v-else><PhCopy aria-hidden="true" />Copiar Pix copia e cola</template>
    </button>

    <p v-if="copyFailed" class="error" role="alert">
      Não deu para copiar aqui. Toque e segure a chave abaixo para copiar, ou use o QR code.
    </p>

    <div class="key">
      <span class="muted label">Chave</span>
      <code>{{ store.settings.pix_key }}</code>
      <button class="btn small ghost" @click="copy('key')">
        <template v-if="copied === 'key'"><PhCheck aria-hidden="true" />Copiado</template
        ><template v-else>Copiar</template>
      </button>
    </div>

    <div v-if="showQr" class="qr">
      <img v-if="qrUrl" :src="qrUrl" alt="QR code Pix para doação" width="220" height="220" />
      <p class="muted">Aponte a câmera do app do banco</p>
    </div>
    <button v-else class="link" @click="showQr = true">Mostrar QR code</button>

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
