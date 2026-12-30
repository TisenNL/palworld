<script setup lang="ts">
import { useToast } from 'primevue/usetoast'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import SafeImage from '@/components/common/SafeImage.vue'
import { livePalIconUrl } from '@/domain/liveEggs'
import {
  LIVE_TRACKING_TABS,
  filterLiveObjects,
  filterLivePals,
  isLiveTrackingTab,
  liveTrackLabel,
  uniquePalOptions,
  type LiveTrackingTab,
} from '@/domain/liveTracking'
import { useChecklistStore } from '@/stores/checklist'
import { useServerHudStore } from '@/stores/serverHud'
import type { LivePal, LiveTrackObject } from '@/types/server'

import EggsView from './EggsView.vue'

const FILTER_KEY = 'palworld:live-tracking:filters'

const route = useRoute()
const router = useRouter()
const server = useServerHudStore()
const checklist = useChecklistStore()
const toast = useToast()
const query = ref('')
const element = ref('')
const minIv = ref(0)
const maxIv = ref(100)
const passive = ref('')
const skill = ref('')
const sort = ref<'distance' | 'level' | 'iv' | 'name'>('distance')
const compact = ref(true)
const trackAll = ref(false)
const trackedId = ref('')
let tracking = false

const tab = computed<LiveTrackingTab>(() => {
  const value = String(route.query.tab ?? 'pals')
  return isLiveTrackingTab(value) ? value : 'pals'
})
const state = computed(() => server.liveTracking)
const pals = computed(() => state.value?.pals ?? [])
const visiblePals = computed(() =>
  filterLivePals(pals.value, {
    query: query.value,
    element: element.value,
    minIv: minIv.value,
    maxIv: maxIv.value,
    passive: passive.value,
    skill: skill.value,
    sort: sort.value,
  }),
)
const objects = computed(() => {
  if (tab.value === 'pals' || tab.value === 'eggs') return []
  return filterLiveObjects(state.value?.[tab.value] ?? [], query.value)
})
const palIcons = computed(() => {
  const icons = new Map<string, string>()
  for (const pal of checklist.breedData?.pals ?? []) icons.set(pal.code.toLowerCase(), pal.icon)
  return icons
})
const statusText = computed(() => {
  if (!server.online) return 'Start the local helper to read nearby actors.'
  if (!state.value)
    return server.liveTrackingLoading ? 'Reading nearby actors…' : 'Waiting for the first reading.'
  if (state.value.status === 'ready') {
    if (tab.value === 'pals') return `${visiblePals.value.length} of ${pals.value.length} wild pals`
    if (tab.value === 'eggs') return 'Eggs stay listed after you walk away.'
    return `${objects.value.length} nearby`
  }
  return state.value.error || 'Live tracking is unavailable.'
})

function loadFilters(): void {
  try {
    const raw = localStorage.getItem(FILTER_KEY)
    if (!raw) return
    const parsed = JSON.parse(raw) as Record<string, unknown>
    query.value = typeof parsed.query === 'string' ? parsed.query : ''
    element.value = typeof parsed.element === 'string' ? parsed.element : ''
    minIv.value = typeof parsed.minIv === 'number' ? parsed.minIv : 0
    maxIv.value = typeof parsed.maxIv === 'number' ? parsed.maxIv : 100
    passive.value = typeof parsed.passive === 'string' ? parsed.passive : ''
    skill.value = typeof parsed.skill === 'string' ? parsed.skill : ''
    compact.value = parsed.compact !== false
    trackAll.value = parsed.trackAll === true
  } catch (cause) {
    console.warn('Failed to read live tracking filters:', cause)
  }
}

function saveFilters(): void {
  localStorage.setItem(
    FILTER_KEY,
    JSON.stringify({
      query: query.value,
      element: element.value,
      minIv: minIv.value,
      maxIv: maxIv.value,
      passive: passive.value,
      skill: skill.value,
      compact: compact.value,
      trackAll: trackAll.value,
    }),
  )
}

function palIcon(palId: string): string {
  return livePalIconUrl(palId, palIcons.value.get(palId.toLowerCase()) ?? '')
}

async function trackTarget(item: LivePal | LiveTrackObject): Promise<void> {
  if (!server.online) {
    window.location.href = 'palchecklist://start'
    return
  }
  tracking = true
  try {
    await server.startDirectionArrow({
      gameX: item.gameX,
      gameY: item.gameY,
      gameZ: item.gameZ,
      label: liveTrackLabel(item),
    })
    trackedId.value = item.id
  } catch (cause) {
    toast.add({
      severity: 'error',
      summary: 'Direction arrow unavailable',
      detail: cause instanceof Error ? cause.message : 'Could not start the direction arrow',
      life: 4000,
    })
  } finally {
    tracking = false
  }
}

async function stopTracking(): Promise<void> {
  trackedId.value = ''
  trackAll.value = false
  await server.stopDirectionArrow()
}

async function syncTracking(): Promise<void> {
  if (tracking || tab.value === 'eggs') return
  const rows = tab.value === 'pals' ? visiblePals.value : objects.value
  if (trackAll.value) {
    const nearest = rows[0]
    if (nearest && trackedId.value !== nearest.id) await trackTarget(nearest)
    return
  }
  if (trackedId.value && !rows.some((row) => row.id === trackedId.value)) trackedId.value = ''
}

function setTab(next: LiveTrackingTab): void {
  void router.replace({ query: { ...route.query, tab: next } })
}

loadFilters()

watch([query, element, minIv, maxIv, passive, skill, compact, trackAll], () => {
  saveFilters()
  void syncTracking()
})
watch([visiblePals, objects, tab], () => {
  void syncTracking()
})

onMounted(() => {
  void checklist.ensureBreedData()
  void server.refreshHealth()
  void server.pollDirectionArrow()
  server.startLiveTrackingPolling()
})

onBeforeUnmount(() => {
  server.stopLiveTrackingPolling()
  server.stopDirectionArrowPolling()
})
</script>

<template>
  <div class="content-pane">
    <div class="view-page live-page">
      <header class="live-header">
        <div>
          <h1 class="view-title">Live tracking</h1>
          <p class="view-subtitle">Nearby loaded pals, resources and eggs from the running game.</p>
          <p class="live-status">{{ statusText }}</p>
        </div>
      </header>

      <div class="live-tabs" role="tablist" aria-label="Live tracking categories">
        <button
          v-for="item in LIVE_TRACKING_TABS"
          :key="item.id"
          type="button"
          role="tab"
          :aria-selected="tab === item.id"
          :class="{ active: tab === item.id }"
          @click="setTab(item.id)"
        >
          {{ item.label }}
        </button>
      </div>

      <EggsView v-if="tab === 'eggs'" embedded />

      <template v-else>
        <div class="live-filters">
          <input
            v-model="query"
            type="search"
            placeholder="Search pals, skills, or work suitability…"
          />
          <template v-if="tab === 'pals'">
            <select v-model="element">
              <option value="">All elements</option>
              <option
                v-for="item in uniquePalOptions(pals, 'elements')"
                :key="item.id"
                :value="item.id"
              >
                {{ item.name }}
              </option>
            </select>
            <label
              >Average IV <input v-model.number="minIv" type="number" min="0" max="100" /> –
              <input v-model.number="maxIv" type="number" min="0" max="100"
            /></label>
            <select v-model="passive">
              <option value="">All passives</option>
              <option
                v-for="item in uniquePalOptions(pals, 'passives')"
                :key="item.id"
                :value="item.id"
              >
                {{ item.name }}
              </option>
            </select>
            <select v-model="skill">
              <option value="">All active skills</option>
              <option
                v-for="item in uniquePalOptions(pals, 'skills')"
                :key="item.id"
                :value="item.id"
              >
                {{ item.name }}
              </option>
            </select>
            <select v-model="sort">
              <option value="distance">Distance - Ascending</option>
              <option value="level">Level - Descending</option>
              <option value="iv">Average IV - Descending</option>
              <option value="name">Name</option>
            </select>
            <div class="live-view-toggle">
              <button type="button" :class="{ active: !compact }" @click="compact = false">
                Table
              </button>
              <button type="button" :class="{ active: compact }" @click="compact = true">
                Compact
              </button>
            </div>
          </template>
          <label><input v-model="trackAll" type="checkbox" /> Track all</label>
          <button
            v-if="trackedId || server.directionArrow?.active"
            type="button"
            @click="stopTracking"
          >
            Stop arrow
          </button>
        </div>

        <div v-if="tab === 'pals'" class="live-pals" :class="{ compact }">
          <article
            v-for="pal in visiblePals"
            :key="pal.id"
            class="live-card"
            :class="{ tracked: trackedId === pal.id, alpha: pal.alpha }"
          >
            <header>
              <SafeImage :src="palIcon(pal.palId)" :alt="pal.name" :fallback-label="pal.name" />
              <div>
                <strong
                  >{{ pal.name }}
                  <span v-if="pal.gender">{{ pal.gender === 'female' ? '♀' : '♂' }}</span></strong
                >
                <small>Level {{ pal.level }} | {{ pal.distanceMeters.toFixed(0) }} m</small>
              </div>
              <label
                ><input
                  type="checkbox"
                  :checked="trackedId === pal.id"
                  @change="trackedId === pal.id ? stopTracking() : trackTarget(pal)"
                />
                Track</label
              >
            </header>
            <p class="live-ivs">
              <span>♥ {{ pal.hpIv }}%</span>
              <span>⚔ {{ pal.attackIv }}%</span>
              <span>🛡 {{ pal.defenseIv }}%</span>
            </p>
            <p class="live-tags">
              <span v-for="item in pal.elements" :key="item">{{ item }}</span>
              <span v-if="pal.lucky">Lucky</span>
              <span v-if="pal.predator">Predator</span>
              <span v-for="item in pal.passives" :key="item.id">{{ item.name }}</span>
            </p>
            <p class="live-rank">Rank {{ pal.rank }} Average IV {{ pal.averageIv }}%</p>
            <details>
              <summary>Pal details</summary>
              <p v-for="item in pal.skills" :key="item.id">{{ item.name }}</p>
            </details>
          </article>
        </div>

        <div v-else class="live-objects" :class="{ grid: tab === 'fishable' }">
          <div
            v-for="item in objects"
            :key="item.id"
            class="live-object"
            :class="{ tracked: trackedId === item.id }"
          >
            <SafeImage
              v-if="item.palId"
              :src="palIcon(item.palId)"
              :alt="item.name"
              :fallback-label="item.name"
            />
            <div>
              <strong>{{ item.name }}</strong>
              <small>{{ item.distanceMeters.toFixed(1) }} m</small>
            </div>
            <label
              ><input
                type="checkbox"
                :checked="trackedId === item.id"
                @change="trackedId === item.id ? stopTracking() : trackTarget(item)"
              />
              Track</label
            >
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.live-page {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.live-header,
.live-filters,
.live-tabs,
.live-view-toggle {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}
.live-status,
.view-subtitle {
  margin: 6px 0 0;
  color: #94a3b8;
}
.live-tabs button,
.live-filters button,
.live-filters select,
.live-filters input,
.live-view-toggle button {
  background: #111827;
  color: inherit;
  border: 1px solid #334155;
  border-radius: 8px;
  padding: 6px 10px;
}
.live-tabs button.active,
.live-view-toggle button.active {
  background: #1d4ed8;
  border-color: #1d4ed8;
}
.live-pals {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 10px;
}
.live-pals:not(.compact) {
  grid-template-columns: 1fr;
}
.live-card,
.live-object {
  background: #0f172a;
  border: 1px solid #1e293b;
  border-radius: 10px;
  padding: 10px;
}
.live-card.tracked,
.live-object.tracked {
  border-color: #38bdf8;
}
.live-card header,
.live-object {
  display: flex;
  gap: 8px;
  align-items: center;
}
.live-card img,
.live-object img,
.live-card :deep(img),
.live-object :deep(img),
.live-card :deep(.safe-image),
.live-object :deep(.safe-image) {
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  object-fit: contain;
}
.live-card header div,
.live-object div {
  flex: 1;
  display: flex;
  flex-direction: column;
}
.live-ivs,
.live-tags,
.live-rank {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin: 8px 0 0;
}
.live-tags span {
  background: #1e293b;
  border-radius: 999px;
  padding: 2px 8px;
  font-size: 12px;
}
.live-objects {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.live-objects.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
</style>
