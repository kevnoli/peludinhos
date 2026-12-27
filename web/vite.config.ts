import { createReadStream, readdirSync, readFileSync, statSync } from 'node:fs'
import { extname, join, normalize, resolve } from 'node:path'
import { fileURLToPath, URL } from 'node:url'
import basicSsl from '@vitejs/plugin-basic-ssl'
import vue from '@vitejs/plugin-vue'
import svgLoader from 'vite-svg-loader'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig, type Plugin } from 'vite-plus'

// `pnpm dev:https` serves over HTTPS (self-signed) so phones on the LAN get the
// Web Share API (share sheet), which browsers only expose in secure contexts.
const https = process.env.HTTPS === '1'
// The API in api/ (see api/README.md). Override with PELUDINHOS_API.
const apiTarget = process.env.PELUDINHOS_API ?? 'http://127.0.0.1:8000'
// In production nginx serves /photos from the API's public media folder; in dev we do.
const mediaDir = resolve(process.env.PELUDINHOS_MEDIA_DIR ?? '../api/var/media', 'public')

const TYPES: Record<string, string> = {
  '.webp': 'image/webp',
  '.jpg': 'image/jpeg',
  '.pdf': 'application/pdf',
}

function devPhotos(): Plugin {
  return {
    name: 'peludinhos-dev-photos',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/photos', (req, res, next) => {
        const rel = normalize(decodeURIComponent((req.url ?? '/').split('?')[0])).replace(/^([/\\])+/, '')
        const file = join(mediaDir, rel)
        if (!file.startsWith(mediaDir + '/') || !TYPES[extname(file)]) return next()
        try {
          if (!statSync(file).isFile()) return next()
        } catch {
          res.statusCode = 404
          return res.end()
        }
        res.setHeader('Content-Type', TYPES[extname(file)])
        res.setHeader('Cache-Control', 'no-cache')
        createReadStream(file).pipe(res)
      })
    },
  }
}

// pdf.js loads these at run time, from wasmUrl and standardFontDataUrl
// (PdfPages.vue): decoders for scanned pages (JBIG2, JPEG 2000, ICC colours)
// and the standard fonts a PDF may leave out. Served at /pdfjs/<folder>/.
// quickjs runs a PDF's own scripts, which the viewer never does.
const pdfjsDir = fileURLToPath(new URL('./node_modules/pdfjs-dist/', import.meta.url))
const PDFJS_FOLDERS = ['wasm', 'standard_fonts']

function pdfjsFiles(): Plugin {
  const files = () =>
    PDFJS_FOLDERS.flatMap((folder) =>
      readdirSync(join(pdfjsDir, folder))
        .filter((name) => !name.startsWith('LICENSE') && !name.startsWith('quickjs'))
        .map((name) => `${folder}/${name}`),
    )
  return {
    name: 'peludinhos-pdfjs-files',
    // The ESM build also exposes its entire API to classic scripts. Our viewer
    // uses named imports only, so let the bundler drop the editors and UI.
    transform(code, id) {
      if (!id.endsWith('/pdfjs-dist/build/pdf.mjs')) return
      return code.replace('globalThis.pdfjsLib = {', 'const unusedPdfGlobals = {')
    },
    configureServer(server) {
      const known = new Set(files())
      server.middlewares.use('/pdfjs', (req, res, next) => {
        const rel = decodeURIComponent((req.url ?? '/').split('?')[0]).replace(/^\/+/, '')
        if (!known.has(rel)) return next()
        const type = rel.endsWith('.wasm')
          ? 'application/wasm'
          : rel.endsWith('.js')
            ? 'text/javascript'
            : 'application/octet-stream'
        res.setHeader('Content-Type', type)
        createReadStream(join(pdfjsDir, rel)).pipe(res)
      })
    },
    generateBundle() {
      for (const rel of files()) {
        this.emitFile({ type: 'asset', fileName: `pdfjs/${rel}`, source: readFileSync(join(pdfjsDir, rel)) })
      }
    },
  }
}

// Let the browser start the public list while it downloads Vue. The app imports
// this same module, so the browser evaluates it once regardless of load order.
function earlyAnimals(): Plugin {
  const entry = fileURLToPath(new URL('./src/services/initialAnimals.ts', import.meta.url))
  return {
    name: 'peludinhos-early-animals',
    apply: 'build',
    transformIndexHtml(_, { bundle }) {
      const chunk = Object.values(bundle ?? {}).find((c) => c.type === 'chunk' && c.moduleIds.includes(entry))
      if (!chunk) return
      return [
        {
          tag: 'script',
          attrs: { type: 'module', async: true, crossorigin: true, src: '/' + chunk.fileName },
          injectTo: 'head-prepend',
        },
      ]
    },
  }
}

export default defineConfig({
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [{ name: 'initialAnimals', test: /initialAnimals\.ts$/ }],
        },
      },
    },
  },
  define: {
    // All components use the Composition API. Monitoring only reports errors.
    __VUE_OPTIONS_API__: false,
    __SENTRY_DEBUG__: false,
    __SENTRY_TRACING__: false,
    // The deployed commit, for error reports (Dockerfile build arg PELUDINHOS_RELEASE).
    __APP_RELEASE__: JSON.stringify(process.env.PELUDINHOS_RELEASE ?? 'dev'),
  },
  plugins: [
    vue(),
    svgLoader({
      defaultImport: 'url',
      svgoConfig: {
        plugins: [
          { name: 'addAttributesToSVGElement', params: { attributes: [{ width: '1em', height: '1em' }] } },
        ],
      },
    }),
    earlyAnimals(),
    devPhotos(),
    pdfjsFiles(),
    // PWA (spec §9): installable, app-shell-only precache. Never /api or /photos.
    VitePWA({
      injectRegister: false,
      includeAssets: [],
      manifest: {
        name: 'Peludinhos',
        short_name: 'Peludinhos',
        description: 'Peludinhos · Protetores de animais',
        lang: 'pt-BR',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        theme_color: '#4E7D4F',
        background_color: '#FFF6E9',
        icons: [
          { src: '/brand/logo-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
          { src: '/brand/logo-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
          { src: '/brand/maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        // Let the worker activate independently. Each tab reloads on a safe route change.
        clientsClaim: true,
        skipWaiting: true,
        // woff2 isn't in the plugin's defaults; the fonts must open offline too.
        globPatterns: ['**/*.{js,css,html,woff2,svg}', 'brand/*.{png,webp}'],
        // The PDF viewer opens only files from /api, so it's never needed offline.
        globIgnores: ['pdfjs/**', 'assets/pdf.worker*', 'assets/pdf-*.js'],
        navigateFallback: '/index.html',
        navigateFallbackDenylist: [/^\/api\//, /^\/photos\//],
        // No runtimeCaching: /api and /photos always go to the network.
        runtimeCaching: [],
        cleanupOutdatedCaches: true,
      },
      devOptions: { enabled: false },
    }),
    ...(https ? [basicSsl({ name: 'peludinhos-dev' })] : []),
  ],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  // `.ts.net`: allow access through `tailscale serve` (real HTTPS on the tailnet).
  server: {
    host: true,
    allowedHosts: ['.ts.net'],
    proxy: { '/api': { target: apiTarget, changeOrigin: false, xfwd: true } },
  },
  preview: { host: true, proxy: { '/api': { target: apiTarget, changeOrigin: false, xfwd: true } } },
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
