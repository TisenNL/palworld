<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'

import { useHatcheryCollectStore } from '@/stores/hatcheryCollect'

const hatchery = useHatcheryCollectStore()

const statusText = computed(() => {
  if (hatchery.paused) return 'Paused'
  return hatchery.running ? 'Watching' : 'Stopped'
})

const readyText = computed(() => {
  const complete = hatchery.state?.complete ?? 0
  return `${complete}/10 Incubation Complete`
})

onMounted(() => void hatchery.poll())
onBeforeUnmount(() => hatchery.stopPolling())
</script>

<template>
  <div class="hatchery">
    <div class="tools-section-label">Hatchery Collect · {{ statusText }}</div>
    <div v-if="hatchery.error || hatchery.state?.status === 'error'" class="hatchery__alert">
      {{ hatchery.error || hatchery.state?.error }}
    </div>
    <div class="tools-row">
      <button
        class="primary-btn"
        :class="{ 'icon-btn--danger': hatchery.running }"
        style="width: 100%"
        type="button"
        @click="void hatchery.toggle()"
      >
        {{ hatchery.running ? 'Stop Hatchery Collect (F10)' : 'Start Hatchery Loop' }}
      </button>
    </div>
    <div class="hatchery__info">
      <div>{{ readyText }}</div>
      <div>Cycles: {{ hatchery.state?.iterations ?? 0 }}</div>
      <div v-if="hatchery.paused" class="hatchery__warn">{{ hatchery.state?.message }}</div>
      <div v-else-if="hatchery.state?.message">{{ hatchery.state.message }}</div>
    </div>
  </div>
</template>

<style scoped>
.hatchery__info {
  font-size: 0.75rem;
  line-height: 1.4;
  margin: 4px 0;
}
.hatchery__warn {
  color: #f0a040;
}
.hatchery__alert {
  background: rgba(240, 160, 64, 0.15);
  border: 1px solid #f0a040;
  border-radius: 6px;
  color: #f0a040;
  font-size: 0.75rem;
  margin: 4px 0;
  padding: 6px 8px;
}
</style>
