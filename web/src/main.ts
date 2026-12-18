import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { setupMonitoring } from './lib/monitoring'
import { setupPwa } from './lib/pwa'
import { router } from './router'
import './styles.css'

const app = createApp(App).use(createPinia()).use(router)
app.mount('#app')
void setupMonitoring(app)
setupPwa(router)
