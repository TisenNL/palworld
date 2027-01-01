/** Pal Essence Condenser costs since 1.0: 4, then 8, then 12, then 24. */
export const CONDENSER_STEP_COSTS = [4, 8, 12, 24] as const

export function palsNeededForFourStars(stars: number): number {
  const current = Math.max(0, Math.min(4, Math.trunc(stars)))
  return CONDENSER_STEP_COSTS.slice(current).reduce((sum, cost) => sum + cost, 0)
}

export function sumPalsNeededForFourStars(starsList: number[]): number {
  return starsList.reduce((sum, stars) => sum + palsNeededForFourStars(stars), 0)
}
