<script setup lang="ts">
import { useToast } from 'primevue/usetoast'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { filterLiveEggs, liveEggTrackLabel, liveEggTypes } from '@/domain/liveEggs'
import { api } from '@/services/api'
import { useServerHudStore } from '@/stores/serverHud'
import type { LiveEgg, LiveEggsState } from '@/types/server'

const FILTER_KEY = 'palworld:eggs:filters'
const POLL_MS = 1_500

const server = useServerHudStore()
const toast = useToast()
const state = ref<LiveEggsState | null>(null)
const loading = ref(false)
const query = ref('')
const eggId = ref('')
const alphaOnly = ref(false)
const trackNearest = ref(false)
const trackedId = ref('')
let timer: number | undefined
let stopped = false
let tracking = false

function loadFilters(): void {
  try {
    const raw = localStorage.getItem(FILTER_KEY)
    if (!raw) return
    const parsed = JSON.parse(raw) as {
      query?: string
      eggId?: string
      alphaOnly?: boolean
      trackNearest?: boolean
    }
    query.value = parsed.query ?? ''
    eggId.value = parsed.eggId ?? ''
    alphaOnly.value = parsed.alphaOnly === true
    trackNearest.value = parsed.trackNearest === true
  } catch (cause) {
    console.warn('Failed to read egg filters:', cause)
  }
}

function saveFilters(): void {
  try {
    localStorage.setItem(
      FILTER_KEY,
      JSON.stringify({
        query: query.value,
        eggId: eggId.value,
        alphaOnly: alphaOnly.value,
        trackNearest: trackNearest.value,
      }),
    )
  } catch (cause) {
    console.warn('Failed to save egg filters:', cause)
  }
}

const eggs = computed(() => state.value?.eggs ?? [])
const visible = computed(() =>
  filterLiveEggs(eggs.value, {
    query: query.value,
    eggId: eggId.value,
    alphaOnly: alphaOnly.value,
  }),
)
const eggTypes = computed(() => liveEggTypes(eggs.value))
const statusText = computed(() => {
  if (!server.online) return 'Start the local helper to read nearby eggs.'
  if (!state.value)
    return loading.value ? 'Reading nearby eggs…' : 'Waiting for the first egg reading.'
  if (state.value.status === 'ready') {
    return `${visible.value.length} of ${eggs.value.length} loaded eggs`
  }
  return state.value.error || 'Nearby eggs are unavailable.'
})

async function refresh(): Promise<void> {
  if (stopped || loading.value) return
  loading.value = true
  try {
    state.value = await api.getLiveEggsState()
  } catch (cause) {
    state.value = {
      ok: false,
      status: 'probe_error',
      eggs: [],
      updatedAt: '',
      error: cause instanceof Error ? cause.message : 'Could not read nearby eggs',
    }
  } finally {
    loading.value = false
    if (!stopped) timer = window.setTimeout(() => void refresh(), POLL_MS)
  }
}

async function trackEgg(egg: LiveEgg): Promise<void> {
  if (!server.online) {
    window.location.href = 'palchecklist://start'
    toast.add({
      severity: 'info',
      summary: 'Starting local helper',
      detail: 'Wait a few seconds and try Track again.',
      life: 4000,
    })
    return
  }
  tracking = true
  try {
    await server.startDirectionArrow({
      gameX: egg.gameX,
      gameY: egg.gameY,
      gameZ: egg.gameZ,
      label: liveEggTrackLabel(egg),
    })
    trackedId.value = egg.id
  } catch {
    toast.add({
      severity: 'error',
      summary: 'Direction arrow unavailable',
      detail: server.error || 'The local helper did not respond.',
      life: 4000,
    })
  } finally {
    tracking = false
  }
}

async function stopTracking(): Promise<void> {
  trackNearest.value = false
  trackedId.value = ''
  try {
    await server.stopDirectionArrow()
  } catch {
    toast.add({
      severity: 'error',
      summary: 'Could not stop the direction arrow',
      detail: server.error || 'The local helper did not respond.',
      life: 4000,
    })
  }
}

async function syncTracking(): Promise<void> {
  if (tracking) return
  const current = visible.value
  if (trackNearest.value) {
    const nearest = current[0]
    if (!nearest) {
      if (trackedId.value) await stopTracking()
      return
    }
    if (trackedId.value !== nearest.id) await trackEgg(nearest)
    return
  }
  if (!trackedId.value) return
  const stillThere = eggs.value.some((egg) => egg.id === trackedId.value)
  if (!stillThere) {
    trackedId.value = ''
    try {
      await server.stopDirectionArrow()
    } catch {
      // The egg is already gone; the next Track click can start the arrow again.
    }
    toast.add({
      severity: 'info',
      summary: 'Egg no longer loaded',
      detail: 'The direction arrow stopped because that egg left the loaded area.',
      life: 3500,
    })
  }
}

loadFilters()

watch([query, eggId, alphaOnly, trackNearest], () => {
  saveFilters()
  void syncTracking()
})

watch(visible, () => {
  void syncTracking()
})

onMounted(() => {
  void server.refreshHealth()
  void server.pollDirectionArrow()
  void refresh()
})

onBeforeUnmount(() => {
  stopped = true
  window.clearTimeout(timer)
  server.stopDirectionArrowPolling()
})
</script>

<template>
  <div class="content-pane">
    <div class="view-page eggs-page">
      <header class="eggs-header">
        <div>
          <h1 class="view-title">Nearby Eggs</h1>
          <p class="view-subtitle">
            Loaded world eggs and the Pal inside each one. Choose which egg the direction arrow
            follows.
          </p>
          <p class="eggs-status">{{ statusText }}</p>
        </div>
        <div class="eggs-filters">
          <input v-model="query" type="search" placeholder="Search Pal or egg" />
          <select v-model="eggId">
            <option value="">All egg types</option>
            <option v-for="type in eggTypes" :key="type.id" :value="type.id">
              {{ type.name }}
            </option>
          </select>
          <label>
            <input v-model="alphaOnly" type="checkbox" />
            Alpha only
          </label>
          <label>
            <input v-model="trackNearest" type="checkbox" />
            Track nearest
          </label>
          <button
            v-if="trackedId || server.directionArrow?.active"
            type="button"
            @click="stopTracking"
          >
            Stop arrow
          </button>
        </div>
      </header>

      <p v-if="state?.status === 'ready' && visible.length === 0" class="eggs-empty">
        No loaded eggs match the current filters.
      </p>

      <div v-else class="eggs-table" role="table" aria-label="Nearby eggs">
        <div class="eggs-row eggs-row--head" role="row">
          <span>Egg</span>
          <span>Contains</span>
          <span>Distance</span>
          <span></span>
        </div>
        <div
          v-for="egg in visible"
          :key="egg.id"
          class="eggs-row"
          :class="{ tracked: trackedId === egg.id }"
          role="row"
        >
          <span>
            <strong>{{ egg.eggName }}</strong>
            <small>{{ egg.alpha ? 'Alpha' : 'Common' }}</small>
          </span>
          <span>{{ egg.palName }}</span>
          <span>{{ egg.distanceMeters.toFixed(1) }} m</span>
          <button type="button" @click="trackEgg(egg)">Track</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.eggs-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.eggs-header {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}

.view-title {
  margin: 0;
  font-size: 1.5rem;
}

.view-subtitle,
.eggs-status,
.eggs-empty {
  margin: 6px 0 0;
  color: var(--muted, #8888aa);
}

.eggs-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.eggs-filters input[type='search'],
.eggs-filters select,
.eggs-filters button,
.eggs-row button {
  border: 1px solid var(--border, rgba(255, 255, 255, 0.12));
  background: #171724;
  color: inherit;
  border-radius: 8px;
  padding: 8px 10px;
}

.eggs-filters label {
  display: flex;
  gap: 6px;
  align-items: center;
  color: #c8c8dd;
  font-size: 0.85rem;
}

.eggs-table {
  border: 1px solid var(--border, rgba(255, 255, 255, 0.08));
  border-radius: 12px;
  overflow: hidden;
}

.eggs-row {
  display: grid;
  grid-template-columns: minmax(180px, 1.4fr) minmax(160px, 1fr) 90px 88px;
  gap: 12px;
  align-items: center;
  padding: 12px 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.06);
}

.eggs-row--head {
  border-top: 0;
  color: var(--muted, #8888aa);
  font-size: 0.78rem;
  text-transform: uppercase;
}

.eggs-row strong,
.eggs-row small {
  display: block;
}

.eggs-row small {
  color: var(--muted, #8888aa);
}

.eggs-row.tracked {
  background: rgba(96, 165, 250, 0.12);
}

.eggs-row button {
  cursor: pointer;
}
</style>
