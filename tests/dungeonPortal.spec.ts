import { describe, expect, it } from 'vitest'

import { isDungeonPortalMarker } from '@/domain/dungeonPortal'

describe('dungeon portals', () => {
  it('treats only rotating dungeon entrances as portals', () => {
    expect(isDungeonPortalMarker({ type: 'Dungeon', subtype: 'portal' })).toBe(true)
    expect(isDungeonPortalMarker({ type: 'Dungeon', subtype: 'fixed' })).toBe(false)
    expect(isDungeonPortalMarker({ type: 'FastTravels', subtype: 'portal' })).toBe(false)
  })
})
