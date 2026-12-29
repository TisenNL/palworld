import { describe, expect, it } from 'vitest'

import {
  filterLiveEggs,
  liveEggIconUrl,
  liveEggTrackLabel,
  liveEggTypes,
  livePalIconUrl,
} from '@/domain/liveEggs'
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

  it('maps egg families and pals to their inventory icons', () => {
    expect(liveEggIconUrl('PalEgg_Fire_03')).toContain('T_itemicon_Material_PalEgg_Fire_01.webp')
    expect(liveEggIconUrl('PalEgg_Normal_05')).toContain('T_itemicon_Material_PalEgg.webp')
    expect(liveEggIconUrl('PalEgg_MutationPal')).toContain(
      'T_itemicon_Material_PalEgg_MutationPal.webp',
    )
    expect(liveEggIconUrl('PalEgg_SpecialMutationPal_02')).toContain(
      'T_itemicon_Material_PalEgg_SpecialMutationPal.webp',
    )
    expect(liveEggIconUrl('PalEgg_WorldTreeDragon_01')).toContain(
      'T_itemicon_Material_PalEgg_WorldTreeDragon_01.webp',
    )
    expect(livePalIconUrl('LavaGirl')).toContain('T_LavaGirl_icon_normal.webp')
    expect(livePalIconUrl('BOSS_Boar')).toContain('T_Boar_icon_normal.webp')
    expect(livePalIconUrl('YakushimaMonster002')).toContain(
      'Yakushima/T_YakushimaMonster002_icon_normal.webp',
    )
    expect(livePalIconUrl('LavaGirl', 'https://cdn.paldb.cc/custom.webp')).toBe(
      'https://cdn.paldb.cc/custom.webp',
    )
    expect(livePalIconUrl('')).toBe('')
  })
})
