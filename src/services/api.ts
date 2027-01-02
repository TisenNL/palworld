import type { ZodType } from 'zod'
import { z } from 'zod'

import {
  breedDataSchema,
  gameDataSchema,
  mapIconsSchema,
  wtDataSchema,
  type BreedData,
  type GameData,
  type MapIconsData,
  type WtData,
} from '@/types/data'
import { progressSchema, type ProgressPayload } from '@/types/progress'
import {
  arenaLoopStateSchema,
  autoLoopStateSchema,
  hatcheryCollectStateSchema,
  collectedEffigiesSchema,
  collectedListsSchema,
  basePalsStateSchema,
  ownedPalsStateSchema,
  dungeonPortalsSchema,
  directionArrowStateSchema,
  liveEggsStateSchema,
  liveTrackingPresentSchema,
  liveTrackingStateSchema,
  gameMarkerStateSchema,
  healthSchema,
  mouseLoopStateSchema,
  ocrStateSchema,
  playerPositionStateSchema,
  type ArenaLoopState,
  type AutoLoopState,
  type HatcheryCollectState,
  type CollectedEffigiesState,
  type CollectedListsState,
  type BasePalsState,
  type OwnedPalsState,
  type DungeonPortalsState,
  type DirectionArrowState,
  type DirectionTarget,
  type LiveEggsState,
  type LiveTrackingPresent,
  type LiveTrackingState,
  type GameMarkerState,
  type HealthState,
  type MouseLoopState,
  type OcrState,
  type PlayerPositionState,
} from '@/types/server'

const configuredBase = String(import.meta.env.VITE_HELPER_URL ?? '').replace(/\/$/, '')
export const apiBase = configuredBase || ''

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    readonly responseBody?: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request(
  path: string,
  init: RequestInit = {},
  timeoutMs = 10_000,
): Promise<Response> {
  const timeout = AbortSignal.timeout(timeoutMs)
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  const response = await fetch(`${apiBase}${path}`, { ...init, signal })
  if (!response.ok) {
    const detail = await response.text().catch(() => '')
    throw new ApiError(
      detail || `HTTP request failed with status ${response.status}`,
      response.status,
      detail,
    )
  }
  return response
}

async function json<T>(path: string, schema: ZodType<T>, init?: RequestInit): Promise<T> {
  const response = await request(path, init)
  return schema.parse(await response.json())
}

export const api = {
  getData: (): Promise<GameData> => json('/data.json', gameDataSchema, { cache: 'no-store' }),
  getWtData: (): Promise<WtData> => json('/wt-data.json', wtDataSchema, { cache: 'no-store' }),
  getBreedData: (): Promise<BreedData> => json('/breed.json', breedDataSchema),
  getMapIcons: (): Promise<MapIconsData> => json('/map_icons.json', mapIconsSchema),
  getProgress: (): Promise<ProgressPayload> =>
    json('/progress', progressSchema, { cache: 'no-store' }),
  saveProgress: async (
    payload: ProgressPayload,
    baseRevision: number,
  ): Promise<{ status: 'saved' | 'conflict'; progress: ProgressPayload }> => {
    const init: RequestInit = {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ progress: payload, baseRevision }),
    }
    try {
      const response = await request('/progress', init)
      const result = z.object({ progress: progressSchema }).parse(await response.json())
      return { status: 'saved', progress: result.progress }
    } catch (cause) {
      if (!(cause instanceof ApiError) || cause.status !== 409 || !cause.responseBody) throw cause
      const result = z.object({ progress: progressSchema }).parse(JSON.parse(cause.responseBody))
      return { status: 'conflict', progress: result.progress }
    }
  },
  health: (): Promise<HealthState> => json('/health', healthSchema, { cache: 'no-store' }),
  setHud: async (x: number, y: number, label: string): Promise<void> => {
    await request('/set', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ x, y, label }),
    })
  },
  clearHud: async (): Promise<void> => {
    await request('/clear', { method: 'POST' })
  },
  startOcr: async (): Promise<void> => {
    await request('/ocr-select', { method: 'POST' })
  },
  getOcrState: (): Promise<OcrState> => json('/ocr-state', ocrStateSchema, { cache: 'no-store' }),
  startGameMarker: async (x: number, y: number, dryRun = false): Promise<void> => {
    await request('/game-marker/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ x, y, dryRun }),
    })
  },
  getGameMarkerState: (): Promise<GameMarkerState> =>
    json('/game-marker/state', gameMarkerStateSchema, { cache: 'no-store' }),
  getPlayerPositionState: (): Promise<PlayerPositionState> =>
    json('/player-position/state', playerPositionStateSchema, { cache: 'no-store' }),
  getLiveEggsState: async (): Promise<LiveEggsState> => {
    const response = await request('/live-eggs/state', { cache: 'no-store' }, 20_000)
    return liveEggsStateSchema.parse(await response.json())
  },
  getLiveTrackingState: async (): Promise<LiveTrackingState> => {
    const response = await request('/live-tracking/state', { cache: 'no-store' }, 20_000)
    return liveTrackingStateSchema.parse(await response.json())
  },
  getLiveTrackingPresent: async (id: string, className = ''): Promise<LiveTrackingPresent> => {
    const params = new URLSearchParams({ id })
    if (className) params.set('className', className)
    const response = await request(`/live-tracking/present?${params}`, { cache: 'no-store' }, 8_000)
    return liveTrackingPresentSchema.parse(await response.json())
  },
  getCollectedEffigies: (): Promise<CollectedEffigiesState> =>
    json('/save-progress/effigies', collectedEffigiesSchema, { cache: 'no-store' }),
  getCollectedLists: (): Promise<CollectedListsState> =>
    json('/save-progress/lists', collectedListsSchema, { cache: 'no-store' }),
  getDungeonPortals: (): Promise<DungeonPortalsState> =>
    json('/save-progress/dungeons', dungeonPortalsSchema, { cache: 'no-store' }),
  getBasePals: (): Promise<BasePalsState> =>
    json('/save-progress/bases', basePalsStateSchema, { cache: 'no-store' }),
  getOwnedPals: (): Promise<OwnedPalsState> =>
    json('/save-progress/owned-pals', ownedPalsStateSchema, { cache: 'no-store' }),
  startDirectionArrow: (
    target: DirectionTarget,
    stopOnArrival: boolean,
  ): Promise<DirectionArrowState> =>
    json('/direction-arrow/start', directionArrowStateSchema, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...target, stopOnArrival }),
    }),
  setDirectionArrowStopOnArrival: (stopOnArrival: boolean): Promise<DirectionArrowState> =>
    json('/direction-arrow/options', directionArrowStateSchema, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ stopOnArrival }),
    }),
  stopDirectionArrow: (): Promise<DirectionArrowState> =>
    json('/direction-arrow/stop', directionArrowStateSchema, { method: 'POST' }),
  getDirectionArrowState: (): Promise<DirectionArrowState> =>
    json('/direction-arrow/state', directionArrowStateSchema, { cache: 'no-store' }),
  cancelGameMarker: async (): Promise<void> => {
    await request('/game-marker/cancel', { method: 'POST' })
  },
  startMouseLoop: async (intervalSeconds: number): Promise<void> => {
    await request('/mouse-loop/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ intervalSeconds }),
    })
  },
  stopMouseLoop: async (): Promise<void> => {
    await request('/mouse-loop/stop', { method: 'POST' })
  },
  getMouseLoopState: (): Promise<MouseLoopState> =>
    json('/mouse-loop/state', mouseLoopStateSchema, { cache: 'no-store' }),
  startAutoLoop: async (waits: Record<string, number>): Promise<void> => {
    await request('/autoloop/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(waits),
    })
  },
  stopAutoLoop: async (): Promise<void> => {
    await request('/autoloop/stop', { method: 'POST' })
  },
  calibrateAutoLoop: async (target: string): Promise<void> => {
    await request('/autoloop/calibrate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target }),
    })
  },
  resetAutoLoopPositions: async (): Promise<void> => {
    await request('/autoloop/reset', { method: 'POST' })
  },
  getAutoLoopState: (): Promise<AutoLoopState> =>
    json('/autoloop/status', autoLoopStateSchema, { cache: 'no-store' }),
  startHatcheryCollect: async (): Promise<void> => {
    await request('/hatchery/start', { method: 'POST' })
  },
  stopHatcheryCollect: async (): Promise<void> => {
    await request('/hatchery/stop', { method: 'POST' })
  },
  getHatcheryCollectState: (): Promise<HatcheryCollectState> =>
    json('/hatchery/status', hatcheryCollectStateSchema, { cache: 'no-store' }),
  startArenaLoop: async (config: Record<string, unknown>): Promise<void> => {
    await request('/arena/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    })
  },
  stopArenaLoop: async (): Promise<void> => {
    await request('/arena/stop', { method: 'POST' })
  },
  getArenaLoopState: (): Promise<ArenaLoopState> =>
    json('/arena/status', arenaLoopStateSchema, { cache: 'no-store' }),
  // Static paldb.cc tile pyramid bundled under public/map-tiles — no server/internet dependency.
  mapTileUrl: (z: number, x: number, y: number): string =>
    `/map-tiles/palpagos/z${z}/x${x}y${y}.webp`,
  mapTileUrlWt: (z: number, x: number, y: number): string =>
    `/map-tiles/world-tree/z${z}/x${x}y${y}.webp`,
  mapIconUrl: (source: string): string => `${apiBase}/map-icon?src=${encodeURIComponent(source)}`,
}
