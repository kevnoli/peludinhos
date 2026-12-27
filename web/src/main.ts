import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { useAuthStore } from './stores/auth'
import App from './App.vue'
import { setupMonitoring } from './lib/monitoring'
import { setupPwa } from './lib/pwa'
import { router } from './router'
import './styles.css'

const app = createApp(App).use(createPinia()).use(router)
window.addEventListener('session-expired', () => {
  useAuthStore().expired()
  if (router.currentRoute.value.meta.admin) {
    void router.replace({ name: 'login', query: { next: router.currentRoute.value.fullPath } })
  }
})
app.mount('#app')
void setupMonitoring(app)
setupPwa(router)
