<script setup lang="ts">
import { useToast } from 'primevue/usetoast'
import { ref } from 'vue'

import { useServerHudStore } from '@/stores/serverHud'

const server = useServerHudStore()
const toast = useToast()
const seconds = ref(40)

async function toggle(): Promise<void> {
  if (!server.online) {
    window.location.href = 'palchecklist://start'
    toast.add({
      severity: 'info',
      summary: 'Starting local helper',
      detail: 'Wait a few seconds and try again.',
      life: 4000,
    })
    return
  }
  try {
    if (server.mouseLoopBusy) {
      await server.stopMouseLoop()
      toast.add({ severity: 'info', summary: 'Mouse loop stopped', life: 2500 })
    } else {
      const interval = Math.max(1, Math.round(Number(seconds.value) || 40))
      seconds.value = interval
      await server.startMouseLoop(interval)
      toast.add({
        severity: 'success',
        summary: 'Mouse loop started',
        detail: `Every ${interval}s: focus Palworld, hold RMB, click MMB.`,
        life: 4500,
      })
    }
  } catch {
    toast.add({
      severity: 'error',
      summary: 'Mouse loop unavailable',
      detail: server.error || 'Could not start.',
      life: 4000,
    })
  }
}
</script>

<template>
  <div class="mouse-loop">
    <p class="mouse-loop__hint">
      Repeats right-click then middle-click on the focused Palworld window.
    </p>
    <label class="mouse-loop__field">
      Interval (seconds)
      <input
        v-model.number="seconds"
        type="number"
        class="coords-input"
        min="1"
        max="3600"
        :disabled="server.mouseLoopBusy"
        aria-label="Mouse loop interval (seconds)"
      />
    </label>
    <button
      class="primary-btn mouse-loop__action"
      :class="{ 'icon-btn--danger': server.mouseLoopBusy }"
      type="button"
      @click="void toggle()"
    >
      {{ server.mouseLoopBusy ? 'Stop Mouse Loop' : 'Start Mouse Loop' }}
    </button>
  </div>
</template>

<style scoped>
.mouse-loop {
  display: grid;
  gap: 8px;
}
.mouse-loop__hint {
  margin: 0;
  color: #9aa0c4;
  font-size: 0.72rem;
  line-height: 1.4;
}
.mouse-loop__field {
  display: grid;
  gap: 4px;
  color: #b8bddc;
  font-size: 0.7rem;
}
.mouse-loop__action {
  width: 100%;
  justify-content: center;
}
</style>
