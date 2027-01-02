import type { LivePal, LiveTrackObject } from '@/types/server'

const ITEM_ICON_BASE = 'https://cdn.paldb.cc/image/Others/InventoryItemIcon/Texture/'
const ITEM_ICON_FILE: Record<string, string> = {
  Money: 'T_itemicon_Material_Money',
  DogCoin: 'T_itemicon_Material_DogCoin',
  Pal_crystal_S: 'T_itemicon_Material_Pal_crystal_S',
  Pal_crystal_L: 'T_itemicon_Material_Pal_crystal_L',
  PalSphere: 'T_itemicon_PalSphere',
  PalSphere_Mega: 'T_itemicon_PalSphere_Mega',
  PalSphere_Giga: 'T_itemicon_PalSphere_Giga',
  PalSphere_Tera: 'T_itemicon_PalSphere_Tera',
  PalSphere_Master: 'T_itemicon_PalSphere_Master',
  PalSphere_Legend: 'T_itemicon_PalSphere_Legend',
  PalSphere_Ultimate: 'T_itemicon_PalSphere_Ultimate',
  PalSphere_Exotic: 'T_itemicon_PalSphere_Exotic',
  PalUpgradeStone: 'T_itemicon_PalUpgradeStone',
  PalUpgradeStone2: 'T_itemicon_PalUpgradeStone2',
  PalUpgradeStone3: 'T_itemicon_PalUpgradeStone3',
  PalUpgradeStone4: 'T_itemicon_PalUpgradeStone4',
  Arrow: 'T_itemicon_Ammo_Arrow',
  MachineParts: 'T_itemicon_Material_MachineParts',
  MachineParts2: 'T_itemicon_Material_MachineParts2',
  Leather: 'T_itemicon_Material_Leather',
  Wool: 'T_itemicon_Material_Wool',
  Egg: 'T_itemicon_Food_Egg',
  Pan: 'T_itemicon_Food_Pan',
  Medicines: 'T_itemicon_Food_Medicines',
  Herbs: 'T_itemicon_Food_Herbs',
  LuxuryMedicines: 'T_itemicon_Food_LuxuryMedicines',
  FishingBait: 'T_itemicon_Consume_FishingBait_1',
  FishingBait_1: 'T_itemicon_Consume_FishingBait_1',
  FishingBait_2: 'T_itemicon_Consume_FishingBait_2',
  FishingBait_3: 'T_itemicon_Consume_FishingBait_3',
  ExpBoost_01: 'T_itemicon_Consume_ExpBoost_01',
  ExpBoost_02: 'T_itemicon_Consume_ExpBoost_02',
  ExpBoost_03: 'T_itemicon_Consume_ExpBoost_03',
  ExpBoost_04: 'T_itemicon_Consume_ExpBoost_04',
  TreasureBoxKey01: 'T_itemicon_Consume_TreasureBoxKey01',
  TreasureBoxKey02: 'T_itemicon_Consume_TreasureBoxKey02',
  TreasureBoxKey03: 'T_itemicon_Consume_TreasureBoxKey03',
  FragGrenade: 'T_itemicon_Weapon_FragGrenade',
  ManganeseOre: 'T_itemicon_Material_ManganeseOre',
  ManganeseIngot: 'T_itemicon_Material_ManganeseIngot',
}

export const LIVE_TRACKING_TABS = [
  { id: 'pals', label: 'Wild Pals' },
  { id: 'fishable', label: 'Fishable Pals' },
  { id: 'mineables', label: 'Mineables' },
  { id: 'gatherables', label: 'Gatherables' },
  { id: 'effigies', label: 'Effigies' },
  { id: 'loot', label: 'Loot' },
  { id: 'treasures', label: 'Treasures' },
  { id: 'eggs', label: 'Eggs' },
  { id: 'other', label: 'Other' },
] as const

export type LiveTrackingTab = (typeof LIVE_TRACKING_TABS)[number]['id']

export interface LivePalFilter {
  query: string
  element: string
  minIv: number
  maxIv: number
  passive: string
  skill: string
  sort: 'distance' | 'level' | 'iv' | 'name'
}

export function isLiveTrackingTab(value: string): value is LiveTrackingTab {
  return LIVE_TRACKING_TABS.some((tab) => tab.id === value)
}

export function filterLivePals(pals: LivePal[], filter: LivePalFilter): LivePal[] {
  const query = filter.query.trim().toLocaleLowerCase('en-US')
  const rows = pals.filter((pal) => {
    if (filter.element && !pal.elements.includes(filter.element)) return false
    if (pal.averageIv < filter.minIv || pal.averageIv > filter.maxIv) return false
    if (filter.passive && !pal.passives.some((skill) => skill.id === filter.passive)) return false
    if (filter.skill && !pal.skills.some((skill) => skill.id === filter.skill)) return false
    if (!query) return true
    return [
      pal.name,
      pal.palId,
      ...pal.passives.map((skill) => skill.name),
      ...pal.skills.map((skill) => skill.name),
    ]
      .join(' ')
      .toLocaleLowerCase('en-US')
      .includes(query)
  })
  return rows.sort((left, right) => {
    if (filter.sort === 'name') return left.name.localeCompare(right.name, 'en')
    if (filter.sort === 'level')
      return right.level - left.level || left.distanceMeters - right.distanceMeters
    if (filter.sort === 'iv')
      return right.averageIv - left.averageIv || left.distanceMeters - right.distanceMeters
    return left.distanceMeters - right.distanceMeters
  })
}

export function uniquePalOptions(
  pals: LivePal[],
  key: 'elements' | 'passives' | 'skills',
): { id: string; name: string }[] {
  const options = new Map<string, string>()
  for (const pal of pals) {
    if (key === 'elements') {
      for (const element of pal.elements) options.set(element, element)
      continue
    }
    for (const skill of pal[key]) options.set(skill.id, skill.name)
  }
  return [...options.entries()]
    .map(([id, name]) => ({ id, name }))
    .sort((left, right) => left.name.localeCompare(right.name, 'en'))
}

export function filterLiveObjects(items: LiveTrackObject[], query: string): LiveTrackObject[] {
  const needle = query.trim().toLocaleLowerCase('en-US')
  if (!needle) return items
  return items.filter((item) =>
    [item.name, item.palId, item.className, ...item.contents.map((entry) => entry.name)].some(
      (value) => value.toLocaleLowerCase('en-US').includes(needle),
    ),
  )
}

export function liveTrackLabel(item: { name: string; distanceMeters: number }): string {
  return `${item.name} · ${item.distanceMeters.toFixed(0)} m`
}

function nearestPal(pals: LivePal[]): LivePal | null {
  if (!pals.length) return null
  return pals.reduce((best, pal) => (pal.distanceMeters < best.distanceMeters ? pal : best))
}

export function isMimogPal(pal: Pick<LivePal, 'palId' | 'name'>): boolean {
  const palId = pal.palId.replace(/^BOSS_/i, '')
  return palId === 'MimicDog' || pal.name === 'Mimog' || pal.name.startsWith('Mimog ')
}

export function priorityLiveTarget(pals: LivePal[]): LivePal | null {
  const wild = pals.filter((pal) => pal.wild)
  return (
    nearestPal(wild.filter((pal) => pal.lucky)) ??
    nearestPal(wild.filter((pal) => pal.predator || isMimogPal(pal)))
  )
}

export function liveItemIconUrl(itemId: string): string {
  if (!itemId) return ''
  const file =
    ITEM_ICON_FILE[itemId] ??
    (itemId.startsWith('Blueprint_')
      ? 'T_itemicon_Material_Blueprint'
      : `T_itemicon_Material_${itemId}`)
  return `${ITEM_ICON_BASE}${file}.webp`
}

export function liveTreasureMark(name: string): string {
  if (name === 'Junk Pile') return 'J'
  if (name === 'Salvage Site') return 'S'
  return 'T'
}
