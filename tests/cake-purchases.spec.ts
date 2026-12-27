import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia, type Pinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'

import { cakeRecipes, calculateIngredientPurchase, emptyStock, priceDefaults } from '@/domain/cakes'
import { useCakeStore } from '@/stores/cake'
import CakesView from '@/views/CakesView.vue'

const toast = vi.hoisted(() => vi.fn())
vi.mock('primevue/usetoast', () => ({
  useToast: () => ({ add: toast }),
}))

let pinia: Pinia
let wrapper: VueWrapper | undefined

beforeEach(() => {
  localStorage.clear()
  pinia = createPinia()
  setActivePinia(pinia)
  toast.mockClear()
})

afterEach(() => {
  wrapper?.unmount()
  wrapper = undefined
  document.body.innerHTML = ''
})

function setup() {
  const cake = useCakeStore()
  cake.gold = 100_000
  cake.target = 5
  return cake
}

describe('individual cake purchases', () => {
  it('updates only the selected ingredient and deducts its cost', async () => {
    const cake = setup()
    cake.stock.egg = 3
    expect(cake.applyIngredientPurchase('egg', 10)).toBe('')
    expect(cake.stock).toEqual({ ...emptyStock, egg: 13 })
    expect(cake.gold).toBe(100_000 - 10 * priceDefaults.egg)
    expect(cake.result.purchases.egg).toBe(27)
    expect(cake.result.purchases.berry).toBe(40)

    await nextTick()
    const saved = JSON.parse(localStorage.getItem('palworld-cake-state-v1') ?? '{}') as {
      gold: number
      stock: Record<string, number>
    }
    expect(saved.gold).toBe(cake.gold)
    expect(saved.stock.egg).toBe(13)

    const remaining = cake.result.spent
    const gold = cake.gold
    cake.applyPurchase()
    expect(cake.gold).toBe(gold - remaining)
    expect(cake.stock.egg).toBe(40)
    expect(cake.stock.berry).toBe(40)
    expect(cake.stock.flour).toBe(25)
    expect(cake.lastIngredientPurchase).toBeNull()
  })

  it('adds wheat without milling it and supports free ingredients', () => {
    const cake = setup()
    cake.prices.berry = 0
    expect(cake.applyIngredientPurchase('wheat', 30)).toBe('')
    expect(cake.stock.wheat).toBe(30)
    expect(cake.stock.flour).toBe(0)
    expect(cake.gold).toBe(100_000 - 30 * priceDefaults.wheat)

    const gold = cake.gold
    expect(cake.applyIngredientPurchase('berry', 4)).toBe('')
    expect(cake.stock.berry).toBe(4)
    expect(cake.gold).toBe(gold)
  })

  it.each([null, 0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY, 1_000])(
    'rejects invalid or unaffordable quantity %s',
    (quantity) => {
      const cake = setup()
      const before = cake.snapshot()
      expect(cake.applyIngredientPurchase('egg', quantity)).not.toBe('')
      expect(cake.snapshot()).toEqual(before)
    },
  )

  it('rejects ingredients that are not purchasable in the current recipe', () => {
    const cake = setup()
    for (const key of ['flour', 'honey', 'tomato'] as const) {
      expect(cake.applyIngredientPurchase(key, 1)).not.toBe('')
    }
    expect(cake.gold).toBe(100_000)
  })

  it('allows buying one ingredient when gold cannot cover a whole cake', () => {
    const cake = setup()
    cake.gold = 170
    expect(cake.result.amount).toBe(0)
    expect(cake.applyIngredientPurchase('egg', 1)).toBe('')
    expect(cake.gold).toBe(0)
    expect(cake.stock.egg).toBe(1)
  })

  it('rejects missing prices and gold', () => {
    const recipe = cakeRecipes[0]!
    expect(
      calculateIngredientPurchase('egg', 1, recipe, 1000, emptyStock, {
        ...priceDefaults,
        egg: Number.NaN,
      }).error,
    ).not.toBe('')
    expect(
      calculateIngredientPurchase(
        'egg',
        1,
        recipe,
        null as unknown as number,
        emptyStock,
        priceDefaults,
      ).error,
    ).not.toBe('')
  })

  it('undoes only the last purchase and persists the restored state', async () => {
    const cake = setup()
    cake.applyIngredientPurchase('berry', 2)
    cake.applyIngredientPurchase('egg', 3)
    expect(cake.undoIngredientPurchase()).toBe(true)
    expect(cake.stock.egg).toBe(0)
    expect(cake.stock.berry).toBe(2)
    expect(cake.gold).toBe(100_000 - 2 * priceDefaults.berry)
    expect(cake.undoIngredientPurchase()).toBe(false)
    await nextTick()
    const saved = JSON.parse(localStorage.getItem('palworld-cake-state-v1') ?? '{}') as {
      stock: Record<string, number>
    }
    expect(saved.stock.egg).toBe(0)
  })

  it('invalidates undo after edits or synchronized changes', () => {
    const cake = setup()
    cake.applyIngredientPurchase('egg', 3)
    cake.hydrate(cake.snapshot())
    expect(cake.lastIngredientPurchase).not.toBeNull()

    cake.stock.egg = 100
    cake.stock.egg = 3
    expect(cake.undoIngredientPurchase()).toBe(false)
    expect(cake.stock.egg).toBe(3)

    cake.applyIngredientPurchase('egg', 1)
    cake.hydrate({ ...cake.snapshot(), gold: 50 })
    expect(cake.undoIngredientPurchase()).toBe(false)
    expect(cake.gold).toBe(50)
    expect(cake.stock.egg).toBe(4)
  })
})

describe('individual cake purchase dialog', () => {
  async function open(label: string) {
    await wrapper!.get(`[aria-label="Apply purchase for ${label}"]`).trigger('click')
    await flushPromises()
  }

  function input(): HTMLInputElement {
    return document.querySelector<HTMLInputElement>('#ingredient-purchase-quantity')!
  }

  async function setQuantity(value: string) {
    input().value = value
    input().dispatchEvent(new Event('input', { bubbles: true }))
    await nextTick()
  }

  function button(label: string): HTMLButtonElement {
    const found = [...document.querySelectorAll<HTMLButtonElement>('[role="dialog"] button')].find(
      (element) => element.textContent?.trim().startsWith(label),
    )
    if (!found) throw new Error(`Button not found: ${label}`)
    return found
  }

  async function render() {
    wrapper = mount(CakesView, {
      attachTo: document.body,
      global: {
        plugins: [pinia, PrimeVue],
        stubs: { transition: false },
      },
    })
    await flushPromises()
  }

  it('shows purchase buttons only for purchasable ingredients in every recipe', async () => {
    const cake = setup()
    await render()
    for (const recipe of cakeRecipes) {
      cake.recipeId = recipe.id
      await nextTick()
      const labels = wrapper!
        .findAll('.ingredient-apply')
        .map((element) => element.attributes('aria-label'))
      expect(labels).toEqual(
        [...recipe.ingredients.map((item) => item.label), 'Wheat'].map(
          (label) => `Apply purchase for ${label}`,
        ),
      )
    }
  })

  it('cancels, validates, confirms once, and undoes a partial purchase', async () => {
    const cake = setup()
    await render()
    await open('Egg')
    expect(input().value).toBe('40')

    await setQuantity('5')
    button('Cancel').click()
    await flushPromises()
    expect(cake.stock.egg).toBe(0)
    expect(cake.gold).toBe(100_000)

    await open('Egg')
    await setQuantity('1000')
    expect(button('Confirm purchase').disabled).toBe(true)
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain('Not enough gold')

    await setQuantity('1.5')
    expect(button('Confirm purchase').disabled).toBe(true)

    await setQuantity('')
    expect(button('Confirm purchase').disabled).toBe(true)

    await setQuantity('5')
    cake.prices.egg = 100
    await nextTick()
    expect(document.querySelector('[role="dialog"]')?.textContent).toContain('500 gold')
    expect(button('Confirm purchase').disabled).toBe(true)
    button('Keep entered quantity').click()
    await nextTick()
    expect(button('Confirm purchase').disabled).toBe(false)

    const confirm = button('Confirm purchase')
    confirm.click()
    confirm.click()
    await flushPromises()
    expect(cake.stock.egg).toBe(5)
    expect(cake.gold).toBe(99_500)

    await wrapper!.get('[aria-label="Undo last ingredient purchase"]').trigger('click')
    expect(cake.stock.egg).toBe(0)
    expect(cake.gold).toBe(100_000)
  })

  it('blocks a stale purchase when synchronized inventory changes', async () => {
    const cake = setup()
    await render()
    await open('Egg')

    cake.hydrate(cake.snapshot())
    await nextTick()
    expect(button('Confirm purchase').disabled).toBe(false)

    cake.hydrate({
      ...cake.snapshot(),
      gold: 100_000 - 10 * priceDefaults.egg,
      stock: { ...cake.stock, egg: 10 },
    })
    await nextTick()
    expect(button('Confirm purchase').disabled).toBe(true)
    expect(document.querySelector('[role="alert"]')?.textContent).toContain('changed')

    document
      .querySelector('#ingredient-purchase-form')!
      .dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    await flushPromises()
    expect(cake.stock.egg).toBe(10)

    button('Use updated suggestion').click()
    await nextTick()
    expect(input().value).toBe('30')
    button('Confirm purchase').click()
    await flushPromises()
    expect(cake.stock.egg).toBe(40)
    expect(cake.gold).toBe(100_000 - 40 * priceDefaults.egg)

    await open('Milk')
    expect(button('Confirm purchase').disabled).toBe(false)
  })

  it('offers target quantities and leaves fully stocked ingredients empty', async () => {
    const cake = setup()
    cake.gold = 2_000
    await render()
    await open('Red Berries')
    expect(Number(input().value)).toBe(cake.result.purchases.berry)
    button('Missing for target').click()
    await nextTick()
    expect(input().value).toBe('40')
    button('Cancel').click()
    await flushPromises()

    cake.stock.egg = 40
    await open('Egg')
    expect(input().value).toBe('')
    expect(button('Confirm purchase').disabled).toBe(true)
    await setQuantity('2')
    expect(button('Confirm purchase').disabled).toBe(false)
  })
})
