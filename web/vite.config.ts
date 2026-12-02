import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite-plus'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: { host: true },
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
