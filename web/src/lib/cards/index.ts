import { H, W, canvasToBlob, ensureFonts } from './draw'
import { layouts, type LayoutId } from './layouts'
import { templates, type CardContext, type TemplateId } from './templates'
import { hashSeed, makeVariation, newSeed } from './variation'

export { canvasToBlob, layouts, newSeed, templates }
export type { CardContext, LayoutId, TemplateId }
export const CARD_W = W
export const CARD_H = H

/** Templates that make sense for this dog right now (e.g. "Procura-se" only when missing). */
export function availableTemplates(ctx: Pick<CardContext, 'dog' | 'requests'>) {
  return templates.filter((t) => t.appliesTo(ctx))
}

/** Each dog/template has a stable default look until someone asks for another version. */
export function defaultSeed(dogId: string, templateId: TemplateId): number {
  return hashSeed(`${dogId}:${templateId}`)
}

export async function renderCard(
  canvas: HTMLCanvasElement,
  templateId: TemplateId,
  layoutId: LayoutId,
  ctx: CardContext,
  seed: number = defaultSeed(ctx.dog.id, templateId),
) {
  const template = templates.find((t) => t.id === templateId)
  const layout = layouts.find((l) => l.id === layoutId)
  if (!template || !layout) throw new Error(`Unknown card ${templateId}/${layoutId}`)
  const [content] = await Promise.all([template.build(ctx), ensureFonts()])
  canvas.width = W
  canvas.height = H
  const g = canvas.getContext('2d')!
  g.save()
  await layout.draw(g, content, `Peludinhos | Causa Animal · ${ctx.settings.instagram}`, makeVariation(seed))
  g.restore()
}
