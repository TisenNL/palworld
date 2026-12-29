import type { LiveEgg } from '@/types/server'

export interface LiveEggFilter {
  query: string
  eggId: string
  alphaOnly: boolean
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
