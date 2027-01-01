from __future__ import annotations

import unittest

from server.base_pals import species_code, stars_from_rank


class BasePalHelpersTests(unittest.TestCase):
    def test_missing_rank_is_zero_stars(self) -> None:
        self.assertEqual(stars_from_rank(None), 0)
        self.assertEqual(stars_from_rank(1), 0)
        self.assertEqual(stars_from_rank(5), 4)

    def test_alpha_prefix_keeps_species(self) -> None:
        self.assertEqual(species_code("BOSS_KingBahamut"), "KingBahamut")
        self.assertEqual(species_code("KingBahamut"), "KingBahamut")
