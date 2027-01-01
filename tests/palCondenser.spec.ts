import { describe, expect, it } from 'vitest'

import { palsNeededForFourStars, sumPalsNeededForFourStars } from '@/domain/palCondenser'

describe('pal condenser', () => {
  it('needs 48 sacrifices from 0 stars and 0 at 4 stars', () => {
    expect(palsNeededForFourStars(0)).toBe(48)
    expect(palsNeededForFourStars(1)).toBe(44)
    expect(palsNeededForFourStars(2)).toBe(36)
    expect(palsNeededForFourStars(3)).toBe(24)
    expect(palsNeededForFourStars(4)).toBe(0)
  })

  it('sums the remaining cost of each selected pal', () => {
    expect(sumPalsNeededForFourStars([0, 2, 4])).toBe(84)
  })
})
