import '@fontsource/fredoka/latin-600.css'
import '@fontsource/nunito/latin-400.css'
import '@fontsource/nunito/latin-700.css'
import '@fontsource/pacifico/latin-400.css'
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { setupPwa } from './lib/pwa'
import { router } from './router'
import './styles.css'

// Phosphor icons read these defaults: duotone everywhere, sized with the text (1em).
createApp(App).provide('weight', 'duotone').use(createPinia()).use(router).mount('#app')
setupPwa(router)
