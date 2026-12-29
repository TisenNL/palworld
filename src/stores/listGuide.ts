import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'

import {
  indexListGuideMarkers,
  listGuideCandidates,
  listGuideDistanceMeters,
  listGuideGamePoint,
  listGuideLabel,
  listGuideMarkerZ,
  nearestListTarget,
  type ListGuideMarker,
} from '@/domain/listGuide'
import { api } from '@/services/api'
import type { ListEntry } from '@/types/data'
import { markersSchema } from '@/types/opggMarker'
import { useChecklistStore } from './checklist'
import { useOpggMapStore } from './opggMap'
import { usePreferencesStore } from './preferences'
import { useServerHudStore } from './serverHud'

const SAVE_POLL_MS = 2_000

export const useListGuideStore = defineStore('listGuide', () => {
  const active = ref(false)
  const targetUid = ref('')
  const message = ref('')
  const scope = ref({ group: '', layerId: '', query: '' })
  let generation = 0
  let syncing = false
  let pending = false
  let arrowArmed = false
  let aiming = false
  let saveTimer: number | undefined
  let savePolling = false
  let markerIndex: Map<string, ListGuideMarker[]> | null = null
  let markerLoad: Promise<void> | null = null

  const target = computed(() => {
    const checklist = useChecklistStore()
    return checklist.entries.find((item) => item.uid === targetUid.value) ?? null
  })

  function setScope(next: { group: string; layerId: string; query: string }): void {
    scope.value = next
  }

  function stopSavePolling(): void {
    savePolling = false
    window.clearTimeout(saveTimer)
    saveTimer = undefined
  }

  async function pollSave(): Promise<void> {
    if (!savePolling) return
    const preferences = usePreferencesStore()
    const checklist = useChecklistStore()
    try {
      if (preferences.values.listReadSave && checklist.initialized) {
        const state = await api.getCollectedLists()
        if (savePolling && preferences.values.listReadSave && state.status === 'ready') {
          checklist.applySaveChecks(state.checks)
        }
      }
    } catch {
      // O save volta a ser lido no próximo ciclo
    } finally {
      if (savePolling) saveTimer = window.setTimeout(() => void pollSave(), SAVE_POLL_MS)
    }
  }

  function startSavePolling(): void {
    if (savePolling) return
    savePolling = true
    void pollSave()
  }

  async function ensureMarkerIndex(): Promise<void> {
    if (markerIndex) return
    if (!markerLoad) {
      markerLoad = (async () => {
        try {
          const mapStore = useOpggMapStore()
          if (mapStore.activeZone === 'palpagos' && mapStore.rawMarkers.length > 0) {
            markerIndex = indexListGuideMarkers(mapStore.rawMarkers)
            return
          }
          const response = await fetch('/opgg-markers-palpagos.json')
          if (!response.ok) throw new Error('markers')
          const json: unknown = await response.json()
          const markers = import.meta.env.DEV ? markersSchema.parse(json) : (json as ListGuideMarker[])
          markerIndex = indexListGuideMarkers(markers)
        } catch {
          markerIndex = new Map()
        }
      })()
    }
    await markerLoad
  }

  async function aim(item: ListEntry, token: number): Promise<void> {
    const server = useServerHudStore()
    await ensureMarkerIndex()
    const point = listGuideGamePoint(item, markerIndex ? listGuideMarkerZ(item, markerIndex) : null)
    arrowArmed = false
    aiming = true
    try {
      await server.startDirectionArrow(
        {
          gameX: point.gameX,
          gameY: point.gameY,
          gameZ: point.gameZ,
          label: listGuideLabel(item).slice(0, 60),
        },
        false,
      )
      if (token !== generation || !active.value) {
        await server.stopDirectionArrow().catch(() => undefined)
        return
      }
      arrowArmed = true
    } finally {
      aiming = false
    }
  }

  async function syncOnce(token: number): Promise<void> {
    const checklist = useChecklistStore()
    const server = useServerHudStore()
    if (!checklist.initialized) {
      message.value = 'Loading lists…'
      return
    }
    if (!server.online) {
      message.value = 'Start the local helper to use the direction arrow'
      return
    }
    const positionState = server.playerPosition
    if (
      !server.playerPositionTracking ||
      positionState?.status !== 'ready' ||
      !positionState.position
    ) {
      message.value = 'Waiting for live player position'
      return
    }
    if (positionState.position.mapZone !== 'palpagos') {
      message.value = 'Return to Palpagos Islands'
      if (server.directionArrow?.active) await server.stopDirectionArrow().catch(() => undefined)
      return
    }

    const remaining = listGuideCandidates(
      checklist.entries,
      checklist.layers,
      scope.value,
      (storage, id) => checklist.isDone(storage, id),
    )
    const current = remaining.find((item) => item.uid === targetUid.value) ?? null
    const next =
      current ??
      nearestListTarget(remaining, positionState.position.gameX, positionState.position.gameY)
    if (!next) {
      targetUid.value = ''
      message.value = 'No remaining items in the current list'
      active.value = false
      stopSavePolling()
      server.releasePlayerPositionPollingIfIdle(false)
      if (server.directionArrow?.active) await server.stopDirectionArrow().catch(() => undefined)
      return
    }

    const meters = Math.round(
      listGuideDistanceMeters(next, positionState.position.gameX, positionState.position.gameY),
    )
    const label = listGuideLabel(next)
    if (
      next.uid !== targetUid.value ||
      (!aiming && (!arrowArmed || !server.directionArrow?.active))
    ) {
      targetUid.value = next.uid
      message.value = `Guiding to ${label}`
      try {
        await aim(next, token)
      } catch {
        if (token === generation && active.value) {
          message.value = server.error || 'The local helper did not start the direction arrow'
        }
        return
      }
    }
    if (token === generation && active.value && targetUid.value === next.uid) {
      message.value = `Guiding to ${label} · ${meters} m`
    }
  }

  async function sync(): Promise<void> {
    if (!active.value) return
    if (syncing) {
      pending = true
      return
    }
    syncing = true
    const token = generation
    try {
      do {
        pending = false
        await syncOnce(token)
      } while (pending && active.value && token === generation)
    } finally {
      syncing = false
    }
  }

  async function start(): Promise<void> {
    const server = useServerHudStore()
    generation += 1
    active.value = true
    targetUid.value = ''
    arrowArmed = false
    aiming = false
    message.value = 'Finding the nearest item…'
    if (!server.playerPositionTracking) server.setPlayerPositionTracking(true)
    server.startPlayerPositionPolling()
    startSavePolling()
    await ensureMarkerIndex()
    await sync()
  }

  async function stop(stopArrow = true): Promise<void> {
    generation += 1
    active.value = false
    targetUid.value = ''
    arrowArmed = false
    aiming = false
    pending = false
    stopSavePolling()
    message.value = ''
    const server = useServerHudStore()
    server.releasePlayerPositionPollingIfIdle(false)
    if (!stopArrow) return
    if (server.directionArrow?.active) {
      await server.stopDirectionArrow().catch(() => undefined)
    }
  }

  watch(
    () => {
      const checklist = useChecklistStore()
      const server = useServerHudStore()
      const preferences = usePreferencesStore()
      return [
        active.value,
        scope.value.group,
        scope.value.layerId,
        scope.value.query,
        checklist.initialized,
        preferences.values.listReadSave,
        server.online,
        server.playerPositionTracking,
        server.playerPosition?.status,
        server.playerPosition?.position?.gameX,
        server.playerPosition?.position?.gameY,
        server.playerPosition?.position?.mapZone,
        server.directionArrow?.active,
        server.directionArrow?.status,
      ] as const
    },
    () => {
      const server = useServerHudStore()
      if (
        active.value &&
        arrowArmed &&
        !aiming &&
        server.directionArrow &&
        !server.directionArrow.active &&
        server.directionArrow.status === 'idle'
      ) {
        void stop(false)
        return
      }
      if (active.value) void sync()
    },
  )

  watch(
    () => useChecklistStore().checked,
    () => {
      if (active.value) void sync()
    },
    { deep: true },
  )

  return {
    active,
    targetUid,
    target,
    message,
    scope,
    setScope,
    start,
    stop,
    sync,
  }
})
