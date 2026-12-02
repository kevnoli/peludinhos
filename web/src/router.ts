import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import DogsView from '@/views/DogsView.vue'

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (_to, _from, saved) => saved ?? { top: 0 },
  routes: [
    { path: '/', name: 'dogs', component: DogsView, meta: { title: 'Peludinhos' } },
    {
      path: '/animais/:slug',
      name: 'dog',
      component: () => import('@/views/DogDetailView.vue'),
      props: true,
    },
    {
      path: '/animais/:slug/card',
      name: 'dog-card',
      component: () => import('@/views/ShareCardView.vue'),
      props: true,
      meta: { title: 'Card de adoção' },
    },
    {
      path: '/ajude',
      name: 'fundraisers',
      component: () => import('@/views/FundraisersView.vue'),
      meta: { title: 'Ajude' },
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
      path: '/admin',
      name: 'admin',
      component: () => import('@/views/AdminView.vue'),
      meta: { title: 'Admin', admin: true, hideFooter: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  if (to.meta.admin && !useAuthStore().isAdmin) {
    return { name: 'login', query: { next: to.fullPath } }
  }
})

router.afterEach((to) => {
  const t = to.meta.title as string | undefined
  document.title = t && t !== 'Peludinhos' ? `${t} · Peludinhos` : 'Peludinhos | Causa Animal'
})
