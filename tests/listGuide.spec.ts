import { describe, expect, it } from 'vitest'

import {
  indexListGuideMarkers,
  listGuideCandidates,
  listGuideDistanceMeters,
  listGuideGamePoint,
  listGuideMarkerZ,
  nearestListTarget,
} from '@/domain/listGuide'
import { toGamePoint } from '@/domain/opggCoordinates'
import type { ListEntry } from '@/types/data'

function entry(uid: string, x: number, y: number, extra: Partial<ListEntry> = {}): ListEntry {
  return {
    id: uid,
    uid,
    x,
    y,
    storage: 'effigies',
    layerId: 'effigy-relaxaurus',
    layerLabel: 'Relaxaurus Effigy',
    color: '#6ee7b7',
    type: 'Relaxaurus',
    ...extra,
  }
}

describe('list guide', () => {
  it('keeps the current Lists filter and skips collected items', () => {
    const items = [
      entry('effigies:near', -10, 20),
      entry('effigies:done', -11, 21),
      entry('journals:other', -12, 22, {
        storage: 'journals',
        layerId: 'journals',
        layerLabel: 'Journals',
        type: undefined,
        name: 'Castaway',
      }),
    ]
    const visible = listGuideCandidates(
      items,
      [
        { id: 'effigy-relaxaurus', group: 'effigies' },
        { id: 'journals', group: 'notes' },
      ],
      { group: 'effigies', layerId: 'effigy-relaxaurus', query: '' },
      (_storage, id) => id === 'effigies:done',
    )
    expect(visible.map((item) => item.uid)).toEqual(['effigies:near'])
  })

  it('picks the nearest remaining item in game coordinates', () => {
    const near = entry('effigies:near', -632, 225)
    const far = entry('effigies:far', -100, 400)
    const player = toGamePoint(near.x, near.y)
    expect(nearestListTarget([far, near], player.gameX, player.gameY)?.uid).toBe(near.uid)
    expect(listGuideDistanceMeters(near, player.gameX, player.gameY)).toBe(0)
    expect(listGuideGamePoint(near)).toEqual({
      gameX: player.gameX,
      gameY: player.gameY,
      gameZ: null,
    })
  })

  it('uses the map marker height so the arrow can show up or down', () => {
    const item = entry('effigies:near', -632, 225)
    const index = indexListGuideMarkers([
      { ingameX: -632, ingameY: 225, gameZ: 1200, type: 'RegionName' },
      { ingameX: -632, ingameY: 225, gameZ: -1800, type: 'LifmunkEffigy' },
    ])
    expect(listGuideMarkerZ(item, index)).toBe(-1800)
    expect(listGuideGamePoint(item, listGuideMarkerZ(item, index)).gameZ).toBe(-1800)
  })
})
