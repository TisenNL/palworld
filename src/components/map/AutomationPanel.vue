<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import ArenaLoopPanel from '@/components/map/ArenaLoopPanel.vue'
import AutoLoopPanel from '@/components/map/AutoLoopPanel.vue'
import HatcheryCollectPanel from '@/components/map/HatcheryCollectPanel.vue'
import MouseLoopPanel from '@/components/map/MouseLoopPanel.vue'
import { useArenaLoopStore } from '@/stores/arenaLoop'
import { useAutoLoopStore } from '@/stores/autoLoop'
import { useHatcheryCollectStore } from '@/stores/hatcheryCollect'
import { useServerHudStore } from '@/stores/serverHud'

type AutomationId = 'mouse' | 'auto' | 'hatchery' | 'arena'

const STORAGE_KEY = 'palworld:map:automation'
const OPTIONS: Array<{ id: AutomationId; label: string; hint: string }> = [
  { id: 'mouse', label: 'Mouse Loop', hint: 'Repeat clicks on a timer' },
  { id: 'auto', label: 'Auto Loop', hint: 'Catch and reset cycle' },
  { id: 'hatchery', label: 'Hatchery Collect', hint: 'Collect hatched eggs' },
  { id: 'arena', label: 'Arena Loop', hint: 'Repeat arena fights' },
]

const server = useServerHudStore()
const autoLoop = useAutoLoopStore()
const hatchery = useHatcheryCollectStore()
const arena = useArenaLoopStore()

const selected = ref<AutomationId>(readStored())

function readStored(): AutomationId {
  const raw = localStorage.getItem(STORAGE_KEY)
  return OPTIONS.some((option) => option.id === raw) ? (raw as AutomationId) : 'mouse'
}

const runningId = computed<AutomationId | null>(() => {
  if (server.mouseLoopBusy) return 'mouse'
  if (autoLoop.running || autoLoop.calibrating) return 'auto'
  if (hatchery.running) return 'hatchery'
  if (arena.running) return 'arena'
  return null
})

const runningLabel = computed(
  () => OPTIONS.find((option) => option.id === runningId.value)?.label ?? '',
)
const selectedHint = computed(
  () => OPTIONS.find((option) => option.id === selected.value)?.hint ?? '',
)
const paused = computed(() => autoLoop.paused || hatchery.paused || arena.paused)
const statusLabel = computed(() => {
  if (paused.value) return 'Paused'
  if (autoLoop.calibrating) return 'Calibrating'
  return runningId.value ? 'Running' : 'Idle'
})
const blocked = computed(() => runningId.value !== null && runningId.value !== selected.value)

watch(selected, (value) => {
  localStorage.setItem(STORAGE_KEY, value)
})
</script>

<template>
  <section class="automation" aria-label="Automation">
    <header class="automation__header">
      <div>
        <div class="automation__title">Automation</div>
        <div class="automation__hint">{{ selectedHint }}</div>
      </div>
      <span class="automation__status" :class="{ 'automation__status--on': runningId }">
        {{ statusLabel }}
      </span>
    </header>

    <label class="automation__picker">
      Feature
      <select v-model="selected" class="automation__select" aria-label="Automation feature">
        <option v-for="option in OPTIONS" :key="option.id" :value="option.id">
          {{ option.label }}{{ runningId === option.id ? ' · running' : '' }}
        </option>
      </select>
    </label>

    <p v-if="blocked" class="automation__blocked">
      {{ runningLabel }} is running. Open it to stop before starting another.
    </p>

    <div class="automation__body" :class="{ 'automation__body--blocked': blocked }">
      <MouseLoopPanel v-show="selected === 'mouse'" />
      <AutoLoopPanel v-show="selected === 'auto'" />
      <HatcheryCollectPanel v-show="selected === 'hatchery'" />
      <ArenaLoopPanel v-show="selected === 'arena'" />
    </div>
  </section>
</template>

<style scoped>
.automation {
  display: grid;
  gap: 8px;
  padding: 10px;
  border: 1px solid #32324a;
  border-radius: 12px;
  background: linear-gradient(180deg, #1b1b30 0%, #141422 100%);
  box-shadow: inset 0 1px 0 rgb(255 255 255 / 0.04);
}
.automation__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}
.automation__title {
  color: #ececff;
  font-size: 0.78rem;
  font-weight: 750;
}
.automation__hint {
  margin-top: 2px;
  color: #8d93b8;
  font-size: 0.68rem;
}
.automation__status {
  padding: 2px 7px;
  border-radius: 999px;
  background: #242438;
  color: #9aa0c4;
  font-size: 0.64rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.automation__status--on {
  background: rgb(52 211 153 / 0.16);
  color: #6ee7b7;
}
.automation__picker {
  display: grid;
  gap: 4px;
  color: #b8bddc;
  font-size: 0.68rem;
}
.automation__select {
  width: 100%;
  padding: 7px 8px;
  border: 1px solid #3c3c58;
  border-radius: 8px;
  background: #10101c;
  color: #ececff;
  font-size: 0.75rem;
}
.automation__select:focus {
  outline: none;
  border-color: #6c5ce7;
}
.automation__blocked {
  margin: 0;
  padding: 6px 8px;
  border: 1px solid rgb(240 160 64 / 0.45);
  border-radius: 8px;
  background: rgb(240 160 64 / 0.12);
  color: #f0c27a;
  font-size: 0.7rem;
  line-height: 1.35;
}
.automation__body {
  padding-top: 2px;
}
.automation__body--blocked {
  opacity: 0.55;
  pointer-events: none;
}
.automation :deep(.primary-btn) {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  padding: 8px 10px;
  border: none;
  border-radius: 8px;
  background: #6c5ce7;
  color: #fff;
  font-size: 0.74rem;
  font-weight: 700;
  cursor: pointer;
}
.automation :deep(.primary-btn:hover) {
  background: #7d6ef0;
}
.automation :deep(.primary-btn:disabled) {
  opacity: 0.4;
  cursor: not-allowed;
}
.automation :deep(.primary-btn.icon-btn--danger) {
  background: #b4233a;
}
.automation :deep(.coords-input) {
  width: 100%;
  padding: 6px 8px;
  border: 1px solid #3c3c58;
  border-radius: 8px;
  background: #10101c;
  color: #ececff;
  font-size: 0.72rem;
}
.automation :deep(.tools-row) {
  display: grid;
  gap: 6px;
}
</style>
