import { fileURLToPath, URL } from 'node:url'
import basicSsl from '@vitejs/plugin-basic-ssl'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite-plus'

// `pnpm dev:https` serves over HTTPS (self-signed) so phones on the LAN get the
// Web Share API (share sheet), which browsers only expose in secure contexts.
const https = process.env.HTTPS === '1'

export default defineConfig({
  plugins: [vue(), ...(https ? [basicSsl({ name: 'peludinhos-dev' })] : [])],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  // `.ts.net`: allow access through `tailscale serve` (real HTTPS on the tailnet).
  server: { host: true, allowedHosts: ['.ts.net'] },
  preview: { host: true },
  lint: {
    ignorePatterns: ['dist/**'],
    // tsrs can't resolve `.vue` SFC imports yet; type checking is done by vue-tsc (`pnpm typecheck`).
    options: { typeAware: false, typeCheck: false },
  },
  fmt: {
    ignorePatterns: ['dist/**', 'pnpm-lock.yaml'],
    semi: false,
    singleQuote: true,
    printWidth: 110,
  },
})
