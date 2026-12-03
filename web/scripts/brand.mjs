/**
 * Web versions of the official logos in docs/brand (spec §11). The 2000px PNGs
 * are the sources and never ship to browsers. Writes into public/brand/ (and
 * public/og-logo.jpg), which are generated, not committed. Skips files that are
 * already newer than their source, so `dev` and `build` can both run it.
 */
import { mkdir, stat } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import sharp from 'sharp'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const brand = join(root, '..', 'docs', 'brand')
const out = join(root, 'public', 'brand')
const CREME = '#FFF6E9'

const circleSrc = join(brand, 'logo-circulo-verde.png')
const horizontalSrc = join(brand, 'logo-horizontal.png')

async function fresh(target, source) {
  try {
    return (await stat(target)).mtimeMs >= (await stat(source)).mtimeMs
  } catch {
    return false
  }
}

/** The circle files have opaque white corners: keep only the circle. */
function circleMask(size) {
  const r = size / 2
  return Buffer.from(
    `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}"><circle cx="${r}" cy="${r}" r="${r}"/></svg>`,
  )
}

async function cutCircle(size) {
  return sharp(circleSrc)
    .resize(size, size)
    .composite([{ input: circleMask(size), blend: 'dest-in' }])
    .png()
    .toBuffer()
}

/** The circle centered on a creme square (opaque): Apple icon and maskable icon. */
async function onCreme(size, circleSize) {
  const circle = await cutCircle(circleSize)
  return sharp({ create: { width: size, height: size, channels: 3, background: CREME } }).composite([
    { input: circle, gravity: 'center' },
  ])
}

const jobs = [
  ...[512, 192, 180, 32].flatMap((size) => [
    [
      `logo-${size}.png`,
      circleSrc,
      async (t) =>
        sharp(await cutCircle(size))
          .png()
          .toFile(t),
    ],
    [
      `logo-${size}.webp`,
      circleSrc,
      async (t) =>
        sharp(await cutCircle(size))
          .webp({ quality: 90 })
          .toFile(t),
    ],
  ]),
  // iOS fills transparent corners with black, so the touch icon is opaque.
  ['apple-touch-icon.png', circleSrc, async (t) => (await onCreme(180, 164)).png().toFile(t)],
  // Maskable: the safe zone is the inner 80% circle.
  ['maskable-512.png', circleSrc, async (t) => (await onCreme(512, 400)).png().toFile(t)],
  [
    'logo-horizontal.webp',
    horizontalSrc,
    (t) => sharp(horizontalSrc).trim().resize({ width: 640 }).webp({ quality: 90 }).toFile(t),
  ],
  [
    'logo-horizontal.png',
    horizontalSrc,
    (t) => sharp(horizontalSrc).trim().resize({ width: 640 }).png().toFile(t),
  ],
  // Fallback link preview (og:image) when an animal has no photo: 1200px JPEG.
  [
    '../og-logo.jpg',
    horizontalSrc,
    async (t) => {
      const logo = await sharp(horizontalSrc).trim().resize({ width: 1000 }).png().toBuffer()
      return sharp({ create: { width: 1200, height: 630, channels: 3, background: CREME } })
        .composite([{ input: logo, gravity: 'center' }])
        .jpeg({ quality: 88 })
        .toFile(t)
    },
  ],
]

await mkdir(out, { recursive: true })
let made = 0
for (const [name, source, make] of jobs) {
  const target = join(out, name)
  if (await fresh(target, source)) continue
  await make(target)
  made++
}
if (made) console.log(`brand: ${made} arquivo(s) gerado(s) em public/brand`)
