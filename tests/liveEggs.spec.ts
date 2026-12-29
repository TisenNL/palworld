import { describe, expect, it } from 'vitest'

import { filterLiveEggs, liveEggTrackLabel, liveEggTypes } from '@/domain/liveEggs'
import type { LiveEgg } from '@/types/server'

function egg(
  partial: Partial<LiveEgg> & Pick<LiveEgg, 'id' | 'palName' | 'eggId' | 'eggName'>,
): LiveEgg {
  return {
    palId: partial.palId ?? partial.palName,
    alpha: false,
    distanceMeters: 10,
    gameX: 0,
    gameY: 0,
    gameZ: 0,
    mapZone: 'palpagos',
    loaded: true,
    ...partial,
  }
}

describe('live eggs', () => {
  const eggs = [
    egg({
      id: 'near',
      palId: 'LavaGirl',
      palName: 'Flambelle',
      eggId: 'PalEgg_Fire_01',
      eggName: 'Scorching Egg',
    }),
    egg({
      id: 'alpha',
      palId: 'Boar',
      palName: 'Rushoar Alpha',
      eggId: 'PalEgg_Earth_03',
      eggName: 'Large Rocky Egg',
      alpha: true,
    }),
  ]

  it('filters by pal name, egg type, and alpha', () => {
    expect(
      filterLiveEggs(eggs, { query: 'flam', eggId: '', alphaOnly: false }).map((item) => item.id),
    ).toEqual(['near'])
    expect(
      filterLiveEggs(eggs, { query: '', eggId: 'PalEgg_Earth_03', alphaOnly: false }).map(
        (item) => item.id,
      ),
    ).toEqual(['alpha'])
    expect(
      filterLiveEggs(eggs, { query: '', eggId: '', alphaOnly: true }).map((item) => item.id),
    ).toEqual(['alpha'])
  })

  it('lists egg types and builds the arrow label', () => {
    expect(liveEggTypes(eggs)).toEqual([
      { id: 'PalEgg_Earth_03', name: 'Large Rocky Egg' },
      { id: 'PalEgg_Fire_01', name: 'Scorching Egg' },
    ])
    expect(liveEggTrackLabel(eggs[0]!)).toBe('Flambelle · Scorching Egg')
  })
})
