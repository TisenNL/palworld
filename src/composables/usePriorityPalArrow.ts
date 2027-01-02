import { onScopeDispose, watch } from 'vue'

import { liveTrackLabel, priorityLiveTarget } from '@/domain/liveTracking'
import { api } from '@/services/api'
import { useServerHudStore } from '@/stores/serverHud'

export function usePriorityPalArrow(): void {
  const server = useServerHudStore()
  let autoId = ''
  let aiming = false
  let presentLoop = false
  let presentTimer: number | undefined

  function stopPresentPolling(): void {
    presentLoop = false
    window.clearTimeout(presentTimer)
    presentTimer = undefined
  }

  async function pollPresent(): Promise<void> {
    if (!presentLoop || !autoId) return
    const id = autoId
    try {
      const result = await api.getLiveTrackingPresent(id)
      if (!presentLoop || autoId !== id) return
      if (result.ok && !result.present) {
        server.forgetLiveTrackId(id)
        await sync()
      }
    } catch {
      // Keep the current target until the next full reading.
    }
    if (presentLoop) presentTimer = window.setTimeout(() => void pollPresent(), 250)
  }

  function startPresentPolling(): void {
    if (presentLoop) return
    presentLoop = true
    void pollPresent()
  }

  async function sync(): Promise<void> {
    if (aiming || !server.online) return
    const target = priorityLiveTarget(server.liveTracking?.pals ?? [])
    if (!target) {
      stopPresentPolling()
      if (!autoId) return
      autoId = ''
      await server.stopDirectionArrow().catch(() => undefined)
      return
    }
    const moved =
      autoId === target.id &&
      server.directionArrow?.active === true &&
      (server.directionArrow.target?.gameX !== target.gameX ||
        server.directionArrow.target?.gameY !== target.gameY ||
        server.directionArrow.target?.gameZ !== target.gameZ)
    if (autoId === target.id && server.directionArrow?.active && !moved) {
      startPresentPolling()
      return
    }
    aiming = true
    try {
      await server.startDirectionArrow(
        {
          gameX: target.gameX,
          gameY: target.gameY,
          gameZ: target.gameZ,
          label: liveTrackLabel(target),
        },
        false,
      )
      autoId = target.id
      startPresentPolling()
    } catch {
      autoId = ''
      stopPresentPolling()
    } finally {
      aiming = false
    }
  }

  watch(
    () => [server.online, server.liveTracking?.pals] as const,
    () => {
      void sync()
    },
  )

  onScopeDispose(() => {
    stopPresentPolling()
  })
}
