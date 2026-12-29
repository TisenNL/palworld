import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import rawData from '../public/data.json'
import { useChecklistStore } from '@/stores/checklist'
import { gameDataSchema } from '@/types/data'

describe('checklist save marks', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    vi.useFakeTimers()
  })

  it('replaces save-backed checks and leaves manual categories alone', () => {
    const store = useChecklistStore()
    store.data = gameDataSchema.parse(rawData)
    store.initialized = true
    const journal = store.data.journals[0]
    const alpha = store.data.alphas[0]
    const dungeon = store.data.dungeons[0]
    expect(journal).toBeDefined()
    expect(alpha).toBeDefined()
    expect(dungeon).toBeDefined()

    store.setDone('alphas', alpha!.id, true)
    store.setDone('dungeons', dungeon!.id, true)
    const changed = store.applySaveChecks({
      journals: [journal!.id, 'missing-journal'],
      alphas: [],
    })

    expect(changed).toBe(2)
    expect(store.isDone('journals', journal!.id)).toBe(true)
    expect(store.isDone('alphas', alpha!.id)).toBe(false)
    expect(store.isDone('dungeons', dungeon!.id)).toBe(true)
    expect(store.applySaveChecks({ journals: [journal!.id], alphas: [] })).toBe(0)
  })
})
