import { expect, test } from '@playwright/test'

test('filters nearby eggs and tracks the chosen egg', async ({ page }) => {
  let target: Record<string, unknown> | null = null
  await page.route('**/health', (route) =>
    route.fulfill({
      json: { ok: true, version: 'test', anchor: [0, 0], active: false, x: 0, y: 0, label: '' },
    }),
  )
  await page.route('**/live-eggs/state', (route) =>
    route.fulfill({
      json: {
        ok: true,
        status: 'ready',
        updatedAt: '2026-12-28T00:00:00Z',
        error: '',
        eggs: [
          {
            id: 'egg-flambelle',
            eggId: 'PalEgg_Fire_01',
            eggName: 'Scorching Egg',
            palId: 'LavaGirl',
            palName: 'Flambelle',
            alpha: false,
            distanceMeters: 84.6,
            gameX: 1000,
            gameY: 2000,
            gameZ: 300,
            mapZone: 'palpagos',
          },
          {
            id: 'egg-rushoar',
            eggId: 'PalEgg_Earth_03',
            eggName: 'Large Rocky Egg',
            palId: 'Boar',
            palName: 'Rushoar Alpha',
            alpha: true,
            distanceMeters: 193,
            gameX: 1100,
            gameY: 2100,
            gameZ: 320,
            mapZone: 'palpagos',
          },
        ],
      },
    }),
  )
  await page.route('**/direction-arrow/*', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/start')) target = route.request().postDataJSON() as Record<string, unknown>
    if (path.endsWith('/stop')) target = null
    await route.fulfill({
      json: {
        ok: true,
        active: target !== null,
        status: target ? 'guiding' : 'idle',
        target,
        distanceMeters: target ? 84.6 : null,
        message: '',
        error: '',
      },
    })
  })

  await page.goto('/eggs')
  await expect(page.getByRole('heading', { name: 'Eggs' })).toBeVisible()
  await expect(page.getByText('Flambelle')).toBeVisible()
  await expect(page.getByText('Rushoar Alpha')).toBeVisible()

  await page.getByPlaceholder('Search Pal or egg').fill('rushoar')
  await expect(page.getByText('Flambelle')).toHaveCount(0)
  await expect(page.getByText('Rushoar Alpha')).toBeVisible()

  await page.getByRole('button', { name: 'Track' }).click()
  await expect.poll(() => target?.label).toBe('Rushoar Alpha · Large Rocky Egg')
  expect(target).toMatchObject({ gameX: 1100, gameY: 2100, gameZ: 320 })

  await page.getByRole('button', { name: 'Stop arrow' }).click()
  await expect.poll(() => target).toBeNull()
})

test('keeps a remembered egg trackable after leaving the loaded area', async ({ page }) => {
  let target: Record<string, unknown> | null = null
  let loaded = true
  await page.route('**/health', (route) =>
    route.fulfill({
      json: { ok: true, version: 'test', anchor: [0, 0], active: false, x: 0, y: 0, label: '' },
    }),
  )
  await page.route('**/live-eggs/state', (route) =>
    route.fulfill({
      json: {
        ok: true,
        status: 'ready',
        updatedAt: '2026-12-28T00:00:00Z',
        error: '',
        eggs: [
          {
            id: 'egg-flambelle',
            eggId: 'PalEgg_Fire_01',
            eggName: 'Scorching Egg',
            palId: 'LavaGirl',
            palName: 'Flambelle',
            alpha: false,
            distanceMeters: loaded ? 12.4 : 186.0,
            gameX: 1000,
            gameY: 2000,
            gameZ: 300,
            mapZone: 'palpagos',
            loaded,
          },
        ],
      },
    }),
  )
  await page.route('**/direction-arrow/*', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/start')) target = route.request().postDataJSON() as Record<string, unknown>
    if (path.endsWith('/stop')) target = null
    await route.fulfill({
      json: {
        ok: true,
        active: target !== null,
        status: target ? 'guiding' : 'idle',
        target,
        distanceMeters: target ? 186 : null,
        message: '',
        error: '',
      },
    })
  })

  await page.goto('/eggs')
  await expect(page.getByText('Common · Nearby')).toBeVisible()
  loaded = false
  await expect(page.getByText('Common · Remembered')).toBeVisible()
  await expect(page.getByText('186.0 m')).toBeVisible()
  await page.getByRole('button', { name: 'Track' }).click()
  await expect.poll(() => target?.label).toBe('Flambelle · Scorching Egg')
  expect(target).toMatchObject({ gameX: 1000, gameY: 2000, gameZ: 300 })
})
