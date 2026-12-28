import { expect, test } from '@playwright/test'

test('shows Pal and human locations and keeps map filters synchronized across zones', async ({
  page,
}) => {
  await page.goto('/map')

  const mapLocations = page.locator('.map-locations-group')
  await expect(mapLocations.getByRole('tab', { name: 'Pal Locations' })).toBeVisible()
  await expect(page.locator('.map-sidebar .filter-group').last()).toHaveClass(
    /map-locations-group/,
  )
  const palOption = mapLocations
    .locator('.spawn-location-card')
    .filter({ hasText: /^Elphidran$/ })
  await expect(palOption).toBeVisible()
  await palOption.click()

  const pointCount = mapLocations.locator('.filter-group__progress')
  await expect
    .poll(async () => Number.parseInt((await pointCount.textContent())?.split(' ')[0] ?? '0', 10))
    .toBeGreaterThan(0)

  await page.getByRole('button', { name: 'World Tree' }).click()
  await expect(page.locator('.zone-btn--active')).toHaveText(/World Tree/)
  await expect
    .poll(async () => Number.parseInt((await pointCount.textContent())?.split(' ')[0] ?? '0', 10))
    .toBeGreaterThan(0)

  await mapLocations.getByRole('tab', { name: 'Human Locations' }).click()
  const humanOption = mapLocations
    .locator('.spawn-location-card')
    .filter({ hasText: 'World Tree Guardian' })
  await expect(humanOption).toBeVisible()
  await humanOption.click()
  await expect
    .poll(async () => Number.parseInt((await pointCount.textContent())?.split(' ')[0] ?? '0', 10))
    .toBeGreaterThan(0)

  const allMarkersButton = page.locator('.map-sidebar__actions .action-btn').first()
  await expect(allMarkersButton).toHaveText('Hide')
  await allMarkersButton.click()
  await expect(allMarkersButton).toHaveText('All')

  await page.getByRole('button', { name: 'Palpagos Islands' }).click()
  await expect(page.locator('.zone-btn--active')).toHaveText(/Palpagos Islands/)
  await expect(page.locator('.palworld-map-marker')).toHaveCount(0)

  await allMarkersButton.click()
  await expect
    .poll(async () => page.locator('.palworld-map-marker').count())
    .toBeGreaterThan(0)
})

test('shows the live player marker only on the matching map zone', async ({ page }) => {
  let gameX = 0
  let positionRequests = 0
  await page.route('**/player-position/state', async (route) => {
    positionRequests += 1
    await route.fulfill({
      json: {
        ok: true,
        status: 'ready',
        processFound: true,
        readAccess: true,
        pid: 123,
        position: {
          gameX,
          gameY: 0,
          gameZ: 0,
          mapZone: 'palpagos',
          updatedAt: '2026-10-02T12:00:00.000Z',
        },
        error: '',
      },
    })
  })

  await page.goto('/map')
  const playerMarker = page.locator('.palworld-player-location')
  await expect(playerMarker).toHaveCount(1)

  const initialRequests = positionRequests
  gameX = 200_000
  await expect.poll(() => positionRequests).toBeGreaterThan(initialRequests)
  await expect.poll(() =>
    playerMarker.evaluate((marker) => {
      const markerRect = marker.getBoundingClientRect()
      const mapRect = marker.closest('.palworld-map')?.getBoundingClientRect()
      if (!mapRect) return Number.POSITIVE_INFINITY
      return Math.hypot(
        markerRect.left + markerRect.width / 2 - (mapRect.left + mapRect.width / 2),
        markerRect.top + markerRect.height / 2 - (mapRect.top + mapRect.height / 2),
      )
    }),
  ).toBeLessThan(3)

  await page.getByRole('button', { name: 'World Tree' }).click()
  await expect(playerMarker).toHaveCount(0)

  await page.getByRole('button', { name: 'Palpagos Islands' }).click()
  await expect(playerMarker).toHaveCount(1)
})

test('guides to a marker with the 3D arrow and stops it from the sidebar', async ({ page }) => {
  let target: Record<string, unknown> | null = null
  const arrowState = () => ({
    ok: true,
    active: target !== null,
    status: target ? 'guiding' : 'idle',
    target,
    distanceMeters: target ? 45.4 : null,
    message: '',
    error: '',
  })
  await page.route('**/health', (route) =>
    route.fulfill({
      json: { ok: true, version: 'test', anchor: [0, 0], active: false, x: 0, y: 0, label: '' },
    }),
  )
  await page.route('**/player-position/state', (route) => route.fulfill({ status: 503 }))
  await page.route('**/direction-arrow/*', async (route) => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/start')) {
      target = route.request().postDataJSON() as Record<string, unknown>
    } else if (path.endsWith('/stop')) {
      target = null
    }
    await route.fulfill({ json: arrowState() })
  })

  await page.goto('/map')
  await expect(page.locator('.server-dot--online')).toBeVisible()
  await page.locator('.palworld-map-marker').first().dispatchEvent('click')
  await page.getByRole('button', { name: 'Guide me here' }).click()

  const status = page.locator('.direction-arrow-status')
  await expect(status).toContainText('45 m away')
  expect(target).toMatchObject({
    gameX: expect.any(Number) as unknown,
    gameY: expect.any(Number) as unknown,
    gameZ: expect.any(Number) as unknown,
    label: expect.any(String) as unknown,
  })

  const arrivalOption = page.getByLabel('Turn off 3D arrow on arrival')
  await expect(arrivalOption).toBeChecked()
  expect(target).toMatchObject({ stopOnArrival: true })
  const optionRequest = page.waitForRequest('**/direction-arrow/options')
  await arrivalOption.uncheck()
  expect((await optionRequest).postDataJSON()).toEqual({ stopOnArrival: false })

  await status.getByRole('button', { name: 'Stop arrow' }).click()
  await expect(status).toHaveCount(0)
  expect(target).toBeNull()

  // Spawn points are drawn on a canvas: click the one closest to the middle of the map.
  await page.locator('.map-sidebar__actions .action-btn').first().click()
  await page.locator('.spawn-location-card').filter({ hasText: /^Lamball$/ }).click()
  await expect(page.locator('.map-locations-group .filter-group__progress')).toContainText('points')
  const point = await page.locator('.palworld-map canvas').evaluate((element) => {
    const canvas = element as HTMLCanvasElement
    const pixels = canvas.getContext('2d')!.getImageData(0, 0, canvas.width, canvas.height)
    const box = canvas.getBoundingClientRect()
    const map = canvas.closest('.palworld-map')!.getBoundingClientRect()
    const center = { x: map.left + map.width / 2, y: map.top + map.height / 2 }
    let best = { x: 0, y: 0, distance: Number.POSITIVE_INFINITY }
    for (let i = 3; i < pixels.data.length; i += 4) {
      if (pixels.data[i]! < 240 || pixels.data[i - 1]! < 200) continue
      const index = (i - 3) / 4
      const x = box.left + ((index % canvas.width) / canvas.width) * box.width
      const y = box.top + (Math.floor(index / canvas.width) / canvas.height) * box.height
      const distance = Math.hypot(x - center.x, y - center.y)
      if (distance < best.distance) best = { x, y, distance }
    }
    return best
  })
  expect(Number.isFinite(point.distance)).toBe(true)
  await page.mouse.click(point.x, point.y)
  await expect(status).toContainText('Lamball')
  expect(target).toMatchObject({ gameZ: null, label: 'Lamball', stopOnArrival: false })
})
