import { defineStore } from 'pinia'
import { computed, reactive, ref, shallowRef, toRaw } from 'vue'

import { buildLayers, layerItems } from '@/domain/layers'
import { mergeProgressChanges } from '@/domain/progressMerge'
import { api } from '@/services/api'
import type {
  BreedData,
  GameData,
  ListEntry,
  MapIconsData,
  MapLayer,
  StorageKey,
} from '@/types/data'
import {
  checkCategories,
  emptyChecks,
  progressSchema,
  saveSyncCategories,
  type CheckedItems,
  type Checks,
  type ProgressPayload,
} from '@/types/progress'
import { usePreferencesStore } from './preferences'
import { useCakeStore } from './cake'

const storageKeys: Record<StorageKey, string> = {
  alphas: 'palworld-alpha-pals-checklist-v1',
  bounties: 'palworld-bounties-checklist-v1',
  effigies: 'palworld-effigies-checklist-v1',
  dungeons: 'palworld-dungeons-checklist-v1',
  towers: 'palworld-towers-checklist-v1',
  journals: 'palworld-journals-checklist-v1',
  oilrigs: 'palworld-oilrigs-checklist-v1',
  camps: 'palworld-camps-checklist-v1',
  collectibles: 'palworld-collectibles-checklist-v1',
  travel: 'palworld-travel-checklist-v1',
}
const PROGRESS_STORAGE_KEY = 'palworld-progress-v2'
const BREED_OWNED_STORAGE_KEY = 'palworld-breed-owned-v1'

function emptyProgress(): ProgressPayload {
  return progressSchema.parse({
    version: 2,
    revision: 0,
    checks: emptyChecks(),
    breedOwned: {},
    prefs: {},
  })
}

function readChecked(key: string): CheckedItems {
  try {
    const raw = JSON.parse(localStorage.getItem(key) ?? '{}') as Record<string, unknown>
    const checked: CheckedItems = {}
    for (const id of Object.keys(raw)) {
      if (raw[id] === true) checked[id] = true
    }
    return checked
  } catch {
    return {}
  }
}

function mergeChecked(a: CheckedItems, b: CheckedItems): CheckedItems {
  return { ...a, ...b }
}

function readLocalProgress(): ProgressPayload | null {
  try {
    return progressSchema.parse(JSON.parse(localStorage.getItem(PROGRESS_STORAGE_KEY) ?? 'null'))
  } catch {
    return null
  }
}

export const useChecklistStore = defineStore('checklist', () => {
  const data = shallowRef<GameData | null>(null)
  const breedData = shallowRef<BreedData | null>(null)
  const mapIcons = shallowRef<MapIconsData | null>(null)
  const checked = reactive<Checks>(emptyChecks())
  const breedOwned = reactive<CheckedItems>({})
  const loading = ref(false)
  const error = ref('')
  const initialized = ref(false)
  let revision = 0
  let saveTimer: number | undefined
  let serverBaseline = emptyProgress()
  let saveQueue: Promise<void> = Promise.resolve()
  let breedLoad: Promise<void> | null = null
  let mapIconsLoad: Promise<void> | null = null

  const layers = computed<MapLayer[]>(() => {
    if (!data.value) return []
    return buildLayers(data.value).map((layer) => {
      const source = mapIcons.value?.icons[layer.iconKey ?? layer.label]
      return source ? { ...layer, iconUrl: source } : layer
    })
  })

  const entries = computed<ListEntry[]>(() => {
    if (!data.value) return []
    return layers.value.flatMap((layer) =>
      layerItems(data.value!, layer).map((item) => ({
        ...item,
        uid: `${layer.storage}:${item.id}`,
        storage: layer.storage,
        layerId: layer.id,
        layerLabel: layer.label,
        color: layer.color,
      })),
    )
  })

  function isDone(storage: StorageKey, id: string): boolean {
    return checked[storage][id] === true
  }

  function setDone(storage: StorageKey, id: string, done: boolean): void {
    if (done) checked[storage][id] = true
    else delete checked[storage][id]
    localStorage.setItem(storageKeys[storage], JSON.stringify(checked[storage]))
    scheduleSave()
  }

  function toggleDone(storage: StorageKey, id: string): boolean {
    const next = !isDone(storage, id)
    setDone(storage, id, next)
    return next
  }

  function applySaveChecks(checks: Partial<Record<StorageKey, string[]>>): number {
    if (!initialized.value) return 0
    const known = new Map<StorageKey, Set<string>>()
    for (const item of entries.value) {
      const bucket = known.get(item.storage) ?? new Set<string>()
      bucket.add(item.id)
      known.set(item.storage, bucket)
    }
    let changed = 0
    for (const key of saveSyncCategories) {
      const allowed = known.get(key) ?? new Set<string>()
      const next: CheckedItems = {}
      for (const id of checks[key] ?? []) {
        if (allowed.has(id)) next[id] = true
      }
      const previous = Object.keys(checked[key])
      const upcoming = Object.keys(next)
      if (
        previous.length === upcoming.length &&
        upcoming.every((id) => checked[key][id] === true)
      ) {
        continue
      }
      changed += previous.filter((id) => next[id] !== true).length
      changed += upcoming.filter((id) => checked[key][id] !== true).length
      for (const id of previous) delete checked[key][id]
      Object.assign(checked[key], next)
      localStorage.setItem(storageKeys[key], JSON.stringify(checked[key]))
    }
    if (changed) scheduleSave()
    return changed
  }

  function setBreedOwned(code: string, owned: boolean): void {
    if (owned) breedOwned[code] = true
    else delete breedOwned[code]
    localStorage.setItem(BREED_OWNED_STORAGE_KEY, JSON.stringify(breedOwned))
    scheduleSave()
  }

  function snapshot(currentRevision: number): ProgressPayload {
    const preferences = usePreferencesStore()
    const cake = useCakeStore()
    return {
      version: 2,
      revision: currentRevision,
      updatedAt: new Date().toISOString(),
      checks: structuredClone(toRaw(checked)),
      breedOwned: structuredClone(toRaw(breedOwned)),
      prefs: structuredClone(toRaw(preferences.values)),
      cake: cake.snapshot(),
    }
  }

  function payload(): ProgressPayload {
    revision = Math.max(revision, serverBaseline.revision) + 1
    const result = snapshot(revision)
    localStorage.setItem(PROGRESS_STORAGE_KEY, JSON.stringify(result))
    return result
  }

  function applyProgressState(next: ProgressPayload): void {
    for (const key of checkCategories) {
      Object.keys(checked[key]).forEach((id) => delete checked[key][id])
      Object.assign(checked[key], next.checks[key])
      localStorage.setItem(storageKeys[key], JSON.stringify(checked[key]))
    }
    Object.keys(breedOwned).forEach((code) => delete breedOwned[code])
    Object.assign(breedOwned, next.breedOwned)
    localStorage.setItem(BREED_OWNED_STORAGE_KEY, JSON.stringify(breedOwned))
    usePreferencesStore().apply(next.prefs)
    if (next.cake) useCakeStore().hydrate(next.cake)
  }

  function scheduleSave(): void {
    window.clearTimeout(saveTimer)
    saveTimer = window.setTimeout(() => {
      const next = payload()
      const baseAtCapture = serverBaseline
      saveQueue = saveQueue
        .then(async () => {
          let outgoing = next
          let base = baseAtCapture
          for (let attempt = 0; attempt < 3; attempt++) {
            const result = await api.saveProgress(outgoing, base.revision)
            if (result.status === 'saved') {
              serverBaseline = result.progress
              revision = Math.max(revision, serverBaseline.revision)
              error.value = ''
              return
            }
            const latest = result.progress
            let rebased = mergeProgressChanges(base, outgoing, latest)
            rebased = mergeProgressChanges(outgoing, snapshot(revision), rebased)
            applyProgressState(rebased)
            outgoing = {
              ...rebased,
              revision: latest.revision + 1,
              updatedAt: new Date().toISOString(),
            }
            localStorage.setItem(PROGRESS_STORAGE_KEY, JSON.stringify(outgoing))
            base = latest
            serverBaseline = latest
            revision = Math.max(revision, outgoing.revision)
          }
          throw new Error('Progress changed in another tab; retry the save.')
        })
        .catch((cause: unknown) => {
          error.value = cause instanceof Error ? cause.message : 'Failed to save progress'
        })
    }, 350)
  }

  async function ensureBreedData(): Promise<void> {
    if (breedData.value) return
    if (!breedLoad) {
      breedLoad = api
        .getBreedData()
        .then((breeds) => {
          breedData.value = breeds
        })
        .finally(() => {
          breedLoad = null
        })
    }
    await breedLoad
  }

  async function ensureMapIcons(): Promise<void> {
    if (mapIcons.value) return
    if (!mapIconsLoad) {
      mapIconsLoad = api
        .getMapIcons()
        .then((icons) => {
          mapIcons.value = icons
        })
        .finally(() => {
          mapIconsLoad = null
        })
    }
    await mapIconsLoad
  }

  function exportProgress(): ProgressPayload {
    return payload()
  }

  function replaceProgress(next: ProgressPayload): void {
    revision = Math.max(revision, next.revision)
    applyProgressState(next)
    scheduleSave()
  }

  async function initialize(): Promise<void> {
    if (initialized.value || loading.value) return
    loading.value = true
    error.value = ''
    let recoveredBreedSelection = false
    try {
      const hasLocalPreferences = localStorage.getItem('palworld-prefs-v1') !== null
      for (const key of checkCategories) Object.assign(checked[key], readChecked(storageKeys[key]))
      const locallyOwned = readChecked(BREED_OWNED_STORAGE_KEY)
      Object.assign(breedOwned, locallyOwned)

      const [game, remote] = await Promise.all([
        api.getData(),
        api.getProgress().catch(() => null),
      ])
      serverBaseline = remote ?? emptyProgress()
      data.value = game
      const local = readLocalProgress()
      const current = local && (!remote || local.revision >= remote.revision) ? local : remote
      if (current) {
        revision = current.revision
        for (const key of checkCategories) {
          const next =
            current.version >= 2
              ? current.checks[key]
              : mergeChecked(checked[key], current.checks[key])
          Object.keys(checked[key]).forEach((id) => delete checked[key][id])
          Object.assign(checked[key], next)
          localStorage.setItem(storageKeys[key], JSON.stringify(checked[key]))
        }
        Object.keys(breedOwned).forEach((code) => delete breedOwned[code])
        recoveredBreedSelection = Object.keys(locallyOwned).some(
          (code) => current.breedOwned[code] !== true,
        )
        Object.assign(breedOwned, mergeChecked(current.breedOwned, locallyOwned))
        if (!hasLocalPreferences || current === local) {
          usePreferencesStore().apply(current.prefs)
        }
        if (current.cake) {
          useCakeStore().hydrate(current.cake)
        }
      }
      localStorage.setItem(BREED_OWNED_STORAGE_KEY, JSON.stringify(breedOwned))
      const preferences = usePreferencesStore()
      for (const layer of layers.value) {
        if (typeof preferences.values.mapLayers[layer.id] !== 'boolean') {
          preferences.values.mapLayers[layer.id] = true
        }
      }
      initialized.value = true
      const hasUnsavedLocal =
        local !== null &&
        current === local &&
        (!remote ||
          JSON.stringify({
            checks: local.checks,
            breedOwned: local.breedOwned,
            prefs: local.prefs,
            cake: local.cake,
          }) !==
            JSON.stringify({
              checks: remote.checks,
              breedOwned: remote.breedOwned,
              prefs: remote.prefs,
              cake: remote.cake,
            }))
      const needsCakeMirror =
        !current?.cake && Boolean(localStorage.getItem('palworld-cake-state-v1'))
      if (recoveredBreedSelection || needsCakeMirror || hasUnsavedLocal) scheduleSave()
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : 'Failed to load application data'
      throw cause
    } finally {
      loading.value = false
    }
  }

  function flush(): void {
    if (!initialized.value) return
    window.clearTimeout(saveTimer)
    const body = JSON.stringify({ progress: payload(), baseRevision: serverBaseline.revision })
    const blob = new Blob([body], { type: 'application/json' })
    if (blob.size > 60 * 1024) {
      void fetch('/progress', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body,
        keepalive: true,
      }).catch(() => undefined)
    } else {
      navigator.sendBeacon('/progress', blob)
    }
  }

  return {
    data,
    breedData,
    mapIcons,
    checked,
    breedOwned,
    loading,
    error,
    initialized,
    layers,
    entries,
    initialize,
    ensureBreedData,
    ensureMapIcons,
    isDone,
    setDone,
    toggleDone,
    applySaveChecks,
    setBreedOwned,
    scheduleSave,
    exportProgress,
    replaceProgress,
    flush,
  }
})
