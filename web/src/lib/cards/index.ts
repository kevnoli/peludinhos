import { CENTERED, FORMATS, W, canvasToBlob, ensureFonts, type CardFormat, type PhotoCrop } from './draw'
import { COLLAGE_MAX, layouts, type LayoutId } from './layouts'
import { templates, type CardContext, type TemplateId } from './templates'
import { hashSeed, makeVariation, newSeed } from './variation'

export { CENTERED, COLLAGE_MAX, FORMATS, canvasToBlob, layouts, newSeed, templates }
export type { CardContext, CardFormat, LayoutId, PhotoCrop, TemplateId }
export const CARD_W = W

/** Templates that make sense for this animal right now (e.g. "Procura-se" only when missing). */
export function availableTemplates(ctx: Pick<CardContext, 'animal' | 'requests'>) {
  return templates.filter((t) => t.appliesTo(ctx))
}

/** Each animal/template has a stable default look until someone asks for another version. */
export function defaultSeed(animalId: string, templateId: TemplateId): number {
  return hashSeed(`${animalId}:${templateId}`)
}

export interface RenderOptions {
  /** Variation; absent = the animal's default look for this template. */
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
  templateId: TemplateId,
  layoutId: LayoutId,
  ctx: CardContext,
  { seed, photoCrop = CENTERED, photoId, collageIds, format = 'feed' }: RenderOptions = {},
) {
  const template = templates.find((t) => t.id === templateId)
  const layout = layouts.find((l) => l.id === layoutId)
  if (!template || !layout) throw new Error(`Unknown card ${templateId}/${layoutId}`)
  const [built] = await Promise.all([template.build(ctx), ensureFonts()])
  const { photos, cover } = ctx.animal
  const chosen = photos.find((p) => p.id === photoId) ?? cover ?? photos[0]
  const content = {
    ...built,
    photoUrl: chosen?.url ?? built.photoUrl,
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
    `Peludinhos | Causa Animal · ${ctx.settings.instagram}`,
    makeVariation(seed ?? defaultSeed(ctx.animal.id, templateId), ctx.animal.species),
    f,
  )
  g.restore()
}
