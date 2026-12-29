import { describe, expect, it } from 'vitest'

import { isTravelMarkerType, travelCoordKey } from '@/domain/travelUnlock'

describe('travel unlock', () => {
  it('treats fast travel and watchtowers as travel markers', () => {
    expect(isTravelMarkerType('FastTravels')).toBe(true)
    expect(isTravelMarkerType('WatchTower')).toBe(true)
    expect(isTravelMarkerType('Dungeon')).toBe(false)
    expect(travelCoordKey(-10, 20)).toBe('-10,20')
  })
})
