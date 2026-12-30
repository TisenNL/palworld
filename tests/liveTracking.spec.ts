import { describe, expect, it } from 'vitest'

import { filterLiveObjects, filterLivePals, uniquePalOptions } from '@/domain/liveTracking'
import type { LivePal, LiveTrackObject } from '@/types/server'

function pal(partial: Partial<LivePal> & Pick<LivePal, 'id' | 'name' | 'palId'>): LivePal {
  return {
    alpha: false,
    lucky: false,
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
        distanceMeters: 8,
        gameX: 0,
        gameY: 0,
        gameZ: 0,
        mapZone: 'palpagos',
      },
    ]
    expect(filterLiveObjects(items, 'log')).toHaveLength(1)
    expect(filterLiveObjects(items, 'ore')).toHaveLength(0)
  })
})
