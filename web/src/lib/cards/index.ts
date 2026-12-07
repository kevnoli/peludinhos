import type { Photo, Species } from '@/types/models'
import { CENTERED, FORMATS, W, canvasToBlob, ensureFonts, type CardFormat, type PhotoCrop } from './draw'
import { bazaarTemplates, type BazaarCardContext, type BazaarTemplateId } from './bazaar'
import { COLLAGE_MAX, layouts, type LayoutId } from './layouts'
import { templates, type CardContent, type CardContext, type TemplateId } from './templates'
import { hashSeed, makeVariation, newSeed } from './variation'

export { CENTERED, COLLAGE_MAX, FORMATS, bazaarTemplates, canvasToBlob, layouts, newSeed, templates }
export type {
  BazaarCardContext,
  BazaarTemplateId,
  CardContent,
  CardContext,
  CardFormat,
  LayoutId,
  PhotoCrop,
  TemplateId,
}
export const CARD_W = W

/** Templates that make sense for this animal right now (e.g. "Procura-se" only when missing). */
export function availableTemplates(ctx: Pick<CardContext, 'animal' | 'requests'>) {
  return templates.filter((t) => t.appliesTo(ctx))
}

/** Templates for a bazar item: only while it's for sale. */
export function availableBazaarTemplates(ctx: Pick<BazaarCardContext, 'item'>) {
  return bazaarTemplates.filter((t) => t.appliesTo(ctx))
}

/** What the card is about (an animal, a bazar item): its photos and a stable id. */
export interface CardSubject {
  id: string
  photos: Photo[]
  cover: Photo | null
  /** Picks the stickers (cats get a fish instead of a bone); absent = the default set. */
  species?: Species
}

/** Each subject/template has a stable default look until someone asks for another version. */
export function defaultSeed(subjectId: string, templateId: string): number {
  return hashSeed(`${subjectId}:${templateId}`)
}

export interface RenderOptions {
  /** Variation; absent = the subject's default look for this template. */
  seed?: number
  photoCrop?: PhotoCrop
  /** Photo to feature; absent = the cover. */
  photoId?: string
  /** Collage photos in grid order; absent = the featured photo, then the others. */
  collageIds?: string[]
  format?: CardFormat
}

export async function renderCard(
  canvas: HTMLCanvasElement,
  card: {
    templateId: string
    layoutId: LayoutId
    /** The template's output (templates.ts, bazaar.ts). */
    content: CardContent
    subject: CardSubject
    instagram: string
  },
  { seed, photoCrop = CENTERED, photoId, collageIds, format = 'feed' }: RenderOptions = {},
) {
  const layout = layouts.find((l) => l.id === card.layoutId)
  if (!layout) throw new Error(`Unknown layout ${card.layoutId}`)
  await ensureFonts()
  const { photos, cover } = card.subject
  const chosen = photos.find((p) => p.id === photoId) ?? cover ?? photos[0]
  const content = {
    ...card.content,
    photoUrl: chosen?.url ?? card.content.photoUrl,
    photoUrls: (collageIds?.length
      ? collageIds.flatMap((id) => photos.filter((p) => p.id === id))
      : chosen
        ? [chosen, ...photos.filter((p) => p.id !== chosen.id)]
        : []
    ).map((p) => p.url),
    photoCrop,
  }
  const f = FORMATS[format]
  canvas.width = W
  canvas.height = f.h
  const g = canvas.getContext('2d')!
  g.save()
  await layout.draw(
    g,
    content,
    `Peludinhos | Causa Animal · ${card.instagram}`,
    makeVariation(seed ?? defaultSeed(card.subject.id, card.templateId), card.subject.species),
    f,
  )
  g.restore()
}
