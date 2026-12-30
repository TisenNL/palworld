import { expect, test, type Locator, type Page } from '@playwright/test'

async function openMapTools(page: Page): Promise<void> {
  const tools = page.locator('.compact-panel').filter({ hasText: 'Tools' })
  const toggle = tools.locator('.p-panel-toggle-button')
  if ((await toggle.getAttribute('aria-expanded')) !== 'true') {
    await toggle.click()
  }
}

async function expectVerticalScroll(locator: Locator): Promise<void> {
  await expect(locator).toBeVisible()
  const result = await locator.evaluate((element) => {
    const target = element as HTMLElement
    const before = target.scrollTop
    target.scrollTop = Math.min(80, target.scrollHeight - target.clientHeight)
    const after = target.scrollTop
    target.scrollTop = before
    return {
      after,
      before,
      clientHeight: target.clientHeight,
      overflowY: getComputedStyle(target).overflowY,
      scrollHeight: target.scrollHeight,
    }
  })
  expect(result.scrollHeight).toBeGreaterThan(result.clientHeight)
  expect(result.overflowY).toMatch(/auto|scroll/)
  expect(result.after).toBeGreaterThan(result.before)
}

test('navigates across the main tools', async ({ page }) => {
  await page.goto('/map')
  await expect(page.getByText('Palworld Checklist', { exact: true })).toBeVisible()
  await expect(page.getByLabel('Interactive Palworld map')).toBeVisible()

  await page.getByRole('link', { name: 'Lists' }).click()
  await expect(page.getByRole('heading', { name: 'Progress lists' })).toBeVisible()

  await page.getByRole('link', { name: 'Cakes' }).click()
  await expect(page.getByRole('heading', { name: 'Cake calculator' })).toBeVisible()

  await page.getByRole('link', { name: 'Breeding' }).click()
  await expect(page.getByRole('heading', { name: 'Breeding tools' })).toBeVisible()

  await page.getByRole('link', { name: 'Live tracking' }).click()
  await expect(page.getByRole('heading', { name: 'Live tracking' })).toBeVisible()
  await page.getByRole('tab', { name: 'Eggs' }).click()
  await expect(page.getByRole('heading', { name: 'Eggs' })).toBeVisible()
})

test('centers typed coordinates and keeps the dark theme', async ({ page }) => {
  await page.goto('/map')
  await openMapTools(page)
  const input = page.getByPlaceholder('-16, -339')
  await input.fill('-16, -339')
  await input.press('Enter')
  await expect(page.getByText('Centered on (-16, -339)')).toBeVisible()

  await expect(page.locator('.app-shell')).toHaveClass(/app-dark/)
  await page.reload()
  await expect(page.locator('.app-shell')).toHaveClass(/app-dark/)
})

test('reports an error when OCR is unavailable', async ({ page }) => {
  await page.route('**/health', async (route) => {
    await route.fulfill({
      json: {
        ok: true,
        version: 'test',
        anchor: [0, 0],
        active: false,
        x: 0,
        y: 0,
        label: '',
      },
    })
  })
  await page.route('**/ocr-select', async (route) => {
    await route.fulfill({ status: 503, json: { ok: false, error: 'unavailable' } })
  })
  await page.goto('/map')
  await openMapTools(page)
  await page.getByLabel('Read coordinates from screen').click()
  await expect(page.getByText('OCR unavailable')).toBeVisible()
})

test('persists selected breeding Pals immediately', async ({ page }) => {
  await page.route('**/progress', async (route) => {
    if (route.request().method() !== 'GET') {
      await route.fulfill({ status: 204 })
      return
    }
    await route.fulfill({
      json: {
        version: 2,
        revision: 0,
        updatedAt: '',
        checks: {
          alphas: {},
          bounties: {},
          effigies: {},
          dungeons: {},
          towers: {},
          journals: {},
          oilrigs: {},
          camps: {},
          collectibles: {},
          travel: {},
        },
        breedOwned: {},
        prefs: {},
      },
    })
  })
  await page.goto('/breeding')
  const firstPal = page.locator('.owned-grid .pal-chip').first()
  await firstPal.click()
  await expect(firstPal).toHaveClass(/owned/)

  const stored = await page.evaluate(() => {
    const dedicated = JSON.parse(localStorage.getItem('palworld-breed-owned-v1') ?? '{}') as Record<
      string,
      true
    >
    const progress = JSON.parse(localStorage.getItem('palworld-progress-v2') ?? '{}') as {
      breedOwned?: Record<string, true>
    }
    return { dedicated, progress: progress.breedOwned }
  })
  expect(stored.progress).toEqual(stored.dedicated)

  await page.reload()
  await expect(page.locator('.owned-grid .pal-chip').first()).toHaveClass(/owned/)
})

test('marks list items collected in the save', async ({ page }) => {
  await page.route('**/progress', async (route) => {
    if (route.request().method() !== 'GET') {
      await route.fulfill({ status: 204 })
      return
    }
    await route.fulfill({
      json: {
        version: 2,
        revision: 0,
        updatedAt: '',
        checks: {
          alphas: {},
          bounties: {},
          effigies: {},
          dungeons: {},
          towers: {},
          journals: {},
          oilrigs: {},
          camps: {},
          collectibles: {},
          travel: {},
        },
        breedOwned: {},
        prefs: { listReadSave: true },
      },
    })
  })
  await page.route('**/save-progress/lists', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        ok: true,
        status: 'ready',
        matched: 1,
        checks: {
          alphas: [],
          bounties: [],
          effigies: [],
          dungeons: [],
          towers: [],
          journals: ['journal-castaway-s-journal-day-2-238-505'],
          oilrigs: [],
          camps: [],
          collectibles: [],
          travel: [],
        },
        error: '',
      }),
    })
  })
  await page.goto('/lists')
  await expect(page.getByText('Marked from the save: 1 journal')).toBeVisible()
  const openGroup = page.locator('.category-section[open] summary')
  if (await openGroup.count()) await openGroup.first().click()
  await page.getByRole('combobox', { name: 'Filter by type' }).click()
  await page.getByRole('option', { name: 'All types' }).click()
  await page.getByPlaceholder('Search by name, type, or coordinates…').fill('Castaway')
  const card = page.locator('.checklist-card').filter({ hasText: "Castaway's Journal Day 2" })
  await expect(card).toBeVisible()
  await expect(card).toHaveClass(/done/)
  const actions = page.locator('.compact-panel').filter({ hasText: 'Actions' })
  const actionsToggle = actions.locator('.p-panel-toggle-button')
  if ((await actionsToggle.getAttribute('aria-expanded')) !== 'true') await actionsToggle.click()
  await expect(page.getByRole('button', { name: 'Mark visible' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Clear visible' })).toHaveCount(0)
  await page.getByLabel('Read progress from save').uncheck()
  await expect(page.getByText('Save reading off. Mark lists manually.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Mark visible' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Clear visible' })).toBeVisible()
  await card.click()
  await expect(card).not.toHaveClass(/done/)
})

test('guides Lists to the nearest item and advances after the save records it', async ({
  page,
}) => {
  const data = JSON.parse(await (await page.request.get('/data.json')).text()) as {
    effigies: { id: string; type?: string; x: number; y: number }[]
  }
  const relaxaurus = data.effigies.filter((item) => item.type === 'Relaxaurus')
  expect(relaxaurus.length).toBeGreaterThan(1)
  const start = relaxaurus[0]!
  const toGamePoint = (x: number, y: number) => ({
    gameX: 459 * y - 123_888,
    gameY: 459 * x + 158_000,
  })
  const player = toGamePoint(start.x, start.y)
  const remainingAfterFirst = relaxaurus
    .slice(1)
    .map((item) => ({ item, point: toGamePoint(item.x, item.y) }))
    .sort(
      (left, right) =>
        Math.hypot(left.point.gameX - player.gameX, left.point.gameY - player.gameY) -
        Math.hypot(right.point.gameX - player.gameX, right.point.gameY - player.gameY),
    )
  const next = remainingAfterFirst[0]!

  let collected: string[] = []
  const started: Record<string, unknown>[] = []
  let target: Record<string, unknown> | null = null
  await page.route('**/health', (route) =>
    route.fulfill({
      json: { ok: true, version: 'test', anchor: [0, 0], active: false, x: 0, y: 0, label: '' },
    }),
  )
  await page.route('**/player-position/state', (route) =>
    route.fulfill({
      json: {
        ok: true,
        status: 'ready',
        processFound: true,
        readAccess: true,
        pid: 1,
        position: {
          gameX: player.gameX,
          gameY: player.gameY,
          gameZ: 0,
          mapZone: 'palpagos',
          updatedAt: '2026-12-28T00:00:00Z',
        },
        error: '',
      },
    }),
  )
  await page.route('**/save-progress/lists', (route) =>
    route.fulfill({
      json: {
        ok: true,
        status: 'ready',
        matched: collected.length,
        checks: {
          alphas: [],
          bounties: [],
          effigies: collected,
          dungeons: [],
          towers: [],
          journals: [],
          oilrigs: [],
          camps: [],
          collectibles: [],
          travel: [],
        },
        error: '',
      },
    }),
  )
  await page.route('**/direction-arrow/*', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/start')) {
      target = route.request().postDataJSON() as Record<string, unknown>
      started.push(target)
    } else if (path.endsWith('/stop')) {
      target = null
    }
    await route.fulfill({
      json: {
        ok: true,
        active: target !== null,
        status: target ? 'guiding' : 'idle',
        target,
        distanceMeters: target ? 12 : null,
        message: '',
        error: '',
      },
    })
  })

  await page.goto('/lists')
  await expect(page.getByLabel('Guide to nearest')).toBeVisible()
  await expect(page.getByText('Save read: no collected items in these lists')).toBeVisible()
  const openGroup = page.locator('.category-section[open] summary')
  if (await openGroup.count()) await openGroup.first().click()
  await page.getByRole('combobox', { name: 'Filter by type' }).click()
  await page.getByRole('option', { name: 'All types' }).click()
  await page.getByPlaceholder('Search by name, type, or coordinates…').fill('Relaxaurus')
  await page.getByLabel('Guide to nearest').check()
  await expect.poll(() => started.length).toBe(1)
  expect(started[0]).toMatchObject({
    gameX: player.gameX,
    gameY: player.gameY,
    gameZ: expect.any(Number) as unknown,
    stopOnArrival: false,
  })
  await expect(page.locator('.checklist-card.guiding')).toContainText('Relaxaurus')

  collected = [start.id]
  await expect.poll(() => started.length, { timeout: 8_000 }).toBe(2)
  expect(started[1]).toMatchObject({
    gameX: next.point.gameX,
    gameY: next.point.gameY,
    gameZ: expect.any(Number) as unknown,
    stopOnArrival: false,
  })
})

test('supports vertical scrolling across every application area', async ({ page }) => {
  await page.goto('/lists')
  await page
    .locator('.category-section')
    .filter({ hasText: 'Gathering' })
    .evaluate((element) => {
      const details = element as HTMLDetailsElement
      details.open = true
    })
  await expectVerticalScroll(page.locator('.sidebar-scroll'))
  await expectVerticalScroll(page.locator('.list-scroller'))

  await page.goto('/map')
  await page
    .locator('.category-section')
    .filter({ hasText: 'Gathering' })
    .evaluate((element) => {
      const details = element as HTMLDetailsElement
      details.open = true
    })
  await expectVerticalScroll(page.locator('.sidebar-scroll'))

  await page.goto('/cakes')
  await expectVerticalScroll(page.locator('.content-pane'))

  await page.goto('/breeding')
  await expectVerticalScroll(page.locator('.content-pane'))
})
