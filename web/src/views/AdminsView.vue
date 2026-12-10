<script setup lang="ts">
import { PhCopy, PhUserPlus, PhWhatsappLogo } from '@phosphor-icons/vue'
import { computed, ref } from 'vue'
import BackLink from '@/components/BackLink.vue'
import PasswordSheet from '@/components/PasswordSheet.vue'
import ListSkeleton from '@/components/skeletons/ListSkeleton.vue'
import { ask } from '@/lib/confirm'
import { dateShort, relativeDays, TZ } from '@/lib/format'
import { useToast } from '@/lib/toast'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import type { AdminAccount, NewInvite, PendingInvite } from '@/types/models'

/** Admins (spec §3, "Team and permissions", stage A): invite, deactivate,
 * reactivate. Each change asks for the admin's own password. */
const auth = useAuthStore()
const { toast, flash } = useToast()

const admins = ref<AdminAccount[] | null>(null)
const invites = ref<PendingInvite[]>([])
const error = ref('')
const created = ref<NewInvite | null>(null)
const copyFailed = ref(false)

/** The open password sheet: a new invite, or (de)activating someone. */
const confirming = ref<{ kind: 'invite' } | { kind: 'active'; admin: AdminAccount } | null>(null)

async function load() {
  try {
    ;[admins.value, invites.value] = await Promise.all([api.listAdmins(), api.listInvites()])
  } catch (e) {
    error.value = (e as Error).message
  }
}
load()

const time = (t: string) =>
  new Date(t).toLocaleTimeString('pt-BR', { timeZone: TZ, hour: '2-digit', minute: '2-digit' })

function lastLogin(a: AdminAccount): string {
  return a.last_login_at ? `Último acesso ${relativeDays(a.last_login_at)}` : 'Ainda não entrou'
}

const sheet = computed(() => {
  const c = confirming.value
  if (!c) return null
  if (c.kind === 'invite') {
    return {
      title: 'Convidar admin',
      message:
        'O link cria uma conta com acesso a tudo, inclusive aos dados das pessoas. Ele vale por 24 horas e para uma conta só.',
      submitLabel: 'Criar link',
      danger: false,
      run: async (pw: string) => {
        created.value = await api.createInvite(pw)
        copyFailed.value = false
      },
    }
  }
  const a = c.admin
  return a.is_active
    ? {
        title: `Desativar ${a.name}?`,
        message: `${a.name} sai na hora de todos os aparelhos e não consegue mais entrar. O que fez continua no app, e dá para reativar depois.`,
        submitLabel: 'Desativar',
        danger: true,
        run: async (pw: string) => {
          await api.setAdminActive(a.id, false, pw)
          flash(`Acesso de ${a.name} desativado.`)
        },
      }
    : {
        title: `Reativar ${a.name}?`,
        message: `${a.name} volta a entrar com a mesma senha de antes.`,
        submitLabel: 'Reativar',
        danger: false,
        run: async (pw: string) => {
          await api.setAdminActive(a.id, true, pw)
          flash(`Acesso de ${a.name} reativado.`)
        },
      }
})

function done() {
  confirming.value = null
  void load()
}

const shareText = computed(() =>
  created.value ? `Seu convite para ser admin do Peludinhos (vale por 24 horas): ${created.value.url}` : '',
)

async function copy() {
  if (!created.value) return
  try {
    await navigator.clipboard.writeText(created.value.url)
    copyFailed.value = false
    flash('Link copiado!')
  } catch {
    copyFailed.value = true
  }
}

async function cancel(invite: PendingInvite) {
  const ok = await ask({
    title: 'Cancelar o convite?',
    message: 'O link para de funcionar na hora.',
    confirm: 'Cancelar convite',
    cancel: 'Voltar',
    danger: true,
  })
  if (!ok) return
  error.value = ''
  try {
    await api.cancelInvite(invite.id)
    if (created.value?.id === invite.id) created.value = null
    flash('Convite cancelado.')
  } catch (e) {
    error.value = (e as Error).message
  }
  await load()
}
</script>

<template>
  <BackLink :to="{ name: 'admin' }" />
  <h1>Admins</h1>
  <p class="muted">Quem tem acesso à área de admin. Todos podem ver e mudar tudo.</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>

  <ul v-if="admins" class="card list">
    <li v-for="a in admins" :key="a.id" :class="{ off: !a.is_active }">
      <div class="who">
        <strong>{{ a.name }}<span v-if="a.id === auth.user?.id" class="muted"> (você)</span></strong>
        <div class="muted small">{{ a.email }}</div>
        <div class="muted small">
          <span v-if="!a.is_active" class="chip coral">Sem acesso</span>
          {{ lastLogin(a) }}
        </div>
      </div>
      <button
        v-if="a.id !== auth.user?.id"
        type="button"
        class="btn small ghost"
        @click="confirming = { kind: 'active', admin: a }"
      >
        {{ a.is_active ? 'Desativar' : 'Reativar' }}
      </button>
    </li>
  </ul>
  <ListSkeleton v-else-if="!error" :rows="2" />

  <section v-if="created" class="card created" aria-live="polite">
    <strong>Link do convite</strong>
    <p class="muted small">Ele só aparece agora. Envie só para quem vai ser admin.</p>
    <p class="url">{{ created.url }}</p>
    <div class="actions">
      <a
        class="btn small"
        :href="`https://wa.me/?text=${encodeURIComponent(shareText)}`"
        target="_blank"
        rel="noopener"
      >
        <PhWhatsappLogo aria-hidden="true" />Enviar no WhatsApp
      </a>
      <button type="button" class="btn small ghost" @click="copy"><PhCopy aria-hidden="true" />Copiar</button>
    </div>
    <p v-if="copyFailed" class="error small" role="alert">Não deu para copiar. Toque e segure o link.</p>
  </section>

  <button v-if="admins" type="button" class="btn block invite" @click="confirming = { kind: 'invite' }">
    <PhUserPlus aria-hidden="true" />Convidar admin
  </button>

  <template v-if="invites.length">
    <h2 class="group">Convites pendentes</h2>
    <ul class="card list">
      <li v-for="i in invites" :key="i.id">
        <div>
          <strong>Vale até {{ dateShort(i.expires_at) }}, {{ time(i.expires_at) }}</strong>
          <div v-if="i.created_by_name" class="muted small">Criado por {{ i.created_by_name }}</div>
        </div>
        <button type="button" class="btn small ghost" @click="cancel(i)">Cancelar</button>
      </li>
    </ul>
  </template>

  <PasswordSheet
    v-if="sheet"
    :title="sheet.title"
    :message="sheet.message"
    :submit-label="sheet.submitLabel"
    :danger="sheet.danger"
    :run="sheet.run"
    @close="confirming = null"
    @done="done"
  />
  <div v-if="toast" class="toast" role="status">{{ toast }}</div>
</template>

<style scoped>
.small {
  font-size: 0.85rem;
}
.list {
  list-style: none;
  margin: 0;
  padding: 0.3rem 0.9rem;
}
.list li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  padding: 0.6rem 0;
  border-bottom: 1px dashed var(--line);
}
.list li:last-child {
  border: none;
}
.who {
  min-width: 0;
}
.who .muted {
  overflow-wrap: anywhere;
}
.off strong {
  color: var(--muted);
}
.chip {
  margin-right: 0.3rem;
  padding: 0 0.55rem;
  font-size: 0.75rem;
}
.invite {
  margin-top: 1rem;
}
.created {
  margin-top: 1rem;
  padding: 0.9rem;
}
.created p {
  margin: 0.25rem 0;
}
.url {
  padding: 0.5rem 0.6rem;
  border-radius: 8px;
  background: var(--cream);
  font-size: 0.85rem;
  overflow-wrap: anywhere;
  user-select: all;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.5rem;
}
.group {
  margin: 1.4rem 0 0.5rem;
  font-size: 0.8rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--green-dark);
}
</style>
