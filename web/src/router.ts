import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import AnimalsView from '@/views/AnimalsView.vue'

export const SITE_TITLE = 'Peludinhos · Protetores de animais'

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (_to, _from, saved) => saved ?? { top: 0 },
  routes: [
    { path: '/', name: 'animals', component: AnimalsView, meta: { title: 'Peludinhos' } },
    {
      path: '/animais/:slug',
      name: 'animal',
      component: () => import('@/views/AnimalDetailView.vue'),
      props: true,
    },
    {
      path: '/animais/:slug/card',
      name: 'animal-card',
      component: () => import('@/views/ShareCardView.vue'),
      props: true,
      meta: { title: 'Criar imagem' },
    },
    {
      path: '/ajude',
      name: 'fundraisers',
      component: () => import('@/views/FundraisersView.vue'),
      meta: { title: 'Ajude' },
    },
    {
      path: '/ajude/rifa/:id',
      name: 'raffle-card',
      component: () => import('@/views/RaffleCardView.vue'),
      props: true,
      meta: { title: 'Imagem da rifa' },
    },
    {
      path: '/bazar',
      name: 'bazaar',
      component: () => import('@/views/BazaarView.vue'),
      meta: { title: 'Bazar' },
    },
    {
      // Not under /bazar/: that path is an item's link (and its link preview).
      path: '/sacola',
      name: 'bazaar-cart',
      component: () => import('@/views/BazaarCartView.vue'),
      meta: { title: 'Sacola' },
    },
    {
      path: '/bazar/:slug',
      name: 'bazaar-item',
      component: () => import('@/views/BazaarItemView.vue'),
      props: true,
      meta: { title: 'Bazar' },
    },
    {
      path: '/bazar/:slug/card',
      name: 'bazaar-card',
      component: () => import('@/views/BazaarCardView.vue'),
      props: true,
      meta: { title: 'Criar imagem' },
    },
    {
      path: '/prestacao-de-contas/:month/compartilhar',
      name: 'finances-share',
      component: () => import('@/views/AccountsShareView.vue'),
      props: true,
      meta: { title: 'Compartilhar contas', admin: true },
    },
    {
      path: '/prestacao-de-contas/:month?',
      name: 'finances',
      component: () => import('@/views/FinancesView.vue'),
      props: true,
      meta: { title: 'Prestação de contas' },
    },
    {
      path: '/entrar',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: 'Entrar', hideFooter: true },
    },
    {
      path: '/convite/:token?',
      name: 'invite',
      component: () => import('@/views/InviteView.vue'),
      props: (route) => ({ token: route.params.token || route.hash.slice(1) }),
      meta: { title: 'Convite', hideFooter: true },
    },
    {
      path: '/admin',
      name: 'admin',
      component: () => import('@/views/AdminView.vue'),
      meta: { title: 'Admin', admin: true, hideFooter: true },
    },
    {
      path: '/admin/animais/novo',
      name: 'animal-new',
      redirect: { name: 'admin', query: { novo: 'animal' } },
    },
    {
      path: '/admin/animais/:id',
      name: 'animal-edit',
      component: () => import('@/views/AnimalFormView.vue'),
      props: true,
      meta: { title: 'Editar animal', admin: true, hideFooter: true },
    },
    {
      path: '/admin/pessoas',
      name: 'people',
      component: () => import('@/views/PeopleView.vue'),
      meta: { title: 'Pessoas', admin: true, hideFooter: true },
    },
    {
      path: '/admin/pessoas/:id',
      name: 'person',
      component: () => import('@/views/PersonView.vue'),
      props: true,
      meta: { title: 'Pessoa', admin: true, hideFooter: true },
    },
    {
      path: '/admin/pedidos',
      name: 'admin-fundraisers',
      component: () => import('@/views/AdminFundraisersView.vue'),
      meta: { title: 'Pedidos de ajuda', admin: true, hideFooter: true },
    },
    {
      // Full screen, to be filmed (spec §4).
      path: '/admin/sorteio/:id',
      name: 'raffle-draw',
      component: () => import('@/views/RaffleDrawView.vue'),
      props: true,
      meta: { title: 'Sorteio', admin: true, hideFooter: true },
    },
    {
      path: '/admin/bazar',
      name: 'admin-bazaar',
      component: () => import('@/views/AdminBazaarView.vue'),
      meta: { title: 'Bazar', admin: true, hideFooter: true },
    },
    {
      path: '/admin/bazar/novo',
      name: 'bazaar-new',
      component: () => import('@/views/BazaarItemFormView.vue'),
      meta: { title: 'Novo item', admin: true, hideFooter: true },
    },
    {
      path: '/admin/bazar/:id',
      name: 'bazaar-edit',
      component: () => import('@/views/BazaarItemFormView.vue'),
      props: true,
      meta: { title: 'Editar item', admin: true, hideFooter: true },
    },
    {
      path: '/admin/configuracoes',
      name: 'settings',
      component: () => import('@/views/SettingsView.vue'),
      meta: { title: 'Configurações', admin: true, hideFooter: true },
    },
    {
      path: '/admin/lixeira',
      name: 'trash',
      component: () => import('@/views/TrashView.vue'),
      meta: { title: 'Lixeira', admin: true, hideFooter: true },
    },
    {
      path: '/admin/admins',
      name: 'admins',
      component: () => import('@/views/AdminsView.vue'),
      meta: { title: 'Admins', admin: true, hideFooter: true },
    },
    {
      path: '/admin/atividade',
      name: 'activity',
      component: () => import('@/views/ActivityView.vue'),
      meta: { title: 'Atividade', admin: true, hideFooter: true },
    },
    {
      path: '/admin/conta',
      name: 'account',
      component: () => import('@/views/AccountView.vue'),
      meta: { title: 'Trocar senha', admin: true, hideFooter: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  // Only admin pages wait for the session check. Public pages show at once
  // (skeletons first) and pick up the admin view when the check answers.
  if (!to.meta.admin) {
    void auth.ensure()
    return
  }
  await auth.ensure()
  if (!auth.isAdmin) {
    return { name: 'login', query: { next: to.fullPath } }
  }
})

router.afterEach((to) => {
  const t = to.meta.title as string | undefined
  document.title = t && t !== 'Peludinhos' ? `${t} · Peludinhos` : SITE_TITLE
})
