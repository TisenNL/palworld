import { toGamePoint } from '@/domain/opggCoordinates'
import type { ListEntry, MapLayer, StorageKey } from '@/types/data'
import type { Marker } from '@/types/opggMarker'

export type ListGuideMarker = Pick<Marker, 'ingameX' | 'ingameY' | 'gameZ' | 'type'>

const STORAGE_MARKER_TYPES: Partial<Record<StorageKey, readonly string[]>> = {
  alphas: ['FieldBoss', 'Dungeon'],
  bounties: ['Bounty'],
  effigies: ['LifmunkEffigy'],
  dungeons: ['Dungeon', 'CaveEntrance'],
  towers: ['BossTower'],
  journals: ['Note'],
  oilrigs: ['Chestbox'],
  camps: ['EnemyCamp'],
  travel: ['FastTravels', 'WatchTower'],
}

const COLLECTIBLE_MARKER_TYPES: Record<string, readonly string[]> = {
  Chest: ['Chestbox'],
  'Ancient Ruin': ['LootTower'],
  'Fruit Tree': ['SkillFruits'],
  'Beautiful Flower': ['BeautifulFlower'],
  'Kinship Peach': ['Peach'],
  'Pure Quartz Cluster': ['OreQuartzCluster'],
  'Ore Cluster': ['OreMetal'],
  'Coal Cluster': ['OreCoal'],
  'Sulfur Cluster': ['OreSulfur'],
}

export interface ListGuideScope {
  group: string
  layerId: string
  query: string
}

export function listGuideLabel(
  item: Pick<ListEntry, 'name' | 'type' | 'layerLabel' | 'n'>,
): string {
  return item.name ?? `${item.type ?? item.layerLabel}${item.n ? ` #${item.n}` : ''}`
}

export function listGuideCandidates(
  entries: readonly ListEntry[],
  layers: readonly Pick<MapLayer, 'id' | 'group'>[],
  scope: ListGuideScope,
  isDone: (storage: StorageKey, id: string) => boolean,
): ListEntry[] {
  const allowed = scope.group
    ? new Set(layers.filter((layer) => layer.group === scope.group).map((layer) => layer.id))
    : null
  const query = scope.query.trim().toLocaleLowerCase()
  return entries.filter((item) => {
    if (isDone(item.storage, item.id)) return false
    if (allowed && !allowed.has(item.layerId)) return false
    if (scope.layerId && item.layerId !== scope.layerId) return false
    if (
      query &&
      !`${item.name ?? ''} ${item.type ?? ''} ${item.layerLabel} ${item.x} ${item.y} ${item.n ?? ''}`
        .toLocaleLowerCase()
        .includes(query)
    )
      return false
    return true
  })
}

export function indexListGuideMarkers(
  markers: readonly ListGuideMarker[],
): Map<string, ListGuideMarker[]> {
  const index = new Map<string, ListGuideMarker[]>()
  for (const marker of markers) {
    const key = `${marker.ingameX},${marker.ingameY}`
    const bucket = index.get(key)
    if (bucket) bucket.push(marker)
    else index.set(key, [marker])
  }
  return index
}

export function listGuideMarkerZ(
  item: Pick<ListEntry, 'storage' | 'type' | 'x' | 'y'>,
  index: ReadonlyMap<string, readonly ListGuideMarker[]>,
): number | null {
  const hits = index.get(`${item.x},${item.y}`)
  if (!hits?.length) return null
  const preferred =
    item.storage === 'collectibles'
      ? COLLECTIBLE_MARKER_TYPES[item.type ?? '']
      : STORAGE_MARKER_TYPES[item.storage]
  const matched = preferred ? hits.filter((marker) => preferred.includes(marker.type)) : []
  const chosen =
    matched[0] ??
    hits.find((marker) => marker.type !== 'RegionName' && marker.type !== 'Quest') ??
    hits[0]
  return chosen?.gameZ ?? null
}

export function listGuideGamePoint(
  item: Pick<ListEntry, 'x' | 'y' | 'z'>,
  markerZ: number | null = null,
): {
  gameX: number
  gameY: number
  gameZ: number | null
} {
  const point = toGamePoint(item.x, item.y)
  const itemZ = item.z == null || Number.isNaN(item.z) ? null : item.z * 100
  return {
    gameX: point.gameX,
    gameY: point.gameY,
    gameZ: itemZ ?? markerZ,
  }
}

export function listGuideDistanceMeters(
  item: Pick<ListEntry, 'x' | 'y'>,
  playerGameX: number,
  playerGameY: number,
): number {
  const point = toGamePoint(item.x, item.y)
  return Math.hypot(point.gameX - playerGameX, point.gameY - playerGameY) / 100
}

export function nearestListTarget(
  items: readonly ListEntry[],
  playerGameX: number,
  playerGameY: number,
): ListEntry | null {
  let best: ListEntry | null = null
  let bestDistance = Number.POSITIVE_INFINITY
  for (const item of items) {
    const distance = listGuideDistanceMeters(item, playerGameX, playerGameY)
    if (
      distance < bestDistance ||
      (distance === bestDistance && best !== null && item.uid < best.uid)
    ) {
      best = item
      bestDistance = distance
    }
  }
  return best
}
