import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/services/api'
import type { Settings } from '@/types/models'

export const useSettingsStore = defineStore('settings', () => {
  const settings = ref<Settings | null>(null)
  let loading: Promise<void> | null = null

  function ensure() {
    loading ??= api.getSettings().then((s) => {
      settings.value = s
    })
    return loading
  }

  async function save(patch: Partial<Settings>) {
    settings.value = await api.updateSettings(patch)
  }

  return { settings, ensure, save }
})
