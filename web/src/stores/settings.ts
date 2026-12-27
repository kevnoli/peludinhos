import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '@/services/api'
import type { Settings } from '@/types/models'

export const useSettingsStore = defineStore('settings', () => {
  const settings = ref<Settings | null>(null)
  let loading: Promise<void> | null = null

  function ensure(refresh = false) {
    if (refresh && settings.value) {
      settings.value = null
      loading = null
    }
    loading ??= api
      .getSettings()
      .then((s) => {
        settings.value = s
      })
      .catch(() => {
        loading = null // offline: try again on the next page
      })
    return loading
  }

  async function save(next: Settings) {
    settings.value = await api.updateSettings(next)
  }

  return { settings, ensure, save }
})
