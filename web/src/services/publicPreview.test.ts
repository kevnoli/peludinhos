import { expect, test, vi } from 'vite-plus/test'
import { publicPreview } from './publicPreview'

test('only the last successful visit is available for one minute', () => {
  const clock = vi.spyOn(performance, 'now').mockReturnValue(0)
  try {
    const preview = publicPreview<number>()
    expect(preview.read()).toBeNull()
    preview.save(1)
    preview.save(2)
    clock.mockReturnValue(59_999)
    expect(preview.read()).toBe(2)
    clock.mockReturnValue(60_000)
    expect(preview.read()).toBeNull()
    preview.save(3)
    preview.clear()
    expect(preview.read()).toBeNull()
  } finally {
    clock.mockRestore()
  }
})
