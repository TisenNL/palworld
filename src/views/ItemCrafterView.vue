<script setup lang="ts">
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import { computed, ref, watch } from 'vue'

import SafeImage from '@/components/common/SafeImage.vue'
import type { CraftNode } from '@/domain/itemCraft'
import { useItemCrafterStore } from '@/stores/itemCrafter'

interface RecipeIngredient {
  key: string
  name: string
  qty: number
  craftable: boolean
  icon?: string
}

interface RecipeCard {
  key: string
  name: string
  qty: number
  icon?: string
  ingredients: RecipeIngredient[]
}

const GATHER_KEY = 'palworld:item-crafter:gathered'

const crafter = useItemCrafterStore()
const gathered = ref<Record<string, boolean>>(loadGathered())

const fmt = (value: number) => value.toLocaleString('en-US')
const remainingCount = computed(
  () => crafter.materials.filter((material) => !gathered.value[gatherId(material.key)]).length,
)
const recipes = computed(() => collectRecipes(crafter.plan?.tree ?? []))

function gatherId(materialKey: string): string {
  return `${crafter.itemKey}:${materialKey}`
}

function collectRecipes(nodes: CraftNode[]): RecipeCard[] {
  const cards = new Map<string, RecipeCard>()
  const visit = (node: CraftNode): void => {
    for (const child of node.children) visit(child)
    if (node.craftable && node.children.length > 0) {
      const current = cards.get(node.key)
      if (!current) {
        const card: RecipeCard = {
          key: node.key,
          name: node.name,
          qty: node.qty,
          ingredients: node.children.map((child) => {
            const ingredient: RecipeIngredient = {
              key: child.key,
              name: child.name,
              qty: child.qty,
              craftable: child.craftable,
            }
            if (child.icon) ingredient.icon = child.icon
            return ingredient
          }),
        }
        if (node.icon) card.icon = node.icon
        cards.set(node.key, card)
      } else {
        current.qty += node.qty
        for (const child of node.children) {
          const ingredient = current.ingredients.find((row) => row.key === child.key)
          if (ingredient) ingredient.qty += child.qty
          else {
            const next: RecipeIngredient = {
              key: child.key,
              name: child.name,
              qty: child.qty,
              craftable: child.craftable,
            }
            if (child.icon) next.icon = child.icon
            current.ingredients.push(next)
          }
        }
      }
    }
  }
  for (const node of nodes) visit(node)
  return [...cards.values()]
}

function loadGathered(): Record<string, boolean> {
  try {
    const raw = localStorage.getItem(GATHER_KEY)
    if (!raw) return {}
    const parsed = JSON.parse(raw) as Record<string, unknown>
    return Object.fromEntries(
      Object.entries(parsed).filter((entry): entry is [string, boolean] => entry[1] === true),
    )
  } catch {
    return {}
  }
}

function toggleGathered(materialKey: string): void {
  const id = gatherId(materialKey)
  gathered.value = { ...gathered.value, [id]: !gathered.value[id] }
}

watch(
  gathered,
  (value) => {
    localStorage.setItem(GATHER_KEY, JSON.stringify(value))
  },
  { deep: true },
)
</script>

<template>
  <div class="content-pane ic-pane">
    <div class="ic-wrap">
      <header class="ic-header">
        <div class="title-block">
          <h1>Item Crafter</h1>
          <p v-if="crafter.plan" class="ic-note">
            {{ fmt(crafter.effectiveQuantity) }} × {{ crafter.plan.rootName }}
            <span v-if="crafter.plan.note"> · {{ crafter.plan.note }}</span>
          </p>
        </div>
        <div class="ic-controls">
          <label class="ic-field ic-field--item">
            <span>Item</span>
            <Select
              v-model="crafter.itemKey"
              :options="crafter.options"
              option-label="label"
              option-value="key"
              filter
              placeholder="Search items…"
              aria-label="Item to craft"
              fluid
            />
          </label>
          <label class="ic-field ic-field--qty">
            <span>Quantity</span>
            <InputNumber
              v-model="crafter.quantity"
              :min="1"
              :max="999999"
              :max-fraction-digits="0"
              locale="en"
              input-id="ic-quantity"
              aria-label="Quantity to craft"
              fluid
            />
          </label>
        </div>
      </header>

      <ul v-if="crafter.warnings.length > 0" class="ic-warnings">
        <li v-for="warning in crafter.warnings" :key="warning">{{ warning }}</li>
      </ul>

      <div v-if="crafter.plan" class="ic-board">
        <section class="ic-panel ic-need" aria-label="Materials to gather">
          <div class="ic-panel-head">
            <h2>Need to gather</h2>
            <span>{{ remainingCount }} left · {{ crafter.materials.length }} total</span>
          </div>
          <ul class="need-list">
            <li v-for="material in crafter.materials" :key="material.key">
              <label class="need-row" :class="{ done: gathered[gatherId(material.key)] }">
                <input
                  type="checkbox"
                  :checked="gathered[gatherId(material.key)] === true"
                  @change="toggleGathered(material.key)"
                />
                <span class="need-icon">
                  <SafeImage
                    :src="material.icon ?? ''"
                    :alt="material.name"
                    :fallback-label="material.name"
                  />
                </span>
                <span class="need-name">{{ material.name }}</span>
                <span class="need-qty">{{ fmt(material.total) }}</span>
              </label>
            </li>
          </ul>
        </section>

        <section class="ic-panel ic-plan" aria-label="Crafting steps">
          <div class="ic-panel-head">
            <h2>Crafting steps</h2>
            <span>{{ recipes.length }} recipes</span>
          </div>
          <div class="recipe-grid">
            <article v-for="recipe in recipes" :key="recipe.key" class="recipe-card">
              <header>
                <span class="need-icon">
                  <SafeImage
                    :src="recipe.icon ?? ''"
                    :alt="recipe.name"
                    :fallback-label="recipe.name"
                  />
                </span>
                <strong>{{ recipe.name }}</strong>
                <span>× {{ fmt(recipe.qty) }}</span>
              </header>
              <ul>
                <li v-for="ingredient in recipe.ingredients" :key="ingredient.key">
                  <span class="need-icon">
                    <SafeImage
                      :src="ingredient.icon ?? ''"
                      :alt="ingredient.name"
                      :fallback-label="ingredient.name"
                    />
                  </span>
                  <span>{{ ingredient.name }}</span>
                  <em>{{ fmt(ingredient.qty) }}</em>
                  <small>{{ ingredient.craftable ? 'Craft' : 'Raw' }}</small>
                </li>
              </ul>
            </article>
          </div>
        </section>
      </div>

      <p v-else class="ic-empty">
        {{
          crafter.hasData
            ? 'Select an item to see its crafting plan.'
            : 'No recipe data yet. Run "node scripts/fetch-recipes.mjs" to generate src/data/recipes.json.'
        }}
      </p>
    </div>
  </div>
</template>

<style scoped>
.ic-pane {
  height: 100%;
  overflow: hidden;
}
.ic-wrap {
  display: flex;
  flex-direction: column;
  gap: 6px;
  height: 100%;
  padding: 8px 10px;
  box-sizing: border-box;
  overflow: hidden;
}
.ic-header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.title-block h1 {
  margin: 0;
  font-size: 1.1rem;
  letter-spacing: -0.03em;
}
.ic-note {
  margin: 2px 0 0;
  color: #94a3b8;
  font-size: 12px;
}
.ic-controls {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}
.ic-field {
  display: grid;
  gap: 3px;
}
.ic-field--item {
  width: min(280px, 42vw);
}
.ic-field--qty {
  width: 110px;
}
.ic-field > span {
  color: #94a3b8;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.ic-warnings {
  margin: 0;
  padding: 6px 8px;
  border: 1px solid rgba(251, 191, 36, 0.35);
  border-radius: 8px;
  color: #fbbf24;
  font-size: 12px;
  list-style: none;
}
.ic-board {
  display: grid;
  grid-template-columns: minmax(210px, 250px) minmax(0, 1fr);
  gap: 6px;
  min-height: 0;
  flex: 1;
}
.ic-panel {
  display: flex;
  flex-direction: column;
  min-height: 0;
  border: 1px solid #1e293b;
  border-radius: 10px;
  background: #0b1220;
  overflow: hidden;
}
.ic-panel-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-bottom: 1px solid #1e293b;
}
.ic-panel-head h2 {
  margin: 0;
  font-size: 13px;
}
.ic-panel-head span {
  color: #94a3b8;
  font-size: 11px;
}
.need-list,
.recipe-grid {
  margin: 0;
  padding: 6px;
  overflow: auto;
  min-height: 0;
  flex: 1;
}
.need-list {
  list-style: none;
}
.recipe-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 6px;
  align-content: start;
}
.recipe-card {
  border: 1px solid #1e293b;
  border-radius: 8px;
  background: #0f172a;
  padding: 6px;
}
.recipe-card header,
.recipe-card li {
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr) auto auto;
  gap: 6px;
  align-items: center;
}
.recipe-card header {
  grid-template-columns: 18px minmax(0, 1fr) auto;
  margin-bottom: 4px;
  font-size: 12px;
}
.recipe-card ul {
  margin: 0;
  padding: 0;
  list-style: none;
}
.recipe-card li {
  min-height: 20px;
  color: #cbd5e1;
  font-size: 11px;
}
.recipe-card em,
.recipe-card header span:last-child {
  font-style: normal;
  font-variant-numeric: tabular-nums;
  font-weight: 800;
}
.recipe-card small {
  color: #64748b;
  font-size: 10px;
}
.need-row {
  display: grid;
  grid-template-columns: 14px 18px minmax(0, 1fr) auto;
  gap: 6px;
  align-items: center;
  min-height: 24px;
  padding: 1px 4px;
  border-radius: 6px;
  cursor: pointer;
}
.need-row:hover {
  background: rgba(255, 255, 255, 0.04);
}
.need-row.done {
  opacity: 0.45;
}
.need-row.done .need-name,
.need-row.done .need-qty {
  text-decoration: line-through;
}
.need-icon,
.need-icon :deep(.safe-image),
.need-icon :deep(img) {
  width: 18px;
  height: 18px;
  object-fit: contain;
}
.need-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
}
.need-qty {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  font-weight: 800;
}
.ic-empty {
  color: #94a3b8;
}
@media (max-width: 860px) {
  .ic-board {
    grid-template-columns: 1fr;
    overflow: auto;
  }
  .ic-need {
    max-height: 40vh;
  }
}
</style>
