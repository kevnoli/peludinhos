import '@fontsource/fredoka/latin-600.css'
import '@fontsource/nunito/latin-400.css'
import '@fontsource/nunito/latin-700.css'
import '@fontsource/pacifico/latin-400.css'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { setupMonitoring } from './lib/monitoring'
import { setupPwa } from './lib/pwa'
import { router } from './router'
import './styles.css'

// Phosphor icons read these defaults: duotone everywhere, sized with the text (1em).
const app = createApp(App).provide('weight', 'duotone').use(createPinia()).use(router)
app.mount('#app')
void setupMonitoring(app)
setupPwa(router)
