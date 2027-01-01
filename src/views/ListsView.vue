<script setup lang="ts">
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import ProgressBar from 'primevue/progressbar'
import Select from 'primevue/select'
import VirtualScroller from 'primevue/virtualscroller'
import { useToast } from 'primevue/usetoast'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import CompactPanel from '@/components/layout/CompactPanel.vue'
import { layerGroups } from '@/domain/layers'
import { api } from '@/services/api'
import { useChecklistStore } from '@/stores/checklist'
import { useListGuideStore } from '@/stores/listGuide'
import { usePreferencesStore } from '@/stores/preferences'
import { useServerHudStore } from '@/stores/serverHud'
import {
  checkCategories,
  isSaveSyncCategory,
  progressSchema,
  type CheckCategory,
} from '@/types/progress'
import type { CollectedListsState } from '@/types/server'

const ROW_SIZE = 52
const MIN_CARD_WIDTH = 248

const checklist = useChecklistStore()
const preferences = usePreferencesStore()
const guide = useListGuideStore()
const server = useServerHudStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const query = ref('')

const fileInput = ref<HTMLInputElement | null>(null)
const scroller = ref<InstanceType<typeof VirtualScroller> | null>(null)
const listContent = ref<HTMLElement | null>(null)
const colsPerRow = ref(6)
let colsObserver: ResizeObserver | undefined
const saveProgress = ref<CollectedListsState | null>(null)
const saveProgressError = ref('')
let saveSyncing = false
let saveSyncTimer: number | undefined

const SAVE_CATEGORY_LABELS: Record<CheckCategory, [string, string]> = {
  alphas: ['alpha', 'alphas'],
  bounties: ['bounty', 'bounties'],
  effigies: ['effigy', 'effigies'],
  dungeons: ['dungeon', 'dungeons'],
  towers: ['tower', 'towers'],
  journals: ['journal', 'journals'],
  oilrigs: ['oil rig', 'oil rigs'],
  camps: ['camp', 'camps'],
  collectibles: ['collectible', 'collectibles'],
  travel: ['fast travel', 'fast travel'],
}

const layerId = computed({
  get: () => preferences.values.listBrowseLayer ?? '',
  set: (value: string) => {
    preferences.values.listBrowseLayer = value
  },
})

const group = computed({
  get: () => preferences.values.listBrowseGroup,
  set: (value: string) => {
    if (preferences.values.listBrowseGroup !== value) {
      preferences.values.listBrowseGroup = value
      preferences.values.listBrowseLayer = ''
    }
  },
})

const groupLayers = computed(() =>
  group.value ? checklist.layers.filter((layer) => layer.group === group.value) : checklist.layers,
)

const layerOptions = computed(() => [
  { label: 'All types', value: '' },
  ...groupLayers.value.map((layer) => ({ label: layer.label, value: layer.id })),
])

function layersForGroup(groupId: string) {
  return checklist.layers.filter((layer) => layer.group === groupId)
}

function toggleGroup(groupId: string, event: Event): void {
  const open = (event.currentTarget as HTMLDetailsElement).open
  if (open) group.value = groupId
  else if (group.value === groupId) group.value = ''
}

const filtered = computed(() => {
  const normalized = query.value.trim().toLocaleLowerCase()
  const allowed = new Set(groupLayers.value.map((layer) => layer.id))
  return checklist.entries.filter((item) => {
    if (group.value && !allowed.has(item.layerId)) return false
    if (layerId.value && item.layerId !== layerId.value) return false
    if (
      normalized &&
      !`${item.name ?? ''} ${item.type ?? ''} ${item.layerLabel} ${item.x} ${item.y} ${item.n ?? ''}`
        .toLocaleLowerCase()
        .includes(normalized)
    )
      return false
    return true
  })
})

// Chunks items into row arrays based on the defined number of columns
const chunkedFiltered = computed(() => {
  const chunks = []
  const items = filtered.value
  for (let i = 0; i < items.length; i += colsPerRow.value) {
    chunks.push(items.slice(i, i + colsPerRow.value))
  }
  return chunks
})

const doneCount = computed(
  () => checklist.entries.filter((item) => checklist.isDone(item.storage, item.id)).length,
)

const visibleDoneCount = computed(
  () => filtered.value.filter((item) => checklist.isDone(item.storage, item.id)).length,
)

const progress = computed(() =>
  checklist.entries.length ? (doneCount.value / checklist.entries.length) * 100 : 0,
)

const readSave = computed({
  get: () => preferences.values.listReadSave,
  set: (value: boolean) => {
    preferences.values.listReadSave = value
  },
})

function saveLocked(storage: CheckCategory): boolean {
  return readSave.value && isSaveSyncCategory(storage)
}

function toggleItem(
  storage: CheckCategory,
  id: string,
  done = !checklist.isDone(storage, id),
): void {
  if (saveLocked(storage)) return
  checklist.setDone(storage, id, done)
}

const saveProgressText = computed(() => {
  if (!readSave.value) return 'Save reading off. Mark lists manually.'
  if (saveProgressError.value) return saveProgressError.value
  const state = saveProgress.value
  if (!state) return 'Reading save progress…'
  if (state.status === 'no_save') return 'No Palworld save found'
  if (state.status === 'error') return state.error || 'Could not read the Palworld save'
  const parts = checkCategories
    .map((category) => {
      const count = state.checks[category].length
      const labels = SAVE_CATEGORY_LABELS[category]
      return count ? `${count} ${count === 1 ? labels[0] : labels[1]}` : ''
    })
    .filter(Boolean)
  if (!parts.length) return 'Save read: no collected items in these lists'
  return `Marked from the save: ${parts.join(', ')}`
})

const itemLabel = (item: (typeof filtered.value)[number]): string => {
  return item.name ?? `${item.type ?? item.layerLabel}${item.n ? ` #${item.n}` : ''}`
}

function updateCols(): void {
  const width = listContent.value?.clientWidth ?? 0
  if (width <= 0) return
  colsPerRow.value = Math.max(3, Math.min(6, Math.floor((width - 16) / MIN_CARD_WIDTH)))
}

function syncGuideScope(): void {
  guide.setScope({ group: group.value, layerId: layerId.value, query: query.value })
}

async function setGuideEnabled(enabled: boolean): Promise<void> {
  syncGuideScope()
  if (!enabled) {
    await guide.stop()
    return
  }
  if (!server.online) {
    window.location.href = 'palchecklist://start'
    toast.add({
      severity: 'info',
      summary: 'Starting local helper',
      detail: 'Wait a few seconds and turn Guide to nearest on again.',
      life: 4000,
    })
    return
  }
  await guide.start()
}

function panelOpen(key: string, fallback = true): boolean {
  return preferences.values.sideBlockOpen[key] ?? fallback
}

function setPanelOpen(key: string, value: boolean): void {
  preferences.values.sideBlockOpen[key] = value
}

function toggleSidebar(): void {
  preferences.values.sidebarCollapsed = !preferences.values.sidebarCollapsed
}

function setFiltered(done: boolean): void {
  if (readSave.value) return
  for (const item of filtered.value) toggleItem(item.storage, item.id, done)
}

function goToMap(item: { x: number; y: number }): void {
  void router.push({
    path: '/map',
    query: { x: item.x, y: item.y },
  })
}

function exportProgress(): void {
  const blob = new Blob([JSON.stringify(checklist.exportProgress(), null, 2)], {
    type: 'application/json',
  })
  const anchor = document.createElement('a')
  anchor.href = URL.createObjectURL(blob)
  anchor.download = `palworld-progress-${new Date().toISOString().slice(0, 10)}.json`
  anchor.click()
  URL.revokeObjectURL(anchor.href)
}

async function importProgress(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try {
    checklist.replaceProgress(progressSchema.parse(JSON.parse(await file.text())))
    toast.add({
      severity: 'success',
      summary: 'Progress imported',
      detail: 'Lists and preferences were restored.',
      life: 2800,
    })
  } catch {
    toast.add({
      severity: 'error',
      summary: 'Invalid file',
      detail: 'The file does not contain compatible progress data.',
      life: 3500,
    })
  } finally {
    input.value = ''
  }
}

async function focusRouteItem(): Promise<void> {
  const target = String(route.query.item ?? '')
  if (!target) return
  group.value = ''
  layerId.value = ''
  query.value = ''
  await nextTick()
  const index = filtered.value.findIndex((item) => item.uid === target)
  if (index >= 0) {
    const rowIndex = Math.floor(index / colsPerRow.value)
    scroller.value?.scrollToIndex(rowIndex, 'smooth')
  }
}

async function pollSaveProgress(): Promise<void> {
  if (!saveSyncing) return
  let delay = 15_000
  try {
    if (!checklist.initialized) {
      delay = 400
      return
    }
    if (!readSave.value) return
    const state = await api.getCollectedLists()
    if (!readSave.value) return
    saveProgress.value = state
    saveProgressError.value = ''
    if (state.status === 'ready') checklist.applySaveChecks(state.checks)
  } catch {
    saveProgressError.value = 'Save progress unavailable'
  } finally {
    if (saveSyncing) {
      saveSyncTimer = window.setTimeout(() => void pollSaveProgress(), delay)
    }
  }
}

function startSaveSync(): void {
  if (saveSyncing) return
  saveSyncing = true
  void pollSaveProgress()
}

function stopSaveSync(): void {
  saveSyncing = false
  window.clearTimeout(saveSyncTimer)
}

onMounted(() => {
  void focusRouteItem()
  startSaveSync()
  syncGuideScope()
  if (guide.active) server.startPlayerPositionPolling()
  updateCols()
  if (listContent.value) {
    colsObserver = new ResizeObserver(() => updateCols())
    colsObserver.observe(listContent.value)
  }
})
onBeforeUnmount(() => {
  colsObserver?.disconnect()
  stopSaveSync()
  server.releasePlayerPositionPollingIfIdle(guide.active)
})
watch(
  () => route.query.item,
  () => void focusRouteItem(),
)
watch([group, layerId, query], () => {
  syncGuideScope()
})
watch(
  () => guide.targetUid,
  (uid) => {
    if (!uid) return
    const index = filtered.value.findIndex((item) => item.uid === uid)
    if (index < 0) return
    void nextTick().then(() => {
      scroller.value?.scrollToIndex(Math.floor(index / colsPerRow.value), 'smooth')
    })
  },
)
watch(readSave, (enabled) => {
  if (!enabled) {
    saveProgressError.value = ''
    return
  }
  window.clearTimeout(saveSyncTimer)
  void pollSaveProgress()
})
</script>

<template>
  <div class="workspace lists-view">
    <aside class="sidebar" :aria-hidden="preferences.values.sidebarCollapsed">
      <div class="sidebar-scroll">
        <CompactPanel
          title="Search and filters"
          :open="panelOpen('lists-filters')"
          @update:open="setPanelOpen('lists-filters', $event)"
        >
          <div class="filter-stack">
            <InputText v-model="query" fluid placeholder="Search by name, type, or coordinates…" />
            <Select
              v-model="layerId"
              :options="layerOptions"
              option-label="label"
              option-value="value"
              fluid
              aria-label="Filter by type"
            />
          </div>
        </CompactPanel>

        <CompactPanel
          title="Categories"
          :open="panelOpen('lists-categories')"
          @update:open="setPanelOpen('lists-categories', $event)"
        >
          <div class="category-accordions">
            <details
              v-for="item in layerGroups"
              :key="item.id"
              class="category-section"
              :open="group === item.id"
              @toggle="toggleGroup(item.id, $event)"
            >
              <summary>{{ item.label }}</summary>
              <div class="layer-list">
                <button
                  v-for="layer in layersForGroup(item.id)"
                  :key="layer.id"
                  type="button"
                  class="layer-button"
                  :class="{ active: layerId === layer.id }"
                  @click="layerId = layerId === layer.id ? '' : layer.id"
                >
                  <span class="layer-color" :style="{ background: layer.color }" />
                  <span>{{ layer.label }}</span>
                </button>
              </div>
            </details>
          </div>
        </CompactPanel>

        <CompactPanel
          title="Actions"
          :open="panelOpen('lists-actions', false)"
          @update:open="setPanelOpen('lists-actions', $event)"
        >
          <div class="action-grid">
            <Button
              v-if="!readSave"
              label="Mark visible"
              icon="pi pi-check"
              size="small"
              @click="setFiltered(true)"
            />
            <Button
              v-if="!readSave"
              label="Clear visible"
              icon="pi pi-times"
              size="small"
              severity="secondary"
              @click="setFiltered(false)"
            />
            <Button
              label="Export"
              icon="pi pi-download"
              size="small"
              outlined
              @click="exportProgress"
            />
            <Button
              label="Import"
              icon="pi pi-upload"
              size="small"
              outlined
              @click="fileInput?.click()"
            />
            <input
              ref="fileInput"
              hidden
              type="file"
              accept="application/json"
              @change="importProgress"
            />
          </div>
        </CompactPanel>
      </div>
      <div class="sidebar-footer">
        <span>{{ filtered.length.toLocaleString('en-US') }} visible</span>
        <span
          >{{ doneCount.toLocaleString('en-US') }}/{{
            checklist.entries.length.toLocaleString('en-US')
          }}</span
        >
      </div>
    </aside>

    <button
      type="button"
      class="sidebar-edge-toggle"
      :aria-label="preferences.values.sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'"
      :title="preferences.values.sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'"
      @click="toggleSidebar"
    >
      <i
        :class="preferences.values.sidebarCollapsed ? 'pi pi-angle-right' : 'pi pi-angle-left'"
        aria-hidden="true"
      />
    </button>

    <section ref="listContent" class="content-pane list-content">
      <header class="dashboard-header">
        <div class="header-main">
          <h1 class="view-title">Progress Lists</h1>
          <label class="save-read-option">
            <input v-model="readSave" type="checkbox" />
            Read progress from save
          </label>
          <label class="save-read-option">
            <input
              :checked="guide.active"
              type="checkbox"
              @change="setGuideEnabled(($event.target as HTMLInputElement).checked)"
            />
            Guide to nearest
          </label>
          <p v-if="saveProgressText" class="save-progress-status">{{ saveProgressText }}</p>
          <p v-if="guide.message" class="save-progress-status">{{ guide.message }}</p>
        </div>

        <div class="stats-row">
          <div class="stat-card">
            <span class="stat-label">Overall</span>
            <div class="stat-value">
              <strong>{{ Math.round(progress) }}%</strong>
              <small>{{ doneCount }} / {{ checklist.entries.length }}</small>
            </div>
            <ProgressBar :value="progress" :show-value="false" class="custom-progress" />
          </div>

          <div class="stat-card compact">
            <span class="stat-label">Filter</span>
            <div class="stat-value">
              <strong>{{ visibleDoneCount }} / {{ filtered.length }}</strong>
              <small>done</small>
            </div>
          </div>
        </div>
      </header>

      <div class="grid-scroller-wrapper glass-card">
        <VirtualScroller
          ref="scroller"
          :items="chunkedFiltered"
          :item-size="ROW_SIZE"
          class="list-scroller"
        >
          <template #item="{ item: row }">
            <div class="card-row" :style="{ '--cols': colsPerRow }">
              <div
                v-for="item in row"
                :key="item.uid"
                class="checklist-card"
                :class="{
                  done: checklist.isDone(item.storage, item.id),
                  locked: saveLocked(item.storage),
                  guiding: guide.targetUid === item.uid,
                }"
                :title="`${itemLabel(item)} · ${item.layerLabel} · ${item.x}, ${item.y}`"
                @click="toggleItem(item.storage, item.id)"
              >
                <div class="card-left">
                  <Checkbox
                    :model-value="checklist.isDone(item.storage, item.id)"
                    :disabled="saveLocked(item.storage)"
                    binary
                    @click.stop
                    @update:model-value="toggleItem(item.storage, item.id, Boolean($event))"
                  />
                  <img
                    v-if="item.icon"
                    class="entry-icon"
                    :src="item.icon"
                    alt=""
                    loading="lazy"
                    decoding="async"
                  />
                  <span v-else class="row-color" :style="{ background: item.color }" />
                </div>

                <div class="card-body">
                  <div class="card-title-row">
                    <strong class="item-title">{{ itemLabel(item) }}</strong>
                    <span v-if="item.tag" class="tag-badge">{{ item.tag }}</span>
                  </div>
                  <div class="card-meta-row">
                    <span v-if="!layerId" class="layer-badge">{{ item.layerLabel }}</span>
                    <small class="coords-text">{{ item.x }}, {{ item.y }}</small>
                  </div>
                </div>

                <div class="card-actions" @click.stop>
                  <Button
                    icon="pi pi-compass"
                    severity="secondary"
                    text
                    rounded
                    size="small"
                    title="View on Map"
                    class="map-btn"
                    @click="goToMap(item)"
                  />
                </div>
              </div>

              <div
                v-for="i in colsPerRow - row.length"
                :key="'empty-' + i"
                class="checklist-card empty-spacer"
              />
            </div>
          </template>
        </VirtualScroller>
      </div>
    </section>
  </div>
</template>

<style scoped>
.workspace {
  display: flex;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  position: relative;
}

.sidebar {
  width: var(--sidebar-width, 320px);
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.sidebar[aria-hidden='true'] {
  display: none !important;
  width: 0 !important;
  margin: 0 !important;
  padding: 0 !important;
  border: none !important;
}

.list-content {
  flex: 1 1 auto !important;
  min-width: 0 !important;
  width: 100% !important;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px 10px;
  height: 100%;
  overflow: hidden;
}

.dashboard-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  background: color-mix(in srgb, var(--surface-card, #1e1e2d) 60%, transparent);
  border: 1px solid var(--border, rgba(255, 255, 255, 0.08));
  border-radius: 10px;
  padding: 8px 10px;
}

.header-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  min-width: 0;
}

.header-main .view-title {
  margin: 0;
  font-size: 1.05rem;
  font-weight: 700;
}

.save-read-option {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  color: #c8c8dd;
  font-size: 0.75rem;
  cursor: pointer;
}

.save-read-option input {
  margin: 0;
  accent-color: #3ecf8e;
  cursor: pointer;
}

.save-progress-status {
  margin: 0;
  color: #7777aa;
  font-size: 0.72rem;
}

.stats-row {
  display: flex;
  gap: 8px;
  align-items: stretch;
  flex-shrink: 0;
}

.stat-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  background: color-mix(in srgb, var(--accent, #6c5ce7) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--accent, #6c5ce7) 25%, transparent);
  border-radius: 8px;
  padding: 5px 8px;
  min-width: 132px;
}

.stat-card.compact {
  min-width: 96px;
}

.stat-label {
  font-size: 0.65rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted, #8888aa);
  font-weight: 600;
}

.stat-value {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}

.stat-value strong {
  font-size: 0.95rem;
  font-weight: 800;
}

.stat-value small {
  font-size: 0.7rem;
  color: var(--muted, #8888aa);
}

.custom-progress {
  height: 4px !important;
  margin-top: 2px;
}

.grid-scroller-wrapper {
  flex: 1;
  min-height: 0;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid var(--border, rgba(255, 255, 255, 0.08));
}

/* Force PrimeVue VirtualScroller and internal wrappers to take 100% width */
.list-scroller,
.list-scroller :deep(.p-virtualscroller-content),
.list-scroller :deep(.p-virtualscroller-viewport) {
  width: 100% !important;
  box-sizing: border-box;
}

/* Dynamic CSS Grid row based on the defined column count */
.card-row {
  display: grid;
  grid-template-columns: repeat(var(--cols, 5), minmax(0, 1fr));
  align-items: stretch;
  gap: 6px;
  padding: 3px 8px;
  height: 52px;
  width: 100%;
  box-sizing: border-box;
}

.checklist-card {
  width: 100%;
  height: 100%;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 3px 6px;
  background: color-mix(in srgb, var(--surface-card, #181824) 80%, transparent);
  border: 1px solid var(--border, rgba(255, 255, 255, 0.07));
  border-radius: 8px;
  cursor: pointer;
  transition:
    border-color 140ms ease,
    background 140ms ease;
  position: relative;
  overflow: hidden;
  box-sizing: border-box;
}

.checklist-card.locked {
  cursor: default;
}

.checklist-card.empty-spacer {
  visibility: hidden;
  border: none;
  background: transparent;
  pointer-events: none;
}

.checklist-card:hover {
  border-color: color-mix(in srgb, var(--accent, #6c5ce7) 50%, transparent);
  background: color-mix(in srgb, var(--surface-card, #1e1e2f) 95%, transparent);
}

.checklist-card.done {
  opacity: 0.5;
  background: color-mix(in srgb, var(--surface-card, #12121a) 60%, transparent);
  border-color: transparent;
}

.checklist-card.guiding {
  border-color: #3ecf8e;
  box-shadow: 0 0 0 1px color-mix(in srgb, #3ecf8e 55%, transparent);
}

.card-left {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-shrink: 0;
}

.checklist-card :deep(.p-checkbox),
.checklist-card :deep(.p-checkbox-box) {
  width: 16px;
  height: 16px;
}

.entry-icon {
  width: 22px;
  height: 22px;
  object-fit: contain;
  flex-shrink: 0;
}

.card-body {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 1px;
  min-width: 0;
  flex: 1;
}

.card-title-row,
.card-meta-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.item-title {
  font-size: 0.8rem;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  line-height: 1.2;
  min-width: 0;
}

.tag-badge {
  font-size: 0.62rem;
  padding: 1px 5px;
  border-radius: 4px;
  background: color-mix(in srgb, var(--accent, #6c5ce7) 20%, transparent);
  color: var(--accent, #a29bfe);
  white-space: nowrap;
  flex-shrink: 0;
}

.layer-badge {
  font-size: 0.68rem;
  color: var(--muted, #a0a0c0);
  white-space: nowrap;
  flex-shrink: 0;
}

.coords-text {
  font-size: 0.68rem;
  color: var(--muted, #7777aa);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.card-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.map-btn {
  width: 24px !important;
  height: 24px !important;
  padding: 0 !important;
  opacity: 0.7;
  transition: opacity 140ms;
}

.checklist-card:hover .map-btn {
  opacity: 1;
  color: var(--accent, #6c5ce7) !important;
}

.filter-stack,
.layer-list {
  display: grid;
  gap: 7px;
}

.category-accordions {
  display: grid;
  gap: 5px;
}

.category-section {
  border: 1px solid transparent;
  border-radius: 8px;
}

.category-section[open] {
  border-color: var(--border);
  background: color-mix(in srgb, var(--accent) 6%, transparent);
}

.category-section > summary,
.layer-button {
  display: flex;
  width: 100%;
  min-height: 34px;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 9px;
  border: 1px solid transparent;
  border-radius: 8px;
  color: var(--text);
  text-align: left;
  background: transparent;
  cursor: pointer;
}

.category-section > summary {
  list-style: none;
}

.category-section > summary::-webkit-details-marker {
  display: none;
}

.category-section > summary::after {
  content: '›';
  margin-left: auto;
  font-size: 1.15rem;
  line-height: 1;
  transition: transform 140ms;
}

.category-section[open] > summary::after {
  transform: rotate(90deg);
}

.category-section > summary:hover,
.layer-button:hover,
.layer-button.active {
  border-color: var(--border);
  background: color-mix(in srgb, var(--accent) 10%, transparent);
}

.layer-button {
  justify-content: flex-start;
}

.category-section .layer-list {
  padding: 0 5px 6px;
}

.layer-color,
.row-color {
  flex: 0 0 9px;
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.action-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}

@media (max-width: 900px) {
  .dashboard-header {
    flex-direction: column;
    align-items: stretch;
  }

  .stat-card {
    min-width: 0;
  }
}
</style>
