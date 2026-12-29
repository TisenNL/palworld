export function isDungeonPortalMarker(marker: {
  type: string
  subtype?: string | null | undefined
}): boolean {
  return marker.type === 'Dungeon' && marker.subtype === 'portal'
}
