import { describe, expect, it } from 'vitest'
import palpagos from '../public/opgg-markers-palpagos.json'
import worldtree from '../public/opgg-markers-worldtree.json'
import type { Marker } from '../src/types/opggMarker'
import { markerDisplayName } from '../src/types/opggMarker'

const markers = [...(palpagos as Marker[]), ...(worldtree as Marker[])]
const byInternalName = (name: string) => markers.find((marker) => marker.extra?.name === name)!

describe('marker display names', () => {
  it('shows the in-game name instead of the internal id', () => {
    expect(markerDisplayName(byInternalName('FTPoint1'))).toBe('Mount Obsidian - Midpoint')
    expect(markerDisplayName(byInternalName('WatchTower_3'))).toBe('Crescent Moon Shore Watchtower')
    expect(markerDisplayName(byInternalName('BOSS_Horus_Water'))).toBe('Lv.66 Faleris Aqua')
    expect(markerDisplayName(byInternalName('NAME_RandomDungeon_grass01'))).toBe('Hillside Cavern')
  })

  it.each(['FastTravels', 'WatchTower', 'FieldBoss', 'Bounty', 'Note', 'Predator'])(
    'has an official name for every %s marker',
    (type) => {
      const group = markers.filter((marker) => marker.type === type)
      expect(group.length).toBeGreaterThan(0)
      expect(group.filter((marker) => !marker.extra?.displayName)).toEqual([])
    },
  )

  it('never shows an internal id outside quests', () => {
    const technical = markers
      .filter((marker) => marker.type !== 'Quest')
      .map((marker) => markerDisplayName(marker))
      .filter((name) => /_|[<>]|&\w+;|^FTPoint/.test(name))
    expect(technical).toEqual([])
  })
})
