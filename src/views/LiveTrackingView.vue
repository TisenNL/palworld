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
  liveItemIconUrl,
  liveTrackLabel,
  liveTreasureMark,
  priorityLiveTarget,
  uniquePalOptions,
  type LiveTrackingTab,
} from '@/domain/liveTracking'
import { api } from '@/services/api'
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
const trackNearest = ref(false)
const trackedId = ref('')
let tracking = false
let presentLoop = false
let presentTimer: number | undefined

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
    .slice()
    .sort((left, right) => left.distanceMeters - right.distanceMeters)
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
    trackNearest.value = parsed.trackNearest === true || parsed.trackAll === true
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
      trackNearest: trackNearest.value,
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
    await server.startDirectionArrow(
      {
        gameX: item.gameX,
        gameY: item.gameY,
        gameZ: item.gameZ,
        label: liveTrackLabel(item),
      },
      trackNearest.value ? false : undefined,
    )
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
  trackNearest.value = false
  await server.stopDirectionArrow()
}

async function syncTracking(): Promise<void> {
  if (tracking || tab.value === 'eggs') return
  if (priorityLiveTarget(pals.value)) return
  const rows = tab.value === 'pals' ? visiblePals.value : objects.value
  if (trackNearest.value) {
    const nearest = rows[0]
    if (!nearest) {
      if (trackedId.value) {
        trackedId.value = ''
        await server.stopDirectionArrow()
      }
      return
    }
    if (trackedId.value !== nearest.id || !server.directionArrow?.active) await trackTarget(nearest)
    return
  }
  if (trackedId.value && !rows.some((row) => row.id === trackedId.value)) trackedId.value = ''
}

function setTab(next: LiveTrackingTab): void {
  void router.replace({ query: { ...route.query, tab: next } })
}

loadFilters()

watch([query, element, minIv, maxIv, passive, skill, compact, trackNearest], () => {
  saveFilters()
  void syncTracking()
})
function trackedClassName(): string {
  const id = trackedId.value
  if (!id || tab.value === 'pals' || tab.value === 'eggs') return ''
  return (
    objects.value.find((row) => row.id === id)?.className ??
    (state.value?.[tab.value] ?? []).find((row) => row.id === id)?.className ??
    ''
  )
}

function stopPresentPolling(): void {
  presentLoop = false
  window.clearTimeout(presentTimer)
  presentTimer = undefined
}

async function pollPresent(): Promise<void> {
  if (!presentLoop || !trackNearest.value || !trackedId.value) return
  const id = trackedId.value
  try {
    const result = await api.getLiveTrackingPresent(id, trackedClassName())
    if (!presentLoop || trackedId.value !== id) return
    if (result.ok && !result.present) {
      server.forgetLiveTrackId(id)
      await syncTracking()
    }
  } catch {
    // Keep the current target until the next full reading.
  }
  if (presentLoop) presentTimer = window.setTimeout(() => void pollPresent(), 250)
}

function startPresentPolling(): void {
  if (presentLoop) return
  presentLoop = true
  void pollPresent()
}

watch([visiblePals, objects, tab], () => {
  void syncTracking()
})
watch(trackNearest, (enabled, wasEnabled) => {
  if (wasEnabled && !enabled) {
    trackedId.value = ''
    stopPresentPolling()
    void server.stopDirectionArrow()
  }
})
watch([trackNearest, trackedId, tab], () => {
  if (trackNearest.value && trackedId.value && tab.value !== 'eggs') startPresentPolling()
  else stopPresentPolling()
})
watch(
  () => server.directionArrow?.active,
  () => {
    if (trackNearest.value) void syncTracking()
  },
)

onMounted(() => {
  void checklist.ensureBreedData()
  void server.refreshHealth()
  void server.pollDirectionArrow()
  server.startLiveTrackingPolling()
})

onBeforeUnmount(() => {
  stopPresentPolling()
  server.stopDirectionArrowPolling()
})
</script>

<template>
  <div class="content-pane">
    <div class="view-page live-page">
      <header class="live-header">
        <h1 class="view-title">Live tracking</h1>
        <p class="live-status">{{ statusText }}</p>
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
            :placeholder="
              tab === 'treasures'
                ? 'Search resources and treasures…'
                : 'Search pals, skills, or work suitability…'
            "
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
          <label><input v-model="trackNearest" type="checkbox" /> Track nearest</label>
          <button
            v-if="trackedId || server.directionArrow?.active"
            type="button"
            @click="stopTracking"
          >
            Stop arrow
          </button>
        </div>

        <div v-if="tab === 'pals' && compact" class="live-pals compact">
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
                <small
                  >Lv {{ pal.level }} · {{ pal.distanceMeters.toFixed(0) }} m · R{{ pal.rank }} · IV
                  {{ pal.averageIv }}%</small
                >
              </div>
              <label class="live-track"
                ><input
                  type="checkbox"
                  :checked="trackedId === pal.id"
                  @change="trackedId === pal.id ? stopTracking() : trackTarget(pal)"
                />
                Track</label
              >
            </header>
            <p class="live-ivs">
              <span>HP {{ pal.hpIv }}</span>
              <span>ATK {{ pal.attackIv }}</span>
              <span>DEF {{ pal.defenseIv }}</span>
            </p>
            <p class="live-tags">
              <span v-for="item in pal.elements" :key="item">{{ item }}</span>
              <span v-if="pal.lucky">Lucky</span>
              <span v-if="pal.predator">Predator</span>
              <span v-for="item in pal.passives" :key="item.id">{{ item.name }}</span>
            </p>
            <p v-if="pal.skills.length" class="live-skills">
              {{ pal.skills.map((item) => item.name).join(' · ') }}
            </p>
          </article>
        </div>

        <div
          v-else-if="tab === 'pals'"
          class="live-table"
          role="table"
          aria-label="Nearby wild pals"
        >
          <div class="live-row live-row--head" role="row">
            <span>Pal</span>
            <span>Lv</span>
            <span>Dist</span>
            <span>HP</span>
            <span>ATK</span>
            <span>DEF</span>
            <span>IV</span>
            <span>Traits</span>
            <span>Skills</span>
            <span></span>
          </div>
          <div
            v-for="pal in visiblePals"
            :key="pal.id"
            class="live-row"
            :class="{ tracked: trackedId === pal.id, alpha: pal.alpha }"
            role="row"
          >
            <span class="live-identity">
              <SafeImage :src="palIcon(pal.palId)" :alt="pal.name" :fallback-label="pal.name" />
              <span>
                <strong
                  >{{ pal.name }}
                  <span v-if="pal.gender">{{ pal.gender === 'female' ? '♀' : '♂' }}</span></strong
                >
                <small>Rank {{ pal.rank }}</small>
              </span>
            </span>
            <span>{{ pal.level }}</span>
            <span>{{ pal.distanceMeters.toFixed(0) }} m</span>
            <span>{{ pal.hpIv }}</span>
            <span>{{ pal.attackIv }}</span>
            <span>{{ pal.defenseIv }}</span>
            <span>{{ pal.averageIv }}%</span>
            <span class="live-tags">
              <span v-for="item in pal.elements" :key="item">{{ item }}</span>
              <span v-if="pal.lucky">Lucky</span>
              <span v-if="pal.predator">Predator</span>
              <span v-for="item in pal.passives" :key="item.id">{{ item.name }}</span>
            </span>
            <span class="live-skills">{{ pal.skills.map((item) => item.name).join(' · ') }}</span>
            <label class="live-track"
              ><input
                type="checkbox"
                :checked="trackedId === pal.id"
                @change="trackedId === pal.id ? stopTracking() : trackTarget(pal)"
              />
              Track</label
            >
          </div>
        </div>

        <div v-else-if="tab === 'treasures'" class="live-treasures">
          <div class="live-treasure live-treasure--head">
            <span>Target</span>
            <span>Contents</span>
            <span>Distance</span>
            <span></span>
          </div>
          <div
            v-for="item in objects"
            :key="item.id"
            class="live-treasure"
            :class="{ tracked: trackedId === item.id }"
          >
            <strong>
              <span class="live-mark">{{ liveTreasureMark(item.name) }}</span>
              {{ item.name }}
            </strong>
            <div class="live-contents">
              <span v-for="entry in item.contents" :key="`${item.id}-${entry.id}`">
                <SafeImage
                  :src="liveItemIconUrl(entry.id)"
                  :alt="entry.name"
                  :fallback-label="entry.name"
                />
                {{ entry.name }} ×{{ entry.count.toLocaleString('en-US') }}
              </span>
              <span v-if="item.contents.length === 0" class="live-empty">{{ 'Empty' }}</span>
            </div>
            <span>{{ item.distanceMeters.toFixed(1) }} m</span>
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

        <div v-else class="live-objects grid">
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
  gap: 8px;
  width: 100%;
  max-width: none;
  padding: 12px 14px 16px;
  font-size: 12px;
}
.live-header,
.live-filters,
.live-tabs,
.live-view-toggle {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  align-items: center;
}
.live-header .view-title {
  margin: 0;
  font-size: 1.05rem;
  letter-spacing: -0.02em;
}
.live-status {
  margin: 0;
  color: #94a3b8;
  font-size: 12px;
}
.live-tabs button,
.live-filters button,
.live-filters select,
.live-filters input,
.live-view-toggle button,
.live-filters label {
  background: #111827;
  color: inherit;
  border: 1px solid #334155;
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 12px;
}
.live-filters label {
  display: inline-flex;
  gap: 6px;
  align-items: center;
}
.live-tabs button.active,
.live-view-toggle button.active {
  background: #1d4ed8;
  border-color: #1d4ed8;
}
.live-pals {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(196px, 1fr));
  gap: 6px;
}
.live-card,
.live-object {
  background: #0f172a;
  border: 1px solid #1e293b;
  border-radius: 8px;
  padding: 6px 8px;
}
.live-card.tracked,
.live-object.tracked,
.live-row.tracked,
.live-treasure.tracked {
  border-color: #38bdf8;
}
.live-card.alpha,
.live-row.alpha {
  box-shadow: inset 2px 0 0 #f59e0b;
}
.live-card header,
.live-object,
.live-identity {
  display: flex;
  gap: 6px;
  align-items: center;
  min-width: 0;
}
.live-card :deep(.safe-image),
.live-object :deep(.safe-image),
.live-identity :deep(.safe-image),
.live-card :deep(img),
.live-object :deep(img),
.live-identity :deep(img) {
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  object-fit: contain;
}
.live-card header div,
.live-object div,
.live-identity span {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.live-card strong,
.live-object strong,
.live-identity strong,
.live-treasure strong {
  font-size: 12px;
  font-weight: 650;
  line-height: 1.2;
}
.live-card small,
.live-object small,
.live-identity small {
  color: #94a3b8;
  font-size: 11px;
}
.live-track {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  color: #cbd5e1;
  font-size: 11px;
  white-space: nowrap;
}
.live-ivs,
.live-tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin: 5px 0 0;
}
.live-ivs span {
  color: #cbd5e1;
  font-size: 11px;
}
.live-tags span {
  background: #1e293b;
  border-radius: 999px;
  padding: 1px 6px;
  font-size: 10px;
  line-height: 1.4;
}
.live-skills {
  margin: 4px 0 0;
  color: #94a3b8;
  font-size: 10px;
  line-height: 1.3;
}
.live-table {
  display: flex;
  flex-direction: column;
  border: 1px solid #1e293b;
  border-radius: 8px;
  overflow: hidden;
}
.live-row {
  display: grid;
  grid-template-columns:
    minmax(140px, 1.3fr) 36px 52px 36px 40px 40px 42px minmax(120px, 1.2fr) minmax(120px, 1.4fr)
    58px;
  gap: 8px;
  align-items: center;
  padding: 5px 8px;
  border-top: 1px solid #1e293b;
  background: #0f172a;
}
.live-row--head {
  border-top: 0;
  background: #111827;
  color: #94a3b8;
  font-size: 10px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.live-row .live-tags,
.live-row .live-skills {
  margin: 0;
}
.live-objects.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 6px;
}
.live-treasures {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.live-treasure {
  display: grid;
  grid-template-columns: 148px 1fr 68px 58px;
  gap: 8px;
  align-items: center;
  background: #0f172a;
  border: 1px solid #1e293b;
  border-radius: 8px;
  padding: 5px 8px;
}
.live-treasure--head {
  background: transparent;
  border: 0;
  color: #94a3b8;
  padding: 0 8px;
  font-size: 10px;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.live-contents {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
.live-mark {
  display: inline-grid;
  place-items: center;
  width: 18px;
  height: 18px;
  margin-right: 6px;
  border-radius: 4px;
  background: #1e293b;
  color: #e2e8f0;
  font-size: 10px;
}
.live-treasure strong {
  display: flex;
  align-items: center;
}
.live-contents span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  background: #1e293b;
  border-radius: 999px;
  padding: 1px 6px 1px 3px;
  font-size: 11px;
}
.live-contents :deep(.safe-image),
.live-contents :deep(img) {
  width: 16px;
  height: 16px;
  flex: 0 0 16px;
  object-fit: contain;
}
.live-empty {
  color: #94a3b8;
  background: transparent;
}
@media (max-width: 980px) {
  .live-row {
    grid-template-columns: minmax(120px, 1fr) 36px 48px 1fr 58px;
  }
  .live-row span:nth-child(4),
  .live-row span:nth-child(5),
  .live-row span:nth-child(6),
  .live-row span:nth-child(9),
  .live-row--head span:nth-child(4),
  .live-row--head span:nth-child(5),
  .live-row--head span:nth-child(6),
  .live-row--head span:nth-child(9) {
    display: none;
  }
}
</style>
