import { describe, expect, it } from 'vitest'

import {
  filterLiveObjects,
  filterLivePals,
  liveItemIconUrl,
  liveTreasureMark,
  priorityLiveTarget,
  uniquePalOptions,
} from '@/domain/liveTracking'
import type { LivePal, LiveTrackObject } from '@/types/server'

function pal(partial: Partial<LivePal> & Pick<LivePal, 'id' | 'name' | 'palId'>): LivePal {
  return {
    alpha: false,
    lucky: false,
    wild: true,
    predator: false,
    gender: 'male',
    level: 10,
    rank: 1,
    hpIv: 40,
    attackIv: 50,
    defenseIv: 60,
    averageIv: 50,
    elements: ['Fire'],
    passives: [{ id: 'Nocturnal', name: 'Nocturnal' }],
    skills: [{ id: '42', name: 'Fire Ball' }],
    distanceMeters: 20,
    gameX: 0,
    gameY: 0,
    gameZ: 0,
    mapZone: 'palpagos',
    ...partial,
  }
}

describe('live tracking filters', () => {
  const pals = [
    pal({ id: 'a', name: 'Foxparks', palId: 'Kitsunebi', averageIv: 40, distanceMeters: 30 }),
    pal({
      id: 'b',
      name: 'Blazamut',
      palId: 'KingBahamut',
      averageIv: 80,
      distanceMeters: 12,
      passives: [{ id: 'PAL_CorporateSlave', name: 'Corporate Slave' }],
    }),
  ]

  it('filters pals by search, iv and passive', () => {
    expect(
      filterLivePals(pals, {
        query: 'blaz',
        element: '',
        minIv: 0,
        maxIv: 100,
        passive: '',
        skill: '',
        sort: 'distance',
      }).map((item) => item.id),
    ).toEqual(['b'])
    expect(
      filterLivePals(pals, {
        query: '',
        element: 'Fire',
        minIv: 70,
        maxIv: 100,
        passive: 'PAL_CorporateSlave',
        skill: '',
        sort: 'iv',
      }).map((item) => item.id),
    ).toEqual(['b'])
  })

  it('lists unique passives and filters world objects', () => {
    expect(uniquePalOptions(pals, 'passives').map((item) => item.id)).toEqual([
      'PAL_CorporateSlave',
      'Nocturnal',
    ])
    const items: LiveTrackObject[] = [
      {
        id: '1',
        category: 'gatherables',
        className: 'BP_MapObject_PickupItem_Log_C',
        name: 'Log',
        palId: '',
        alpha: false,
        contents: [{ id: 'Money', name: 'Gold Coin', count: 12 }],
        distanceMeters: 8,
        gameX: 0,
        gameY: 0,
        gameZ: 0,
        mapZone: 'palpagos',
      },
    ]
    expect(filterLiveObjects(items, 'log')).toHaveLength(1)
    expect(filterLiveObjects(items, 'gold')).toHaveLength(1)
    expect(filterLiveObjects(items, 'ore')).toHaveLength(0)
  })

  it('maps treasure contents and target marks to icons', () => {
    expect(liveItemIconUrl('Money')).toContain('T_itemicon_Material_Money.webp')
    expect(liveItemIconUrl('PalSphere')).toContain('T_itemicon_PalSphere.webp')
    expect(liveItemIconUrl('FishingBait')).toContain('T_itemicon_Consume_FishingBait_1.webp')
    expect(liveItemIconUrl('Blueprint_FurHelmet')).toContain('T_itemicon_Material_Blueprint.webp')
    expect(liveTreasureMark('Treasure Chest')).toBe('T')
    expect(liveTreasureMark('Junk Pile')).toBe('J')
    expect(liveTreasureMark('Salvage Site')).toBe('S')
  })

  it('aims lucky first, then Predator or Mimog', () => {
    const mimog = pal({ id: 'm', name: 'Mimog', palId: 'MimicDog', distanceMeters: 8 })
    const predator = pal({
      id: 'p',
      name: 'Blazamut',
      palId: 'KingBahamut',
      predator: true,
      distanceMeters: 6,
    })
    const luckyFar = pal({
      id: 'l',
      name: 'Lamball',
      palId: 'SheepBall',
      lucky: true,
      distanceMeters: 40,
    })
    const luckyNear = pal({
      id: 'n',
      name: 'Cattiva',
      palId: 'PinkCat',
      lucky: true,
      distanceMeters: 12,
    })
    expect(priorityLiveTarget([mimog, predator, luckyFar, luckyNear])?.id).toBe('n')
    expect(priorityLiveTarget([mimog, predator])?.id).toBe('p')
    expect(priorityLiveTarget([mimog])?.id).toBe('m')
    expect(priorityLiveTarget([predator])?.id).toBe('p')
    expect(
      priorityLiveTarget([
        pal({ id: 'base-lucky', name: 'Lamball', palId: 'SheepBall', lucky: true, wild: false }),
        pal({ id: 'base-mimog', name: 'Mimog', palId: 'MimicDog', wild: false }),
        pal({
          id: 'base-predator',
          name: 'Blazamut',
          palId: 'KingBahamut',
          predator: true,
          wild: false,
        }),
      ]),
    ).toBeNull()
    expect(priorityLiveTarget([pal({ id: 'x', name: 'Foxparks', palId: 'Kitsunebi' })])).toBeNull()
  })
})
