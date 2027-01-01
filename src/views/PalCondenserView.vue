<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import SafeImage from '@/components/common/SafeImage.vue'
import { palsNeededForFourStars, sumPalsNeededForFourStars } from '@/domain/palCondenser'
import { api } from '@/services/api'
import type { BasePal, BasePalsState } from '@/types/server'
import type { Pal } from '@/types/data'

const state = ref<BasePalsState | null>(null)
const error = ref('')
const loading = ref(false)
const selectedBaseId = ref('')
const selectedIds = ref<string[]>([])
const catalog = ref<Record<string, Pal>>({})

const bases = computed(() => state.value?.bases ?? [])
const selectedBase = computed(
  () => bases.value.find((base) => base.id === selectedBaseId.value) ?? bases.value[0] ?? null,
)
const palsById = computed(() => {
  const map = new Map<string, BasePal & { baseIndex: number }>()
  for (const base of bases.value) {
    for (const pal of base.pals) map.set(pal.instanceId, { ...pal, baseIndex: base.index })
  }
  return map
})
const selectedPals = computed(() =>
  selectedIds.value
    .map((id) => palsById.value.get(id))
    .filter((pal): pal is BasePal & { baseIndex: number } => pal !== undefined),
)
const totalNeeded = computed(() =>
  sumPalsNeededForFourStars(selectedPals.value.map((pal) => pal.stars)),
)
const speciesTotals = computed(() => {
  const groups = new Map<string, { species: string; name: string; icon?: string; count: number; needed: number }>()
  for (const pal of selectedPals.value) {
    const icon = palIcon(pal)
    const current = groups.get(pal.species) ?? {
      species: pal.species,
      name: palName(pal),
      ...(icon ? { icon } : {}),
      count: 0,
      needed: 0,
    }
    current.count += 1
    current.needed += palsNeededForFourStars(pal.stars)
    groups.set(pal.species, current)
  }
  return [...groups.values()]
})

function palName(pal: BasePal): string {
  return catalog.value[pal.species]?.name || pal.species
}

function palIcon(pal: BasePal): string | undefined {
  return catalog.value[pal.species]?.icon
}

function starText(stars: number): string {
  return stars > 0 ? '★'.repeat(stars) : '☆'
}

function togglePal(pal: BasePal): void {
  const index = selectedIds.value.indexOf(pal.instanceId)
  if (index >= 0) selectedIds.value.splice(index, 1)
  else selectedIds.value.push(pal.instanceId)
}

function isSelected(pal: BasePal): boolean {
  return selectedIds.value.includes(pal.instanceId)
}

function clearSelection(): void {
  selectedIds.value = []
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [basesState, breed] = await Promise.all([api.getBasePals(), api.getBreedData()])
    state.value = basesState
    catalog.value = Object.fromEntries(breed.pals.map((pal) => [pal.code, pal]))
    if (!basesState.bases.some((base) => base.id === selectedBaseId.value)) {
      selectedBaseId.value = basesState.bases[0]?.id ?? ''
    }
    const known = new Set(basesState.bases.flatMap((base) => base.pals.map((pal) => pal.instanceId)))
    selectedIds.value = selectedIds.value.filter((id) => known.has(id))
    if (basesState.status !== 'ready') error.value = basesState.error || 'Save unavailable'
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : 'Helper offline'
  } finally {
    loading.value = false
  }
}

onMounted(() => void load())
</script>

<template>
  <section class="content-pane condenser">
    <header class="condenser__header">
      <div>
        <h1>Pal Condenser</h1>
        <p>Select keepers to sum the Pals still needed for 4 stars.</p>
      </div>
      <div class="condenser__actions">
        <button type="button" class="condenser__ghost" :disabled="selectedIds.length === 0" @click="clearSelection">
          Clear
        </button>
        <button type="button" class="primary-btn" :disabled="loading" @click="void load()">
          {{ loading ? 'Reading save…' : 'Refresh save' }}
        </button>
      </div>
    </header>

    <p v-if="error" class="condenser__error">{{ error }}</p>

    <div class="condenser__layout">
      <aside class="condenser__bases">
        <button
          v-for="base in bases"
          :key="base.id"
          type="button"
          class="condenser__base"
          :class="{ active: selectedBase?.id === base.id }"
          @click="selectedBaseId = base.id"
        >
          <strong>Base {{ base.index }}</strong>
          <span>{{ base.pals.length }}</span>
        </button>
      </aside>

      <div class="condenser__pals">
        <p v-if="!selectedBase" class="condenser__empty">No bases in the save.</p>
        <button
          v-for="pal in selectedBase?.pals ?? []"
          :key="pal.instanceId"
          type="button"
          class="condenser__pal"
          :class="{ active: isSelected(pal) }"
          @click="togglePal(pal)"
        >
          <span class="condenser__icon">
            <SafeImage v-if="palIcon(pal)" :src="palIcon(pal)!" :alt="palName(pal)" />
          </span>
          <span class="condenser__pal-name">
            <strong>{{ palName(pal) }}</strong>
            <small>
              <template v-if="pal.alpha">Alpha · </template>
              Lv{{ pal.level }} · {{ starText(pal.stars) }}
              <template v-if="pal.nickname"> · {{ pal.nickname }}</template>
            </small>
          </span>
          <span class="condenser__need">
            <b>{{ palsNeededForFourStars(pal.stars) }}</b>
            <small>left</small>
          </span>
        </button>
      </div>

      <aside class="condenser__sum">
        <div class="condenser__total-card">
          <span>Needed for 4 stars</span>
          <strong>{{ totalNeeded }}</strong>
          <small>{{ selectedPals.length }} selected</small>
        </div>
        <p v-if="selectedPals.length === 0" class="condenser__empty">Select a Pal to add its remaining cost.</p>
        <ul v-else class="condenser__species">
          <li v-for="group in speciesTotals" :key="group.species">
            <span class="condenser__icon">
              <SafeImage v-if="group.icon" :src="group.icon" :alt="group.name" />
            </span>
            <span>
              <strong>{{ group.name }}</strong>
              <small>{{ group.count }} keeper{{ group.count === 1 ? '' : 's' }}</small>
            </span>
            <b>{{ group.needed }}</b>
          </li>
        </ul>
        <ul class="condenser__picked">
          <li v-for="pal in selectedPals" :key="pal.instanceId">
            <span>Base {{ pal.baseIndex }} · {{ palName(pal) }} · {{ starText(pal.stars) }}</span>
            <button type="button" @click="togglePal(pal)">Remove</button>
          </li>
        </ul>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.condenser {
  display: flex;
  flex-direction: column;
  gap: 6px;
  height: 100%;
  padding: 8px 10px;
  overflow: hidden;
}
.condenser__header {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
}
.condenser__header h1 {
  margin: 0;
  font-size: 1.05rem;
}
.condenser__header p,
.condenser__empty,
.condenser__pal-name small,
.condenser__species small,
.condenser__need small,
.condenser__total-card span,
.condenser__total-card small {
  color: #9ca3af;
}
.condenser__header p,
.condenser__empty {
  margin: 2px 0 0;
  font-size: 0.75rem;
}
.condenser__actions {
  display: flex;
  gap: 8px;
}
.condenser__ghost,
.condenser__picked button {
  border: 1px solid #374151;
  background: #111827;
  color: inherit;
  border-radius: 8px;
  padding: 6px 10px;
}
.condenser__error {
  color: #f0a040;
  margin: 0;
}
.condenser__layout {
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) 210px;
  gap: 6px;
  flex: 1;
  min-height: 0;
}
.condenser__bases,
.condenser__pals,
.condenser__sum,
.condenser__species,
.condenser__picked {
  min-height: 0;
}
.condenser__bases,
.condenser__sum {
  display: grid;
  gap: 6px;
  align-content: start;
  overflow: auto;
}
.condenser__pals {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(168px, 1fr));
  grid-auto-rows: 36px;
  gap: 4px;
  align-content: start;
  overflow: auto;
}
.condenser__base,
.condenser__pal,
.condenser__species li,
.condenser__picked li {
  display: flex;
  gap: 6px;
  align-items: center;
  min-width: 0;
  background: #1f2937;
  border: 1px solid #374151;
  border-radius: 6px;
}
.condenser__base,
.condenser__pal {
  width: 100%;
  color: inherit;
  text-align: left;
  padding: 3px 6px;
}
.condenser__pal {
  height: 36px;
}
.condenser__base {
  justify-content: space-between;
}
.condenser__base.active,
.condenser__pal.active {
  border-color: #34d399;
  background: #16352c;
}
.condenser__icon {
  width: 26px;
  height: 26px;
  flex: 0 0 26px;
  overflow: hidden;
  border-radius: 6px;
  background: #111827;
}
.condenser__pal-name,
.condenser__species li > span:nth-child(2) {
  flex: 1;
  min-width: 0;
}
.condenser__pal-name strong,
.condenser__species strong {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.78rem;
  line-height: 1.1;
}
.condenser__pal-name small,
.condenser__species small {
  display: block;
  font-size: 0.66rem;
  line-height: 1.1;
}
.condenser__need {
  display: grid;
  justify-items: end;
  line-height: 1.1;
}
.condenser__need b,
.condenser__species b {
  font-size: 0.85rem;
}
.condenser__total-card {
  display: grid;
  gap: 2px;
  padding: 10px;
  border-radius: 10px;
  background: #13261f;
  border: 1px solid #34d399;
}
.condenser__total-card strong {
  font-size: 1.45rem;
  line-height: 1;
}
.condenser__species,
.condenser__picked {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 6px;
}
.condenser__species li,
.condenser__picked li {
  padding: 6px 8px;
}
.condenser__picked li {
  justify-content: space-between;
  font-size: 0.78rem;
}
.condenser__picked span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
@media (max-width: 900px) {
  .condenser {
    height: auto;
    min-height: 100%;
    overflow: auto;
  }
  .condenser__layout {
    grid-template-columns: 1fr;
  }
}
</style>
