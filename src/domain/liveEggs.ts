import type { LiveEgg } from '@/types/server'

const ITEM_ICON_BASE =
  'https://cdn.paldb.cc/image/Others/InventoryItemIcon/Texture/T_itemicon_Material_'
const PAL_ICON_BASE = 'https://cdn.paldb.cc/image/Pal/Texture/PalIcon/Normal/'

// Palworld shares one inventory icon across every size and rarity of the same egg family.
const EGG_ICON_FILE: Record<string, string> = {
  Normal: 'PalEgg',
  Fire: 'PalEgg_Fire_01',
  Ice: 'PalEgg_Ice_01',
  Earth: 'PalEgg_Earth_01',
  Leaf: 'PalEgg_Leaf_01',
  Electricity: 'PalEgg_Electricity_01',
  Dark: 'PalEgg_Dark_01',
  Dragon: 'PalEgg_Dragon_01',
  Water: 'PalEgg_Water_01',
  WorldTree: 'PalEgg_WorldTree_01',
  MutationPal: 'PalEgg_MutationPal',
  SpecialMutationPal: 'PalEgg_SpecialMutationPal',
  WorldTreeDragon: 'PalEgg_WorldTreeDragon_01',
}

export interface LiveEggFilter {
  query: string
  eggId: string
  alphaOnly: boolean
}

export function liveEggIconUrl(eggId: string): string {
  if (eggId === 'PalEgg_MutationPal') return `${ITEM_ICON_BASE}PalEgg_MutationPal.webp`
  const parts = eggId.split('_')
  const file = parts[0] === 'PalEgg' ? EGG_ICON_FILE[parts[1] ?? ''] : undefined
  return `${ITEM_ICON_BASE}${file ?? 'PalEgg'}.webp`
}

export function livePalIconUrl(palId: string, catalogIcon = ''): string {
  if (catalogIcon) return catalogIcon
  const code = palId.startsWith('BOSS_') ? palId.slice(5) : palId
  if (!code) return ''
  const folder = code.startsWith('Yakushima') ? 'Yakushima/' : ''
  return `${PAL_ICON_BASE}${folder}T_${code}_icon_normal.webp`
}

export function filterLiveEggs(eggs: LiveEgg[], filter: LiveEggFilter): LiveEgg[] {
  const query = filter.query.trim().toLocaleLowerCase('en-US')
  return eggs.filter((egg) => {
    if (filter.alphaOnly && !egg.alpha) return false
    if (filter.eggId && egg.eggId !== filter.eggId) return false
    if (!query) return true
    return [egg.palName, egg.eggName, egg.palId, egg.eggId].some((value) =>
      value.toLocaleLowerCase('en-US').includes(query),
    )
  })
}

export function liveEggTypes(eggs: LiveEgg[]): { id: string; name: string }[] {
  const types = new Map<string, string>()
  for (const egg of eggs) {
    if (egg.eggId && !types.has(egg.eggId)) types.set(egg.eggId, egg.eggName)
  }
  return [...types.entries()]
    .map(([id, name]) => ({ id, name }))
    .sort((left, right) => left.name.localeCompare(right.name, 'en'))
}

export function liveEggTrackLabel(egg: LiveEgg): string {
  return `${egg.palName} · ${egg.eggName}`
}
