import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { ApiError, api } from '@/services/api'
import type { HatcheryCollectState } from '@/types/server'

function describeError(cause: unknown): string {
  if (cause instanceof ApiError) {
    try {
      const parsed = JSON.parse(cause.message) as { error?: unknown }
      if (typeof parsed.error === 'string' && parsed.error) return parsed.error
    } catch {
      /* non-JSON body */
    }
    return cause.message
  }
  return 'Helper offline — start the Python helper (start.bat)'
}

export const useHatcheryCollectStore = defineStore('hatcheryCollect', () => {
  const state = ref<HatcheryCollectState | null>(null)
  const error = ref('')
  let timer: number | undefined
  let polling = false

  const running = computed(() => state.value?.active === true)
  const paused = computed(() => state.value?.status === 'paused')

  function schedule(): void {
    window.clearTimeout(timer)
    timer = undefined
    if (running.value) timer = window.setTimeout(() => void poll(), 400)
  }

  async function poll(): Promise<void> {
    if (polling) return
    polling = true
    try {
      state.value = await api.getHatcheryCollectState()
      if (state.value.status !== 'error' || running.value) error.value = ''
    } catch (cause) {
      error.value = describeError(cause)
    } finally {
      polling = false
      if (state.value?.active) schedule()
    }
  }

  async function toggle(): Promise<void> {
    error.value = ''
    try {
      if (running.value) await api.stopHatcheryCollect()
      else await api.startHatcheryCollect()
    } catch (cause) {
      error.value = describeError(cause)
    }
    await poll()
    schedule()
  }

  function stopPolling(): void {
    window.clearTimeout(timer)
    timer = undefined
  }

  return { state, error, running, paused, poll, toggle, stopPolling }
})
