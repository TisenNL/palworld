import type { LivePal, LiveTrackObject } from '@/types/server'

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
    [item.name, item.palId, item.className].some((value) =>
      value.toLocaleLowerCase('en-US').includes(needle),
    ),
  )
}

export function liveTrackLabel(item: { name: string; distanceMeters: number }): string {
  return `${item.name} · ${item.distanceMeters.toFixed(0)} m`
}
