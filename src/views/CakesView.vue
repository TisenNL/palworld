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
          <p class="eyebrow">Palworld kitchen</p>
          <h1>Cake calculator</h1>
        </div>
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

      <nav class="recipe-rail" aria-label="Recipes">
        <button
          v-for="item in cake.recipes"
          :key="item.id"
          type="button"
          class="recipe-tile"
          :class="{ active: cake.recipeId === item.id }"
          :style="{ '--tile-tint': recipeMeta[item.id]?.tint ?? '#fbbf24' }"
          @click="cake.recipeId = item.id"
        >
          <span class="tile-swatch" />
          <span class="tile-copy">
            <strong>{{ item.label }}</strong>
            <small>{{ recipeMeta[item.id]?.blurb }}</small>
          </span>
        </button>
      </nav>

      <div class="scene-body">
        <section class="hero-card">
          <div class="cake-art" aria-hidden="true">
            <img :src="activeMeta.icon" :alt="`${cake.recipe.label} icon`" />
          </div>

          <div class="hero-copy">
            <p class="hero-kicker">{{ activeMeta.blurb }}</p>
            <div class="hero-count">
              <strong>{{ fmt(cake.result.amount) }}</strong>
              <span>cakes ready</span>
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
            <p class="hero-note">{{ cake.recipe.note }}</p>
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
            <div>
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
                  <strong>{{ card.label }}</strong>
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
                <div class="item-subtotal">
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
            </article>
          </div>
        </section>
      </div>

      <Dialog
        v-if="purchaseKey"
        :visible="purchaseOpen"
        modal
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
  --pad-y: clamp(0.5rem, 1.4vmin, 1.15rem);
  --pad-x: clamp(0.75rem, 2.2vw, 1.85rem);
  --gap: clamp(0.5rem, 1.35vmin, 1.15rem);
  --radius: clamp(0.75rem, 1.6vmin, 1.35rem);
  --card-pad: clamp(0.55rem, 1.25vmin, 0.95rem);
  --ink: clamp(0.72rem, 1.35vmin, 0.88rem);
  position: relative;
  display: grid;
  grid-template-rows: auto auto minmax(0, 1fr);
  gap: var(--gap);
  box-sizing: border-box;
  width: 100%;
  height: 100%;
  max-height: 100%;
  margin: 0;
  padding: var(--pad-y) var(--pad-x);
  isolation: isolate;
  overflow: hidden;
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
  justify-content: space-between;
  gap: 12px;
}

.eyebrow {
  margin: 0;
  color: color-mix(in srgb, var(--cake-tint) 75%, #fff);
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.title-block h1 {
  margin: 2px 0 0;
  font-size: clamp(1.15rem, 2.6vmin, 1.95rem);
  letter-spacing: -0.04em;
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
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: clamp(0.35rem, 0.9vmin, 0.65rem);
}

.recipe-tile {
  display: grid;
  grid-template-columns: 12px minmax(0, 1fr);
  align-items: center;
  gap: clamp(0.4rem, 1vmin, 0.7rem);
  min-width: 0;
  overflow: hidden;
  padding: clamp(0.4rem, 1vmin, 0.7rem) clamp(0.5rem, 1.1vmin, 0.85rem);
  border: 1px solid color-mix(in srgb, var(--tile-tint) 28%, var(--border));
  border-radius: calc(var(--radius) - 4px);
  color: inherit;
  text-align: left;
  cursor: pointer;
  background: color-mix(in srgb, #0b1220 86%, var(--tile-tint));
  transition:
    transform 0.15s ease,
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.recipe-tile:hover {
  transform: translateY(-1px);
  border-color: color-mix(in srgb, var(--tile-tint) 55%, var(--border));
}

.recipe-tile.active {
  border-color: transparent;
  background: linear-gradient(
    145deg,
    color-mix(in srgb, var(--tile-tint) 35%, #0b1220),
    color-mix(in srgb, var(--tile-tint) 12%, #0b1220)
  );
  box-shadow:
    0 10px 24px color-mix(in srgb, var(--tile-tint) 22%, transparent),
    inset 0 1px 0 rgba(255, 255, 255, 0.08);
}

.tile-swatch {
  width: 12px;
  height: 36px;
  border-radius: 999px;
  background: linear-gradient(180deg, #fff8, var(--tile-tint));
  box-shadow: 0 0 12px color-mix(in srgb, var(--tile-tint) 45%, transparent);
}

.tile-copy {
  display: grid;
  min-width: 0;
  gap: 1px;
  overflow: hidden;
}

.tile-copy strong {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 0.8rem;
}

.tile-copy small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--muted);
  font-size: 0.68rem;
}

.scene-body {
  display: grid;
  grid-template-columns: minmax(15rem, 0.82fr) minmax(0, 1.6fr);
  gap: var(--gap);
  min-height: 0;
  height: 100%;
  align-items: stretch;
}

.hero-card {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: clamp(0.45rem, 1.2vmin, 0.85rem);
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
}

.cake-art {
  position: absolute;
  top: 18px;
  right: 18px;
  width: 88px;
  height: 78px;
  opacity: 0.95;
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
  flex: 0 1 auto;
  flex-direction: column;
  justify-content: flex-start;
  gap: 2px;
  min-height: 0;
  padding-right: 96px;
}

.hero-kicker {
  margin: 0;
  color: color-mix(in srgb, var(--cake-tint) 80%, #fff);
  font-size: 0.72rem;
  font-weight: 750;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.hero-count {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 4px;
}

.hero-count strong {
  font-size: clamp(1.85rem, 5.8vmin, 3.7rem);
  font-weight: 850;
  letter-spacing: -0.06em;
  line-height: 0.92;
  background: linear-gradient(180deg, #fff, color-mix(in srgb, var(--cake-tint) 70%, #fff));
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.hero-count span {
  color: var(--muted);
  font-size: 0.9rem;
}

.hero-meter {
  height: 10px;
  margin-top: 8px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.65);
  overflow: hidden;
}

.hero-meter-fill {
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, var(--cake-tint), #fde68a);
  transition: width 0.28s ease;
}

.hero-cap {
  margin: 10px 0 0;
  color: var(--muted);
  font-size: 0.78rem;
}

.hero-cap b {
  color: var(--text);
}

.hero-note {
  margin: 8px 0 0;
  color: color-mix(in srgb, var(--muted) 90%, var(--cake-tint));
  font-size: 0.76rem;
  line-height: 1.4;
}

.hero-inputs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  flex: 0 0 auto;
  gap: 10px;
  margin-top: auto;
}

.soft-field {
  display: grid;
  gap: 6px;
  padding: 10px 11px;
  border-radius: 14px;
  background: rgba(8, 14, 28, 0.45);
  border: 1px solid color-mix(in srgb, var(--border) 80%, transparent);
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
  padding: 0.4rem 0.55rem;
  font-variant-numeric: tabular-nums;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  flex: 0 0 auto;
  gap: 8px;
  margin-top: auto;
  padding-top: 4px;
}

.hero-stats div {
  display: grid;
  gap: 3px;
  padding: 10px 11px;
  border-radius: 14px;
  background: color-mix(in srgb, var(--cake-tint) 8%, rgba(8, 14, 28, 0.55));
  border: 1px solid color-mix(in srgb, var(--cake-tint) 18%, transparent);
}

.hero-stats span {
  color: var(--muted);
  font-size: 0.65rem;
  font-weight: 750;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

.hero-stats strong {
  font-size: 0.95rem;
  font-variant-numeric: tabular-nums;
}

.market {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr);
  gap: clamp(0.4rem, 1.1vmin, 0.75rem);
  height: 100%;
  min-height: 0;
  padding: var(--card-pad);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: color-mix(in srgb, #0b1220 92%, var(--cake-tint));
  box-shadow: 0 18px 40px rgba(2, 6, 23, 0.28);
  overflow: hidden;
}

.market-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.undo-purchase {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--muted);
  font-size: 0.76rem;
}

.market-head h2 {
  margin: 0;
  font-size: 1rem;
  letter-spacing: -0.02em;
}

.market-head p {
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 0.76rem;
}

.market-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  grid-auto-rows: minmax(14rem, 1fr);
  gap: clamp(0.4rem, 1.15vmin, 0.9rem);
  align-content: stretch;
  min-height: 0;
  height: 100%;
  overflow-y: auto;
  padding: 0;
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
  padding: 5px 8px;
  border: 1px solid color-mix(in srgb, var(--item-tint) 40%, var(--border));
  border-radius: 9px;
  background: color-mix(in srgb, var(--item-tint) 12%, transparent);
  color: var(--text);
  font: inherit;
  font-size: 0.74rem;
  font-weight: 700;
  cursor: pointer;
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
  gap: clamp(0.35rem, 0.9vmin, 0.6rem);
  min-width: 0;
  height: 100%;
  min-height: 0;
  padding: clamp(0.55rem, 1.15vmin, 0.85rem);
  border: 1px solid color-mix(in srgb, var(--item-tint) 22%, var(--border));
  border-radius: calc(var(--radius) - 4px);
  background:
    linear-gradient(160deg, color-mix(in srgb, var(--item-tint) 14%, transparent), transparent 55%),
    rgba(8, 14, 28, 0.55);
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
  overflow: hidden;
}

.ingredient-card:hover {
  border-color: color-mix(in srgb, var(--item-tint) 45%, var(--border));
}

.ingredient-card.buying {
  box-shadow: 0 10px 24px color-mix(in srgb, var(--item-tint) 18%, transparent);
  border-color: color-mix(in srgb, var(--item-tint) 55%, var(--border));
}

.ingredient-card header {
  display: grid;
  grid-template-columns: 28px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.ingredient-card header > div {
  min-width: 0;
  overflow: hidden;
}

.ingredient-card header strong,
.ingredient-card header small {
  min-width: 0;
}

.item-blob {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  overflow: hidden;
  border-radius: 10px;
  background: radial-gradient(circle at 30% 30%, #fff8, transparent 40%), var(--item-tint);
  box-shadow: 0 6px 14px color-mix(in srgb, var(--item-tint) 35%, transparent);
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
  font-size: 0.82rem;
}

.ingredient-card small {
  margin-top: 2px;
  color: var(--muted);
  font-size: 0.66rem;
}

.buy-pill {
  flex: 0 0 auto;
  min-width: 0;
  padding: 3px 7px;
  border-radius: 999px;
  color: #1a1020;
  font-size: 0.68rem;
  font-weight: 800;
  background: var(--item-tint);
}

.item-fields {
  display: grid;
  flex: 1 1 auto;
  align-content: start;
  gap: 8px;
  min-width: 0;
  min-height: 0;
}

.item-fields label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  width: 100%;
  padding-top: 2px;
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
  margin-bottom: 1px;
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
  padding: 8px 2px 1px;
  border-top: 1px solid color-mix(in srgb, var(--item-tint) 18%, transparent);
  color: var(--muted);
  font-size: 0.7rem;
}

.ingredient-card footer strong {
  color: color-mix(in srgb, var(--item-tint) 55%, #fff);
  font-size: 0.86rem;
  font-variant-numeric: tabular-nums;
}

@media (max-height: 600px) {
  .tile-copy small {
    display: none;
  }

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
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .scene-body {
    grid-template-columns: 1fr;
    height: auto;
  }

  .hero-card,
  .market {
    height: auto;
    min-height: min(48vh, 26rem);
  }

  .market-grid {
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 11.5rem), 1fr));
    grid-auto-rows: minmax(9rem, auto);
    height: auto;
    overflow: visible;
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
    font-size: 0.6rem;
  }

  .item-fields span {
    font-size: 0.58rem;
  }
}

@media (max-width: 640px) {
  .recipe-rail {
    grid-template-columns: 1fr 1fr;
  }

  .scene-top {
    align-items: start;
    flex-direction: column;
  }

  .top-actions {
    width: 100%;
  }

  .top-actions :deep(.p-button) {
    flex: 1;
  }

  .hero-inputs,
  .hero-stats {
    grid-template-columns: 1fr;
  }

  .hero-card,
  .market {
    min-height: 0;
  }
}

@media (min-width: 1600px) {
  .scene-body {
    grid-template-columns: minmax(20rem, 0.75fr) minmax(0, 1.7fr);
  }
}
</style>
