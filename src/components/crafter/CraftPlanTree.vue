<script setup lang="ts">
import SafeImage from '@/components/common/SafeImage.vue'
import type { CraftNode } from '@/domain/itemCraft'

defineProps<{ nodes: CraftNode[] }>()

const fmt = (value: number) => value.toLocaleString('en-US')
</script>

<template>
  <ul class="plan-tree">
    <li v-for="node in nodes" :key="`${node.key}-${node.qty}`" class="plan-node">
      <div class="plan-row" :class="{ raw: !node.craftable, cycle: node.cycle }">
        <span class="plan-icon">
          <SafeImage :src="node.icon ?? ''" :alt="node.name" :fallback-label="node.name" />
        </span>
        <span class="plan-name">{{ node.name }}</span>
        <span class="plan-qty">× {{ fmt(node.qty) }}</span>
        <span v-if="node.cycle" class="plan-tag">Cycle</span>
        <span v-else-if="!node.craftable" class="plan-tag">Raw</span>
        <span v-else class="plan-tag plan-tag--craft">Craft</span>
      </div>
      <CraftPlanTree v-if="node.children.length > 0" :nodes="node.children" />
    </li>
  </ul>
</template>

<style scoped>
.plan-tree {
  margin: 0;
  padding: 0;
  list-style: none;
}
.plan-tree .plan-tree {
  padding-left: 16px;
}
.plan-node + .plan-node {
  margin-top: 2px;
}
.plan-row {
  display: grid;
  grid-template-columns: 22px minmax(0, 1fr) auto auto;
  gap: 8px;
  align-items: center;
  min-height: 28px;
  padding: 2px 6px;
  border-radius: 6px;
}
.plan-row:hover {
  background: rgba(255, 255, 255, 0.04);
}
.plan-icon {
  width: 22px;
  height: 22px;
}
.plan-icon :deep(.safe-image),
.plan-icon :deep(img) {
  width: 22px;
  height: 22px;
  object-fit: contain;
}
.plan-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  font-weight: 650;
}
.plan-qty {
  color: #e2e8f0;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  font-weight: 800;
}
.plan-tag {
  padding: 1px 6px;
  border-radius: 999px;
  background: #1e293b;
  color: #94a3b8;
  font-size: 10px;
  font-weight: 700;
}
.plan-tag--craft {
  background: rgba(34, 211, 238, 0.12);
  color: #67e8f9;
}
.plan-row.raw .plan-name {
  color: #cbd5e1;
  font-weight: 550;
}
.plan-row.cycle .plan-name {
  color: #fbbf24;
}
</style>
