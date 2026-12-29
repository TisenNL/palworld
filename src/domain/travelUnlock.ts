export function isTravelMarkerType(type: string): boolean {
  return type === 'FastTravels' || type === 'WatchTower'
}

export function travelCoordKey(x: number, y: number): string {
  return `${x},${y}`
}
