import { describe, expect, it } from 'vitest'
import { getMarkerHtml, getMarkerIconUrl } from '../src/domain/opggMarkerIcons'
import type { Marker } from '../src/types/opggMarker'

function fieldBoss(displayName: string, level: number, subtype: string): Marker {
  return {
    id: `FieldBoss:${subtype}`,
    type: 'FieldBoss',
    group: 'enemies',
    subtype,
    lat: 0,
    lng: 0,
    gameX: 0,
    gameY: 0,
    gameZ: 0,
    ingameX: 0,
    ingameY: 0,
    ingameZ: 0,
    extra: { displayName, level, name: subtype, id: subtype },
  }
}

describe('alpha pal boss map icons', () => {
  it('uses the custom portrait for a named field boss', () => {
    expect(getMarkerIconUrl(fieldBoss('Faleris Aqua', 66, 'BOSS_Horus_Water'))).toBe(
      '/alpha-icons/faleris-aqua-66.webp',
    )
    expect(getMarkerIconUrl(fieldBoss('Anubis', 55, 'Boss_Anubis'))).toBe('/alpha-icons/anubis-55.webp')
  })

  it('reuses the same pal portrait when only the level differs', () => {
    expect(getMarkerIconUrl(fieldBoss('Dualith', 75, 'BOSS_GrassGolem'))).toBe(
      '/alpha-icons/dualith-55.webp',
    )
  })

  it('uses World Tree portraits when those files exist', () => {
    expect(getMarkerIconUrl(fieldBoss('Aegidron', 79, 'BOSS_DomeArmorDragon'))).toBe(
      '/alpha-icons/aegidron-79.webp',
    )
  })

  it('falls back to the generic field boss icon when no portrait exists', () => {
    expect(getMarkerIconUrl(fieldBoss('Unknown Boss', 1, 'BOSS_Unknown'))).toBe(
      '/opgg-icons/markers/field-boss.webp',
    )
  })

  it('keeps the generic icon on the Field Boss filter chip', () => {
    expect(getMarkerIconUrl({ type: 'FieldBoss', group: 'enemies' } as Marker)).toBe(
      '/opgg-icons/markers/field-boss.webp',
    )
  })

  it('fills the marker circle with the pal portrait', () => {
    const html = getMarkerHtml(fieldBoss('Chillet', 11, 'BOSS_WeaselDragon'), 28, false)
    expect(html).toContain('/alpha-icons/chillet-11.webp')
    expect(html).toContain('background-size:cover')
  })
})
