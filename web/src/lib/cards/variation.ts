/**
 * Procedural variation for the share cards (no AI): a seed picks decorative
 * choices within the brand. Same seed → same image, so a version can be
 * reproduced from its link (?v=<seed>).
 */
import type { Species } from '@/types/models'
import { C } from './draw'

/** Small, fast, deterministic PRNG (mulberry32). Returns floats in [0, 1). */
export function seededRandom(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/** Stable 32-bit hash of a string (FNV-1a), used for each animal's default look. */
export function hashSeed(s: string): number {
  let h = 0x811c9dc5
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 0x01000193)
  }
  return h >>> 0
}

export function newSeed(): number {
  return Math.floor(Math.random() * 1_000_000_000) + 1
}

export type Pattern = 'grid' | 'dots' | 'stripes' | 'plain'
export type Frame = 'rounded' | 'polaroid'
export type StickerKind = 'paw' | 'heart' | 'bone' | 'fish' | 'star'

export interface Variation {
  rand: () => number
  pick<T>(items: readonly T[]): T
  between(min: number, max: number): number
  /** Poster background. */
  paper: string
  pattern: Pattern
  patternSize: number
  /** Photo tilt in radians (poster). */
  tilt: number
  frame: Frame
  /** Rotates the template's chip colors so the order changes. */
  chipOffset: number
  /** Photo layout: color of the dark gradient behind the text, as "r,g,b". */
  shade: string
  brandCorner: 'left' | 'right'
  stickerKinds: StickerKind[]
  stickerColors: string[]
}

/** The bone sticker is only for dogs; cats get a fish in its place (spec §10). */
export function makeVariation(seed: number, species: Species = 'dog'): Variation {
  const rand = seededRandom(seed)
  const pick = <T>(items: readonly T[]): T => items[Math.floor(rand() * items.length)]
  const between = (min: number, max: number) => min + rand() * (max - min)
  const kinds: StickerKind[] = ['paw', 'heart', species === 'cat' ? 'fish' : 'bone', 'star']
  return {
    rand,
    pick,
    between,
    paper: pick([C.cream, '#FDE9DC', '#EEF4EA', '#FFF6D9']),
    pattern: pick(['grid', 'grid', 'dots', 'stripes', 'plain'] as const),
    patternSize: Math.round(between(42, 62)),
    tilt: between(-0.045, 0.045),
    frame: pick(['rounded', 'polaroid'] as const),
    chipOffset: Math.floor(between(0, 4)),
    shade: pick(['25,16,11', '22,44,26', '52,20,32']),
    brandCorner: pick(['left', 'right'] as const),
    // 2–3 sticker shapes per card, so each one has a consistent "theme"
    stickerKinds: kinds
      .filter(() => rand() < 0.6)
      .concat(pick(kinds))
      .slice(0, 3),
    stickerColors: [C.orange, C.green, C.coral, C.brown].filter(() => rand() < 0.75).concat(C.orange),
  }
}
