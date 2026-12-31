<script setup lang="ts">
import { useToast } from 'primevue/usetoast'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import SafeImage from '@/components/common/SafeImage.vue'
import {
  filterLiveEggs,
  liveEggIconUrl,
  liveEggTrackLabel,
  liveEggTypes,
  livePalIconUrl,
} from '@/domain/liveEggs'
import { useChecklistStore } from '@/stores/checklist'
import { useServerHudStore } from '@/stores/serverHud'
import type { LiveEgg } from '@/types/server'

const props = withDefaults(defineProps<{ embedded?: boolean }>(), { embedded: false })
const FILTER_KEY = 'palworld:eggs:filters'

const server = useServerHudStore()
const checklist = useChecklistStore()
const toast = useToast()
const query = ref('')
const eggId = ref('')
const alphaOnly = ref(false)
const trackNearest = ref(false)
const trackedId = ref('')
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

const state = computed(() => server.liveEggs)
const eggs = computed(() => state.value?.eggs ?? [])
const visible = computed(() =>
  filterLiveEggs(eggs.value, {
    query: query.value,
    eggId: eggId.value,
    alphaOnly: alphaOnly.value,
  }),
)
const nearbyCount = computed(() => eggs.value.filter((egg) => egg.loaded).length)
const eggTypes = computed(() => liveEggTypes(eggs.value))
const palIcons = computed(() => {
  const icons = new Map<string, string>()
  for (const pal of checklist.breedData?.pals ?? []) {
    icons.set(pal.code.toLowerCase(), pal.icon)
  }
  return icons
})
const statusText = computed(() => {
  if (!server.online) return 'Start the local helper to read nearby eggs.'
  if (!state.value)
    return server.liveEggsLoading ? 'Reading nearby eggs…' : 'Waiting for the first egg reading.'
  if (state.value.status === 'ready') {
    return `${visible.value.length} of ${eggs.value.length} remembered eggs · ${nearbyCount.value} nearby`
  }
  return state.value.error || 'Nearby eggs are unavailable.'
})

function eggStatusLabel(egg: LiveEgg): string {
  const rarity = egg.alpha ? 'Alpha' : 'Common'
  return egg.loaded ? `${rarity} · Nearby` : `${rarity} · Remembered`
}

function palIconSrc(egg: LiveEgg): string {
  return livePalIconUrl(egg.palId, palIcons.value.get(egg.palId.toLowerCase()) ?? '')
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
      summary: 'Egg collected',
      detail: 'The direction arrow stopped because that egg is no longer in the world.',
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

watch(trackNearest, (enabled, wasEnabled) => {
  if (wasEnabled && !enabled) void stopTracking()
})

onMounted(() => {
  void checklist.ensureBreedData()
  void server.refreshHealth()
  void server.pollDirectionArrow()
  server.startLiveEggPolling()
})

onBeforeUnmount(() => {
  if (!props.embedded) server.stopDirectionArrowPolling()
})
</script>

<template>
  <div :class="props.embedded ? undefined : 'content-pane'">
    <div class="view-page eggs-page" :class="{ embedded: props.embedded }">
      <header class="eggs-header">
        <div v-if="!props.embedded">
          <h1 class="view-title">Eggs</h1>
          <p class="view-subtitle">
            Eggs stay listed after you walk away, with the Pal inside each one, until you pick them
            up. Choose which egg the direction arrow follows.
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
        No remembered eggs match the current filters.
      </p>

      <div v-else class="eggs-table" role="table" aria-label="Remembered eggs">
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
          :class="{ tracked: trackedId === egg.id, remembered: !egg.loaded, alpha: egg.alpha }"
          role="row"
        >
          <span class="eggs-identity">
            <span class="eggs-avatar eggs-avatar--egg">
              <SafeImage
                :src="liveEggIconUrl(egg.eggId)"
                :alt="egg.eggName"
                :fallback-label="egg.eggName"
              />
            </span>
            <span class="eggs-copy">
              <strong>{{ egg.eggName }}</strong>
              <small>{{ eggStatusLabel(egg) }}</small>
            </span>
          </span>
          <span class="eggs-identity">
            <span class="eggs-avatar eggs-avatar--pal" :class="{ alpha: egg.alpha }">
              <SafeImage :src="palIconSrc(egg)" :alt="egg.palName" :fallback-label="egg.palName" />
            </span>
            <span class="eggs-copy">
              <strong>{{ egg.palName }}</strong>
              <small>{{ egg.alpha ? 'Alpha Pal' : 'Wild Pal' }}</small>
            </span>
          </span>
          <span class="eggs-distance">{{ egg.distanceMeters.toFixed(1) }} m</span>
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
.eggs-page.embedded {
  width: 100%;
  max-width: none;
  padding: 0;
  gap: 8px;
  font-size: 12px;
}
.eggs-page.embedded .eggs-row {
  min-height: 40px;
  padding: 4px 8px;
  gap: 8px;
}
.eggs-page.embedded .eggs-avatar {
  flex-basis: 28px;
  width: 28px;
  height: 28px;
}
.eggs-page.embedded .eggs-filters input[type='search'],
.eggs-page.embedded .eggs-filters select,
.eggs-page.embedded .eggs-filters button,
.eggs-page.embedded .eggs-row button {
  padding: 4px 8px;
  font-size: 12px;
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
  background: var(--panel-solid, #171724);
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
  border: 1px solid var(--border);
  border-radius: 16px;
  overflow: hidden;
  background: color-mix(in srgb, var(--panel-solid) 82%, transparent);
}

.eggs-row {
  display: grid;
  grid-template-columns: minmax(220px, 1.45fr) minmax(200px, 1.2fr) 92px 92px;
  gap: 14px;
  align-items: center;
  min-height: 68px;
  padding: 10px 16px;
  border-top: 1px solid color-mix(in srgb, var(--border) 70%, transparent);
}

.eggs-row:not(.eggs-row--head):hover {
  background: color-mix(in srgb, var(--accent) 7%, transparent);
}

.eggs-row--head {
  min-height: 0;
  border-top: 0;
  padding-top: 12px;
  padding-bottom: 10px;
  color: var(--muted);
  font-size: 0.74rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.eggs-identity {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 12px;
}

.eggs-avatar {
  display: grid;
  flex: 0 0 44px;
  width: 44px;
  height: 44px;
  overflow: hidden;
  place-items: center;
  border: 1px solid var(--border);
  background:
    radial-gradient(circle at 30% 20%, rgba(255, 255, 255, 0.08), transparent 55%),
    color-mix(in srgb, var(--panel-raised) 88%, #000);
}

.eggs-avatar--egg {
  border-radius: 14px;
  padding: 3px;
}

.eggs-avatar--pal {
  border-radius: 50%;
  padding: 2px;
}

.eggs-avatar--pal.alpha {
  border-color: rgba(251, 191, 36, 0.7);
  box-shadow: 0 0 0 2px rgba(251, 191, 36, 0.18);
}

.eggs-copy {
  min-width: 0;
}

.eggs-copy strong,
.eggs-copy small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.eggs-copy strong {
  font-size: 0.95rem;
  font-weight: 650;
}

.eggs-copy small {
  margin-top: 2px;
  color: var(--muted);
  font-size: 0.75rem;
}

.eggs-distance {
  color: #d7e3f4;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

.eggs-row.tracked {
  background: color-mix(in srgb, var(--accent) 12%, transparent);
}

.eggs-row.remembered {
  opacity: 0.92;
}

.eggs-row button {
  cursor: pointer;
}

.eggs-row button:hover {
  border-color: color-mix(in srgb, var(--accent) 55%, var(--border));
  background: color-mix(in srgb, var(--accent) 12%, var(--panel-solid));
}

@media (max-width: 760px) {
  .eggs-row {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'egg distance'
      'pal action';
    min-height: 0;
    padding: 12px;
  }

  .eggs-row--head {
    display: none;
  }

  .eggs-row > :nth-child(1) {
    grid-area: egg;
  }

  .eggs-row > :nth-child(2) {
    grid-area: pal;
  }

  .eggs-row > :nth-child(3) {
    grid-area: distance;
    justify-self: end;
  }

  .eggs-row > :nth-child(4) {
    grid-area: action;
    justify-self: end;
  }
}
</style>
