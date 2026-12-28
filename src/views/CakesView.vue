<script setup lang="ts">
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputNumber from 'primevue/inputnumber'
import { useToast } from 'primevue/usetoast'
import { computed, ref, watch } from 'vue'

import { useCakeStore } from '@/stores/cake'
import type { CakeKey } from '@/domain/cakes'

const cake = useCakeStore()
const toast = useToast()

const recipeMeta: Record<string, { tint: string; blurb: string; icon: string }> = {
  cake: { tint: '#fb7185', blurb: 'Classic ranch staple', icon: '/cake-icons/cake.webp' },
  mushroom: {
    tint: '#a3e635',
    blurb: 'Earthy dungeon bake',
    icon: '/cake-icons/mushroom.webp',
  },
  vegetable: { tint: '#4ade80', blurb: 'Garden fresh batch', icon: '/cake-icons/vegetable.webp' },
  extravagant: {
    tint: '#c084fc',
    blurb: 'Luxury veggie crown',
    icon: '/cake-icons/extravagant.webp',
  },
  special: { tint: '#fbbf24', blurb: 'Festival centerpiece', icon: '/cake-icons/special.webp' },
}

const ingredientTint: Record<CakeKey, string> = {
  berry: '#fb7185',
  milk: '#e2e8f0',
  egg: '#fde68a',
  mushroom: '#a3e635',
  cavern: '#86efac',
  tomato: '#f87171',
  lettuce: '#4ade80',
  cotton: '#f9a8d4',
  potato: '#fcd34d',
  onion: '#fdba74',
  carrot: '#fb923c',
  caramel: '#f59e0b',
  mammorest: '#f87171',
  wheat: '#fbbf24',
  flour: '#e7e5e4',
  honey: '#f59e0b',
}

const ingredientIcon: Record<CakeKey, string> = {
  berry: '/ingredient-icons/berry.webp',
  milk: '/ingredient-icons/milk.webp',
  egg: '/ingredient-icons/egg.webp',
  tomato: '/ingredient-icons/tomato.webp',
  lettuce: '/ingredient-icons/lettuce.webp',
  mushroom: '/ingredient-icons/mushroom.webp',
  cavern: '/ingredient-icons/cavern.webp',
  cotton: '/ingredient-icons/cotton.webp',
  potato: '/ingredient-icons/potato.webp',
  onion: '/ingredient-icons/onion.webp',
  carrot: '/ingredient-icons/carrot.webp',
  caramel: '/ingredient-icons/caramel.webp',
  mammorest: '/ingredient-icons/mammorest.webp',
  wheat: '/ingredient-icons/wheat.webp',
  flour: '/ingredient-icons/flour.webp',
  honey: '/ingredient-icons/honey.webp',
}

interface MaterialCard {
  key: CakeKey
  label: string
  tint: string
  icon: string
  badge: string
  priceKey?: CakeKey
  stockKey?: CakeKey
  buy?: number
  subtotal?: number
  per?: number
}

const materials = computed<MaterialCard[]>(() => {
  const cards: MaterialCard[] = cake.recipe.ingredients.map((item) => {
    const buy = cake.result.purchases[item.key] ?? 0
    const price = cake.prices[item.price]
    return {
      key: item.key,
      label: item.label,
      tint: ingredientTint[item.key] ?? '#67e8f9',
      icon: ingredientIcon[item.key] ?? '/ingredient-icons/berry.webp',
      badge: `${item.per} / cake`,
      priceKey: item.price,
      stockKey: item.stock,
      buy,
      subtotal: price * buy,
      per: item.per,
    }
  })
  const wheatBuy = cake.result.purchases.wheat ?? 0
  cards.push({
    key: 'wheat',
    label: 'Wheat',
    tint: ingredientTint.wheat,
    icon: ingredientIcon.wheat,
    badge: 'to mill for batch',
    priceKey: 'wheat',
    stockKey: 'wheat',
    buy: wheatBuy,
    subtotal: cake.prices.wheat * wheatBuy,
  })
  cards.push({
    key: 'flour',
    label: 'Flour',
    tint: ingredientTint.flour,
    icon: ingredientIcon.flour,
    badge: `${cake.recipe.flourPer} / cake`,
    stockKey: 'flour',
    per: cake.recipe.flourPer,
  })
  if (cake.recipe.honeyPer > 0) {
    cards.push({
      key: 'honey',
      label: 'Honey',
      tint: ingredientTint.honey,
      icon: ingredientIcon.honey,
      badge: `${cake.recipe.honeyPer} / cake`,
      stockKey: 'honey',
      per: cake.recipe.honeyPer,
    })
  }
  return cards
})

const activeMeta = computed(
  () =>
    recipeMeta[cake.recipeId] ?? {
      tint: '#fbbf24',
      blurb: cake.recipe.label,
      icon: '/cake-icons/cake.webp',
    },
)

const fillRatio = computed(() => {
  if (cake.result.maximum <= 0) return 0
  return Math.min(1, cake.result.amount / Math.max(cake.result.maximum, 1))
})

const fmt = (n: number) => n.toLocaleString('en-US')

const purchaseOpen = ref(false)
const purchaseKey = ref<CakeKey | null>(null)
const purchaseQuantity = ref<number | null>(null)
const purchaseError = ref('')
const purchaseInput = ref<HTMLInputElement | null>(null)
const purchaseStale = ref(false)

const purchaseCard = computed(() => materials.value.find((card) => card.key === purchaseKey.value))
const suggestedQuantity = computed(() =>
  purchaseKey.value ? Math.ceil(cake.result.purchases[purchaseKey.value] ?? 0) : 0,
)
const targetQuantity = computed(() =>
  purchaseKey.value ? Math.ceil(cake.targetPurchase[purchaseKey.value] ?? 0) : 0,
)
const purchasePreview = computed(() =>
  purchaseKey.value
    ? cake.previewIngredientPurchase(purchaseKey.value, purchaseQuantity.value)
    : null,
)
const undoLabel = computed(() => {
  const last = cake.lastIngredientPurchase
  if (!last) return ''
  if (last.key === 'wheat') return 'Wheat'
  for (const recipe of cake.recipes) {
    const item = recipe.ingredients.find((entry) => entry.key === last.key)
    if (item) return item.label
  }
  return last.key
})

function openIngredientPurchase(card: MaterialCard, event: MouseEvent): void {
  if (!card.priceKey || event.detail > 1) return
  purchaseKey.value = card.key
  const suggested = Math.ceil(card.buy ?? 0)
  purchaseQuantity.value = suggested > 0 ? suggested : null
  purchaseError.value = ''
  purchaseStale.value = false
  purchaseOpen.value = true
}

watch(
  () => {
    const preview = purchasePreview.value
    if (!purchaseOpen.value || !preview) return ''
    return JSON.stringify([preview.stockBefore, preview.goldBefore, cake.prices[preview.priceKey]])
  },
  (current, previous) => {
    if (purchaseOpen.value && previous && current !== previous) purchaseStale.value = true
  },
  { flush: 'sync' },
)

function reviewUpdatedPurchase(useSuggestion: boolean): void {
  if (useSuggestion) {
    purchaseQuantity.value = suggestedQuantity.value > 0 ? suggestedQuantity.value : null
  }
  purchaseError.value = ''
  purchaseStale.value = false
}

function setPurchaseQuantity(quantity: number): void {
  purchaseQuantity.value = quantity
  purchaseError.value = ''
}

function onPurchaseInput(event: Event): void {
  const input = event.target as HTMLInputElement
  purchaseError.value = ''
  if (input.validity.badInput) purchaseQuantity.value = Number.NaN
  else purchaseQuantity.value = input.value === '' ? null : Number(input.value)
}

function focusPurchaseInput(): void {
  purchaseInput.value?.focus()
  purchaseInput.value?.select()
}

function closeIngredientPurchase(): void {
  purchaseOpen.value = false
  purchaseError.value = ''
}

function confirmIngredientPurchase(event?: Event): void {
  if (!purchaseOpen.value || !purchaseKey.value || purchaseStale.value) return
  if (event instanceof MouseEvent && event.detail > 1) return
  const key = purchaseKey.value
  const quantity = purchaseQuantity.value
  const label = purchaseCard.value?.label ?? key
  const cost = purchasePreview.value?.cost ?? 0
  // Fecha antes de alterar o estado para não tratar a própria compra como mudança externa.
  closeIngredientPurchase()
  const error = cake.applyIngredientPurchase(key, quantity)
  if (error) {
    purchaseOpen.value = true
    purchaseError.value = error
    return
  }
  toast.add({
    severity: 'success',
    summary: 'Purchase applied',
    detail: `${fmt(quantity ?? 0)} ${label} added to stock for ${fmt(cost)} gold.`,
    life: 2500,
  })
}

function undoIngredientPurchase(): void {
  const label = undoLabel.value
  if (cake.undoIngredientPurchase()) {
    toast.add({
      severity: 'info',
      summary: 'Purchase undone',
      detail: `${label} stock and available gold were restored.`,
      life: 2500,
    })
  }
}

watch(
  () => cake.recipeId,
  () => closeIngredientPurchase(),
)

function applyPurchase(): void {
  if (cake.result.amount <= 0) {
    toast.add({
      severity: 'info',
      summary: 'Nothing to apply',
      detail: 'Enter enough gold or inventory to produce cakes.',
      life: 2500,
    })
    return
  }
  cake.applyPurchase()
  toast.add({
    severity: 'success',
    summary: 'Purchase applied',
    detail: 'Inventory and available gold were updated.',
    life: 2500,
  })
}
</script>

<template>
  <div class="content-pane cakes-pane">
    <div class="cakes-scene" :style="{ '--cake-tint': activeMeta.tint }">
      <div class="scene-glow" aria-hidden="true" />

      <header class="scene-top">
        <div class="title-block">
          <h1>Cake calculator</h1>
        </div>
        <nav class="recipe-rail" aria-label="Recipes">
          <button
            v-for="item in cake.recipes"
            :key="item.id"
            type="button"
            class="recipe-tile"
            :class="{ active: cake.recipeId === item.id }"
            :style="{ '--tile-tint': recipeMeta[item.id]?.tint ?? '#fbbf24' }"
            :title="`${item.label} — ${recipeMeta[item.id]?.blurb ?? ''}`"
            :aria-pressed="cake.recipeId === item.id"
            @click="cake.recipeId = item.id"
          >
            <span class="tile-swatch" />
            <span class="tile-copy">
              <strong>{{ item.label }}</strong>
            </span>
          </button>
        </nav>
        <div class="top-actions">
          <Button
            label="Reset prices"
            icon="pi pi-refresh"
            severity="secondary"
            text
            size="small"
            @click="cake.resetPrices"
          />
          <Button
            label="Apply purchase"
            icon="pi pi-check"
            size="small"
            class="apply-btn"
            @click="applyPurchase"
          />
        </div>
      </header>

      <div class="scene-body">
        <section class="hero-card">
          <div class="hero-copy">
            <div class="hero-summary">
              <div class="hero-result">
                <p class="hero-kicker">{{ activeMeta.blurb }}</p>
                <div class="hero-count">
                  <strong>{{ fmt(cake.result.amount) }}</strong>
                  <span>cakes ready</span>
                </div>
              </div>
              <div class="cake-art" aria-hidden="true">
                <img :src="activeMeta.icon" :alt="`${cake.recipe.label} icon`" />
              </div>
            </div>
            <div class="hero-meter">
              <div class="hero-meter-fill" :style="{ width: `${fillRatio * 100}%` }" />
            </div>
            <p class="hero-cap">
              Maximum with current gold & stock:
              <b>{{ fmt(cake.result.maximum) }}</b>
            </p>
            <p v-if="cake.target > 0" class="hero-cap">
              Missing for target:
              <b>{{ fmt(cake.result.shortfall) }} cakes</b>
            </p>
            <p v-if="cake.target > 0" class="hero-cap">
              Wheat to mill for target:
              <b>{{ fmt(cake.result.wheatNeeded) }}</b>
            </p>
            <p class="hero-note" :title="cake.recipe.note">{{ cake.recipe.note }}</p>
          </div>

          <div class="hero-inputs">
            <label class="soft-field">
              <span>Gold on hand</span>
              <InputNumber v-model="cake.gold" :min="0" fluid />
            </label>
            <label class="soft-field">
              <span>Target batch</span>
              <InputNumber v-model="cake.target" :min="0" fluid />
            </label>
          </div>

          <div class="hero-stats">
            <div>
              <span>Spent</span>
              <strong>{{ fmt(cake.result.spent) }}</strong>
            </div>
            <div>
              <span>Left</span>
              <strong>{{ fmt(cake.result.remaining) }}</strong>
            </div>
            <div>
              <span>Unit</span>
              <strong>{{ fmt(cake.result.unitCost) }}</strong>
            </div>
          </div>
        </section>

        <section class="market">
          <div class="market-head">
            <div class="market-title">
              <h2>Market tray</h2>
              <p>Tune prices and pantry — buys update live.</p>
            </div>
            <div v-if="cake.lastIngredientPurchase" class="undo-purchase" role="status">
              <span> Bought {{ fmt(cake.lastIngredientPurchase.quantity) }} {{ undoLabel }} </span>
              <Button
                label="Undo"
                icon="pi pi-undo"
                severity="secondary"
                text
                size="small"
                aria-label="Undo last ingredient purchase"
                @click="undoIngredientPurchase"
              />
            </div>
          </div>

          <div class="market-grid">
            <article
              v-for="card in materials"
              :key="card.key"
              class="ingredient-card"
              :class="{ buying: (card.buy ?? 0) > 0 }"
              :style="{ '--item-tint': card.tint }"
            >
              <header>
                <span class="item-blob">
                  <img :src="card.icon" :alt="`${card.label} icon`" />
                </span>
                <div>
                  <strong :title="card.label">{{ card.label }}</strong>
                  <small>{{ card.badge }}</small>
                </div>
                <span v-if="(card.buy ?? 0) > 0" class="buy-pill">+{{ fmt(card.buy!) }}</span>
              </header>

              <div class="item-fields">
                <label v-if="card.priceKey">
                  <span>Price</span>
                  <InputNumber v-model="cake.prices[card.priceKey]" :min="0" fluid />
                </label>
                <label v-if="card.stockKey">
                  <span>Stock</span>
                  <InputNumber v-model="cake.stock[card.stockKey]" :min="0" fluid />
                </label>
              </div>

              <footer v-if="card.subtotal != null">
                <div class="item-subtotal" :title="`Subtotal: ${fmt(card.subtotal)} gold`">
                  <span>Subtotal</span>
                  <strong>{{ fmt(card.subtotal) }}</strong>
                </div>
                <button
                  v-if="card.priceKey"
                  type="button"
                  class="ingredient-apply"
                  :aria-label="`Apply purchase for ${card.label}`"
                  aria-haspopup="dialog"
                  @click="openIngredientPurchase(card, $event)"
                >
                  <i class="pi pi-shopping-cart" aria-hidden="true" />
                  Apply purchase
                </button>
              </footer>
              <footer v-else class="derived-footer">
                <span v-if="card.key === 'flour'">Milled from Wheat · 3 Wheat = 1 Flour</span>
                <span v-else>Collected from your pantry</span>
              </footer>
            </article>
          </div>
        </section>
      </div>

      <Dialog
        v-if="purchaseKey"
        :visible="purchaseOpen"
        modal
        class="cake-purchase-dialog"
        append-to="body"
        :draggable="false"
        :header="`Apply purchase — ${purchaseCard?.label ?? ''}`"
        :style="{ width: '28rem', maxWidth: 'calc(100vw - 1.5rem)' }"
        @update:visible="
          (visible: boolean) => {
            if (!visible) closeIngredientPurchase()
          }
        "
        @show="focusPurchaseInput"
      >
        <form
          v-if="purchaseCard && purchasePreview"
          id="ingredient-purchase-form"
          class="purchase-form"
          novalidate
          @submit.prevent="confirmIngredientPurchase()"
        >
          <div class="purchase-item">
            <span class="item-blob" :style="{ '--item-tint': purchaseCard.tint }">
              <img :src="purchaseCard.icon" :alt="`${purchaseCard.label} icon`" />
            </span>
            <div>
              <strong>{{ purchaseCard.label }}</strong>
              <small
                >{{ fmt(cake.prices[purchaseCard.priceKey ?? purchaseCard.key]) }} gold each</small
              >
            </div>
          </div>

          <div class="purchase-quantity">
            <label for="ingredient-purchase-quantity">Quantity</label>
            <input
              id="ingredient-purchase-quantity"
              ref="purchaseInput"
              :value="
                purchaseQuantity !== null && Number.isFinite(purchaseQuantity)
                  ? purchaseQuantity
                  : ''
              "
              type="number"
              inputmode="numeric"
              min="1"
              step="1"
              placeholder="Enter quantity"
              :aria-invalid="Boolean(purchasePreview.error)"
              aria-describedby="ingredient-purchase-message"
              @input="onPurchaseInput"
            />
          </div>

          <div class="purchase-shortcuts">
            <button
              type="button"
              :disabled="suggestedQuantity <= 0"
              @click="setPurchaseQuantity(suggestedQuantity)"
            >
              Suggested: {{ fmt(suggestedQuantity) }}
            </button>
            <button
              v-if="cake.target > 0"
              type="button"
              :disabled="targetQuantity <= 0"
              @click="setPurchaseQuantity(targetQuantity)"
            >
              Missing for target: {{ fmt(targetQuantity) }}
            </button>
          </div>

          <dl class="purchase-summary">
            <div>
              <dt>Total cost</dt>
              <dd>
                {{ Number.isFinite(purchasePreview.cost) ? fmt(purchasePreview.cost) : '—' }} gold
              </dd>
            </div>
            <div>
              <dt>Stock</dt>
              <dd>
                {{ fmt(purchasePreview.stockBefore) }} →
                {{
                  Number.isFinite(purchasePreview.stockAfter)
                    ? fmt(purchasePreview.stockAfter)
                    : '—'
                }}
              </dd>
            </div>
            <div>
              <dt>Gold</dt>
              <dd>
                {{ fmt(purchasePreview.goldBefore) }} →
                {{
                  Number.isFinite(purchasePreview.goldAfter) ? fmt(purchasePreview.goldAfter) : '—'
                }}
              </dd>
            </div>
          </dl>

          <p v-if="purchaseKey === 'wheat'" class="purchase-note">
            Wheat is added to your Wheat stock. Use the main Apply purchase button to mill it into
            Flour.
          </p>
          <div v-if="purchaseStale" class="purchase-warning" role="alert">
            <p>
              Inventory, gold, or price changed while this window was open. Review the updated
              values before confirming.
            </p>
            <div class="purchase-shortcuts">
              <button type="button" @click="reviewUpdatedPurchase(true)">
                Use updated suggestion
              </button>
              <button type="button" @click="reviewUpdatedPurchase(false)">
                Keep entered quantity
              </button>
            </div>
          </div>
          <p id="ingredient-purchase-message" class="purchase-error" aria-live="polite">
            {{ purchaseError || purchasePreview.error }}
          </p>
        </form>
        <template #footer>
          <Button label="Cancel" severity="secondary" text @click="closeIngredientPurchase" />
          <Button
            label="Confirm purchase"
            icon="pi pi-check"
            :disabled="purchaseStale || !purchasePreview || Boolean(purchasePreview.error)"
            @click="confirmIngredientPurchase($event)"
          />
        </template>
      </Dialog>
    </div>
  </div>
</template>

<style scoped>
.cakes-pane {
  height: 100%;
  overflow: hidden;
}

:global(.app-main > .content-pane.cakes-pane) {
  overflow: hidden;
}

.cakes-scene {
  --pad-y: 10px;
  --pad-x: 16px;
  --ink: clamp(0.72rem, 1.35vmin, 0.88rem);
  position: relative;
  display: grid;
  gap: var(--gap);
  box-sizing: border-box;
  width: 100%;
  height: 100%;
  max-height: 100%;
  margin: 0;
  isolation: isolate;
  overflow: hidden;
  --gap: 10px;
  --radius: 14px;
  --card-pad: 12px;
  grid-template-rows: auto minmax(0, 1fr);
  padding: 10px 16px;
}

.scene-glow {
  position: absolute;
  inset: -10% 10% auto;
  height: 280px;
  background:
    radial-gradient(
      ellipse at 30% 40%,
      color-mix(in srgb, var(--cake-tint) 28%, transparent),
      transparent 55%
    ),
    radial-gradient(ellipse at 75% 20%, rgba(251, 191, 36, 0.16), transparent 50%);
  filter: blur(8px);
  pointer-events: none;
  z-index: -1;
}

.scene-top {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 12px;
  min-width: 0;
}

.title-block h1 {
  letter-spacing: -0.04em;
  margin: 0;
  font-size: 1.3rem;
  line-height: 1.2;
  white-space: nowrap;
}

.top-actions {
  display: flex;
  gap: 6px;
}

.apply-btn {
  border: none !important;
  background: linear-gradient(
    135deg,
    color-mix(in srgb, var(--cake-tint) 85%, #fff),
    var(--cake-tint)
  ) !important;
  color: #1a1020 !important;
  font-weight: 750 !important;
  box-shadow: 0 8px 20px color-mix(in srgb, var(--cake-tint) 35%, transparent);
}

.recipe-rail {
  grid-template-columns: repeat(5, minmax(0, 1fr));
  display: flex;
  flex: 1 1 auto;
  gap: 6px;
  min-width: 0;
}

.recipe-tile {
  grid-template-columns: 12px minmax(0, 1fr);
  align-items: center;
  min-width: 0;
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--tile-tint) 28%, var(--border));
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: color-mix(in srgb, #0b1220 86%, var(--tile-tint));
  transition:
    transform 0.15s ease,
    border-color 0.15s ease,
    box-shadow 0.15s ease;
  display: flex;
  flex: 1 1 auto;
  gap: 6px;
  min-height: 36px;
  padding: 4px 8px;
  border-radius: 9px;
  font: inherit;
}

.recipe-tile:hover {
  border-color: color-mix(in srgb, var(--tile-tint) 55%, var(--border));
  transform: none;
}

.recipe-tile.active {
  background: linear-gradient(
    145deg,
    color-mix(in srgb, var(--tile-tint) 35%, #0b1220),
    color-mix(in srgb, var(--tile-tint) 12%, #0b1220)
  );
  box-shadow:
    0 10px 24px color-mix(in srgb, var(--tile-tint) 22%, transparent),
    inset 0 1px 0 rgba(255, 255, 255, 0.08);
  border-color: color-mix(in srgb, var(--tile-tint) 75%, transparent);
}

.tile-swatch {
  border-radius: 999px;
  background: linear-gradient(180deg, #fff8, var(--tile-tint));
  box-shadow: 0 0 12px color-mix(in srgb, var(--tile-tint) 45%, transparent);
  flex: 0 0 5px;
  width: 5px;
  height: 20px;
}

.tile-copy {
  min-width: 0;
  gap: 1px;
  overflow: hidden;
  display: block;
}

.tile-copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 0.78rem;
  line-height: 1.15;
  white-space: normal;
  overflow-wrap: anywhere;
}

.scene-body {
  display: grid;
  gap: var(--gap);
  min-height: 0;
  height: 100%;
  align-items: stretch;
  grid-template-columns: 320px minmax(0, 1fr);
  grid-template-rows: minmax(0, 1fr);
}

.hero-card {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  padding: var(--card-pad);
  border: 1px solid color-mix(in srgb, var(--cake-tint) 30%, var(--border));
  border-radius: var(--radius);
  background:
    radial-gradient(
      circle at 80% 0%,
      color-mix(in srgb, var(--cake-tint) 22%, transparent),
      transparent 45%
    ),
    linear-gradient(165deg, rgba(255, 255, 255, 0.04), transparent 40%), #0c1424;
  box-shadow: 0 18px 40px rgba(2, 6, 23, 0.35);
  overflow: hidden;
  justify-content: space-between;
  gap: 10px;
  min-width: 0;
}

.cake-art {
  top: 18px;
  right: 18px;
  opacity: 0.95;
  position: static;
  flex: 0 0 58px;
  width: 58px;
  height: 58px;
}

.cake-art img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
  filter: drop-shadow(0 8px 12px color-mix(in srgb, var(--cake-tint) 30%, transparent));
}

.hero-copy {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  min-height: 0;
  flex: 0 0 auto;
  gap: 6px;
  padding-right: 0;
}

.hero-kicker {
  margin: 0;
  color: color-mix(in srgb, var(--cake-tint) 80%, #fff);
  font-size: 0.72rem;
  font-weight: 750;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  margin-bottom: 4px;
}

.hero-count {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 2px 8px;
  margin-top: 0;
}

.hero-count strong {
  font-weight: 850;
  letter-spacing: -0.06em;
  background: linear-gradient(180deg, #fff, color-mix(in srgb, var(--cake-tint) 70%, #fff));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  font-size: 2.6rem;
  line-height: 1;
}

.hero-count span {
  color: var(--muted);
  font-size: 0.9rem;
}

.hero-meter {
  margin-top: 8px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.65);
  overflow: hidden;
  height: 6px;
  margin: 2px 0 4px;
}

.hero-meter-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--cake-tint), #fde68a);
  transition: width 0.28s ease;
}

.hero-cap {
  color: var(--muted);
  font-size: 0.78rem;
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin: 0;
  line-height: 1.3;
}

.hero-cap b {
  color: var(--text);
  white-space: nowrap;
}

.hero-note {
  color: color-mix(in srgb, var(--muted) 90%, var(--cake-tint));
  font-size: 0.76rem;
  line-height: 1.4;
  margin: 2px 0 0;
  padding-top: 8px;
  border-top: 1px solid color-mix(in srgb, var(--cake-tint) 18%, transparent);
}

.hero-inputs {
  display: grid;
  flex: 0 0 auto;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-top: 0;
}

.soft-field {
  display: grid;
  border-radius: 14px;
  gap: 4px;
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
}

.soft-field > span {
  color: var(--muted);
  font-size: 0.7rem;
  font-weight: 750;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.soft-field :deep(.p-inputtext),
.item-fields :deep(.p-inputtext) {
  font-variant-numeric: tabular-nums;
  display: block;
  width: 100%;
  min-width: 0;
  height: 32px;
  padding: 4px 8px;
  font-size: 0.85rem;
}

.hero-stats {
  display: grid;
  flex: 0 0 auto;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
  margin-top: 0;
  padding-top: 0;
}

.hero-stats div {
  display: grid;
  gap: 3px;
  background: color-mix(in srgb, var(--cake-tint) 8%, rgba(8, 14, 28, 0.55));
  border: 1px solid color-mix(in srgb, var(--cake-tint) 18%, transparent);
  min-width: 0;
  padding: 8px;
  border-radius: 9px;
}

.hero-stats span {
  color: var(--muted);
  font-size: 0.65rem;
  font-weight: 750;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.hero-stats strong {
  font-variant-numeric: tabular-nums;
  font-size: 0.88rem;
  overflow-wrap: anywhere;
}

.market {
  display: grid;
  height: 100%;
  min-height: 0;
  padding: var(--card-pad);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: color-mix(in srgb, #0b1220 92%, var(--cake-tint));
  box-shadow: 0 18px 40px rgba(2, 6, 23, 0.28);
  overflow: hidden;
  grid-template-rows: 32px minmax(0, 1fr);
  gap: 8px;
  min-width: 0;
}

.market-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: nowrap;
  min-width: 0;
}

.undo-purchase {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--muted);
  font-size: 0.76rem;
  min-width: 0;
}

.market-head h2 {
  margin: 0;
  font-size: 1rem;
  letter-spacing: -0.02em;
  white-space: nowrap;
}

.market-head p {
  color: var(--muted);
  font-size: 0.76rem;
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.market-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  align-content: stretch;
  min-height: 0;
  height: 100%;
  overflow-y: auto;
  padding: 0;
  grid-template-rows: repeat(2, minmax(0, 1fr));
  grid-auto-rows: auto;
  gap: 8px;
  overflow: visible;
}

.ingredient-card footer {
  flex-wrap: wrap;
  gap: 6px 10px;
}

.item-subtotal {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.ingredient-apply {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 auto;
  gap: 6px;
  width: auto;
  margin-left: auto;
  white-space: nowrap;
  min-height: 30px;
  border: 1px solid color-mix(in srgb, var(--item-tint) 40%, var(--border));
  border-radius: 9px;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
  height: 30px;
  padding: 3px 10px;
  border-color: var(--border);
  background: transparent;
  color: var(--muted);
  font-size: 0.76rem;
}

.ingredient-apply:hover {
  background: color-mix(in srgb, var(--item-tint) 25%, transparent);
}

.ingredient-apply:focus-visible,
.purchase-shortcuts button:focus-visible,
.purchase-quantity input:focus-visible {
  outline: 2px solid #67e8f9;
  outline-offset: 2px;
}

.purchase-form {
  display: grid;
  gap: 14px;
}

.purchase-item {
  display: flex;
  align-items: center;
  gap: 12px;
}

.purchase-item .item-blob {
  width: 40px;
  height: 40px;
}

.purchase-item strong,
.purchase-item small {
  display: block;
}

.purchase-item small,
.purchase-note {
  color: var(--muted);
  font-size: 0.8rem;
}

.purchase-note {
  margin: 0;
}

.purchase-quantity {
  display: grid;
  gap: 6px;
}

.purchase-quantity label {
  font-size: 0.8rem;
  font-weight: 700;
}

.purchase-quantity input {
  box-sizing: border-box;
  width: 100%;
  padding: 0.6rem 0.7rem;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: #080e1c;
  color: var(--text);
  font: inherit;
  font-variant-numeric: tabular-nums;
}

.purchase-shortcuts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.purchase-shortcuts button {
  padding: 6px 10px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.04);
  color: var(--text);
  font: inherit;
  font-size: 0.78rem;
  cursor: pointer;
}

.purchase-shortcuts button:disabled {
  opacity: 0.45;
  cursor: default;
}

.purchase-summary {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 12px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: rgba(8, 14, 28, 0.45);
}

.purchase-summary div {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 4px 12px;
}

.purchase-summary dt {
  color: var(--muted);
}

.purchase-summary dd {
  margin: 0;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

.purchase-warning {
  display: grid;
  gap: 10px;
  padding: 12px;
  border: 1px solid rgba(251, 191, 36, 0.45);
  border-radius: 10px;
  background: rgba(251, 191, 36, 0.1);
  color: #fde68a;
  font-size: 0.8rem;
}

.purchase-warning p {
  margin: 0;
}

.purchase-error {
  margin: 0;
  color: #fda4af;
  font-size: 0.8rem;
}

.purchase-error:empty {
  display: none;
}

.ingredient-card {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  min-height: 0;
  border: 1px solid color-mix(in srgb, var(--item-tint) 22%, var(--border));
  background:
    linear-gradient(160deg, color-mix(in srgb, var(--item-tint) 14%, transparent), transparent 55%),
    rgba(8, 14, 28, 0.55);
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
  overflow: hidden;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 10px;
}

.ingredient-card:hover {
  border-color: color-mix(in srgb, var(--item-tint) 45%, var(--border));
}

.ingredient-card.buying {
  border-color: color-mix(in srgb, var(--item-tint) 55%, var(--border));
  box-shadow: none;
}

.ingredient-card header {
  display: grid;
  align-items: center;
  gap: 8px;
  min-width: 0;
  grid-template-columns: 30px minmax(0, 1fr) auto;
  min-height: 32px;
  flex: 0 0 auto;
}

.ingredient-card header > div {
  min-width: 0;
  overflow: hidden;
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0 6px;
}

.ingredient-card header strong,
.ingredient-card header small {
  min-width: 0;
}

.item-blob {
  display: grid;
  place-items: center;
  overflow: hidden;
  background: radial-gradient(circle at 30% 30%, #fff8, transparent 40%), var(--item-tint);
  box-shadow: 0 6px 14px color-mix(in srgb, var(--item-tint) 35%, transparent);
  width: 30px;
  height: 30px;
  border-radius: 8px;
}

.item-blob img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.ingredient-card strong,
.ingredient-card small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ingredient-card strong {
  line-height: 1.2;
  font-size: 0.85rem;
}

.ingredient-card small {
  color: var(--muted);
  margin-top: 0;
  font-size: 0.72rem;
}

.buy-pill {
  flex: 0 0 auto;
  min-width: 0;
  padding: 3px 7px;
  border-radius: 999px;
  color: #1a1020;
  font-weight: 800;
  background: var(--item-tint);
  font-size: 0.74rem;
  white-space: nowrap;
}

.item-fields {
  display: grid;
  align-content: start;
  min-width: 0;
  min-height: 0;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  flex: 0 0 auto;
  gap: 8px;
}

.item-fields label {
  display: flex;
  flex-direction: column;
  min-width: 0;
  width: 100%;
  gap: 3px;
  padding-top: 0;
}

.item-fields label > span {
  display: block;
  min-width: 0;
}

.item-fields span {
  color: var(--muted);
  font-size: 0.64rem;
  font-weight: 750;
  line-height: 1.2;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  white-space: nowrap;
  margin-bottom: 0;
}

.item-fields :deep(.p-inputnumber),
.item-fields :deep(.p-inputnumber-input),
.item-fields :deep(.p-inputtext) {
  display: block;
  width: 100%;
  box-sizing: border-box;
}

.ingredient-card footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex: 0 0 auto;
  margin-top: auto;
  border-top: 1px solid color-mix(in srgb, var(--item-tint) 18%, transparent);
  color: var(--muted);
  flex-wrap: nowrap;
  gap: 8px;
  min-height: 37px;
  padding: 6px 0 0;
  font-size: 0.72rem;
}

.ingredient-card footer strong {
  color: color-mix(in srgb, var(--item-tint) 55%, #fff);
  font-size: 0.86rem;
  font-variant-numeric: tabular-nums;
}

.cakes-scene *,
.cakes-scene *::before,
.cakes-scene *::after {
  box-sizing: border-box;
}

.title-block,
.top-actions {
  flex: 0 0 auto;
}

.top-actions :deep(.p-button) {
  min-height: 34px;
  padding: 5px 10px;
  white-space: nowrap;
}

.hero-summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.hero-result {
  min-width: 0;
}

.soft-field :deep(.p-inputnumber),
.item-fields :deep(.p-inputnumber) {
  display: block;
  width: 100%;
  min-width: 0;
}

.hero-stats span,
.item-fields span {
  font-size: 0.7rem;
}

.market-title {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.undo-purchase > span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.undo-purchase :deep(.p-button) {
  flex: 0 0 auto;
  height: 30px;
  padding: 3px 8px;
}

.item-fields label:only-child {
  grid-column: 1 / -1;
}

.ingredient-card.buying .ingredient-apply {
  border-color: color-mix(in srgb, var(--item-tint) 55%, var(--border));
  background: color-mix(in srgb, var(--item-tint) 20%, transparent);
  color: var(--text);
}

.ingredient-card .ingredient-apply:hover {
  background: color-mix(in srgb, var(--item-tint) 30%, transparent);
  color: var(--text);
}

.recipe-tile:focus-visible {
  outline: 2px solid #67e8f9;
  outline-offset: 2px;
}

:global(.cake-purchase-dialog) {
  max-height: calc(100dvh - 16px);
  margin: 8px;
}

:global(.cake-purchase-dialog .p-dialog-header) {
  padding: 12px 16px 8px;
}

:global(.cake-purchase-dialog .p-dialog-content) {
  padding: 8px 16px;
}

:global(.cake-purchase-dialog .p-dialog-footer) {
  padding: 8px 16px 12px;
}

@media (max-height: 600px) {
  .hero-copy {
    padding-right: 0;
  }

  .hero-note {
    -webkit-line-clamp: 2;
  }

  .recipe-tile {
    padding: clamp(0.35rem, 0.9vmin, 0.55rem) clamp(0.45rem, 1vmin, 0.7rem);
  }
}

@media (max-width: 1100px) {
  .scene-body {
    grid-template-columns: minmax(14rem, 0.78fr) minmax(0, 1.5fr);
  }
}

@media (max-width: 900px) {
  .cakes-pane,
  :global(.app-main > .content-pane.cakes-pane) {
    overflow: auto;
  }

  .cakes-scene {
    height: auto;
    min-height: 100%;
    max-height: none;
    overflow: visible;
  }

  .recipe-rail {
    display: grid;
    grid-row: 2;
    grid-column: 1 / -1;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .scene-body {
    height: auto;
    grid-template-columns: 1fr;
    grid-template-rows: auto auto;
  }

  .hero-card,
  .market {
    height: auto;
    min-height: 0;
  }

  .market-grid {
    height: auto;
    overflow: visible;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
    grid-template-rows: none;
    grid-auto-rows: minmax(9rem, auto);
  }

  .ingredient-card header {
    grid-template-columns: 24px minmax(0, 1fr) auto;
    gap: 6px;
  }

  .item-blob {
    width: 24px;
    height: 24px;
  }

  .ingredient-card strong {
    font-size: 0.76rem;
  }

  .ingredient-card small {
    font-size: 0.72rem;
  }

  .item-fields span {
    font-size: 0.7rem;
  }

  .ingredient-card header strong {
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .scene-top {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 8px;
  }

  .hero-card {
    gap: 14px;
  }

  .market {
    grid-template-rows: auto auto;
  }

  .market-head {
    flex-wrap: wrap;
  }

  .ingredient-card footer {
    flex-wrap: wrap;
  }
}

@media (max-width: 640px) {
  .recipe-rail {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .scene-top {
    align-items: start;
    flex-direction: column;
    grid-template-columns: minmax(0, 1fr);
  }

  .top-actions {
    width: 100%;
  }

  .top-actions :deep(.p-button) {
    flex: 1;
  }

  .hero-inputs {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hero-stats {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .hero-stats div {
    padding: 6px;
  }

  .hero-stats strong {
    font-size: 0.8rem;
  }

  .hero-card,
  .market {
    min-height: 0;
  }
  .cakes-scene {
    padding: 10px;
  }

  .market-head p {
    display: none;
  }

  .market-head {
    min-height: 32px;
    flex-wrap: nowrap;
  }
}

@media (min-width: 1600px) {
  .scene-body {
    grid-template-columns: 360px minmax(0, 1fr);
  }
  .cakes-scene {
    --gap: 12px;
    --card-pad: 16px;
    padding: 16px 24px;
  }
  .ingredient-card {
    padding: 16px;
  }
  .hero-count strong {
    font-size: 3.2rem;
  }
  .cake-art {
    flex-basis: 76px;
    width: 76px;
    height: 76px;
  }
}

@media (min-width: 901px) and (max-width: 1279px) {
  .scene-top {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 6px 12px;
  }

  .recipe-rail {
    grid-row: 2;
    grid-column: 1 / -1;
  }

  .scene-body {
    grid-template-columns: 280px minmax(0, 1fr);
  }

  .ingredient-card {
    padding: 8px;
  }

  .ingredient-card footer {
    flex-wrap: wrap;
    gap: 4px;
  }

  .market-head p {
    display: none;
  }
}

@media (min-width: 901px) and (max-width: 1140px) {
  .scene-body {
    grid-template-columns: 240px minmax(0, 1fr);
  }

  .hero-stats {
    grid-template-columns: 1fr;
    gap: 0;
    border: 1px solid color-mix(in srgb, var(--cake-tint) 18%, transparent);
    border-radius: 9px;
  }

  .hero-stats div {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 6px;
    padding: 3px 8px;
    border: 0;
    border-radius: 0;
  }

  .hero-stats strong {
    font-size: 0.8rem;
    white-space: nowrap;
  }

  .ingredient-card header {
    grid-template-columns: 26px minmax(0, 1fr) auto;
    gap: 2px 6px;
  }

  .ingredient-card .item-blob {
    grid-row: 1 / 3;
    width: 26px;
    height: 26px;
  }

  .ingredient-card header > div {
    display: contents;
  }

  .ingredient-card header strong {
    grid-column: 2 / 4;
    grid-row: 1;
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .ingredient-card header small {
    grid-column: 2;
    grid-row: 2;
  }

  .ingredient-card .buy-pill {
    grid-column: 3;
    grid-row: 2;
    padding: 2px 6px;
  }

  .ingredient-card footer {
    gap: 4px;
  }

  .ingredient-card .ingredient-apply {
    padding-inline: 7px;
  }

  .ingredient-card .ingredient-apply .pi {
    display: none;
  }

  .item-subtotal {
    gap: 4px;
  }
}

@media (min-width: 1280px) and (min-height: 850px) {
  .hero-card {
    justify-content: flex-start;
    gap: 20px;
  }

  .hero-inputs {
    margin-top: auto;
  }

  .ingredient-card {
    gap: 16px;
  }

  .ingredient-card header {
    grid-template-columns: 40px minmax(0, 1fr) auto;
    min-height: 40px;
  }

  .ingredient-card .item-blob {
    width: 40px;
    height: 40px;
  }

  .ingredient-card strong {
    font-size: 0.95rem;
  }

  .ingredient-card footer strong {
    font-size: 0.95rem;
  }
}

@media (min-width: 901px) and (max-height: 580px) {
  .cakes-scene {
    padding-block: 6px;
    --gap: 6px;
    --card-pad: 8px;
  }

  .hero-card,
  .ingredient-card {
    gap: 5px;
  }

  .ingredient-card {
    padding: 7px 10px;
  }

  .hero-count strong {
    font-size: 2.2rem;
  }

  .cake-art {
    flex-basis: 46px;
    width: 46px;
    height: 46px;
  }

  .hero-note {
    padding-top: 5px;
  }

  .market,
  .market-grid {
    gap: 6px;
  }
}

@media (max-height: 650px) and (min-width: 901px) {
  .purchase-form {
    gap: 8px;
  }

  .purchase-item .item-blob {
    width: 30px;
    height: 30px;
  }

  .purchase-quantity {
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    gap: 10px;
  }

  .purchase-quantity input {
    padding: 5px 8px;
    height: 32px;
  }

  .purchase-summary {
    gap: 5px;
    padding: 8px 10px;
  }

  .purchase-warning {
    gap: 6px;
    padding: 8px 10px;
  }

  .purchase-shortcuts button {
    padding: 4px 8px;
  }
}
</style>
