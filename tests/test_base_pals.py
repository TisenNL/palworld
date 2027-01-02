from __future__ import annotations

import unittest

from server.base_pals import owned_species_from_world, species_code, stars_from_rank


class BasePalHelpersTests(unittest.TestCase):
    def test_missing_rank_is_zero_stars(self) -> None:
        self.assertEqual(stars_from_rank(None), 0)
        self.assertEqual(stars_from_rank(1), 0)
        self.assertEqual(stars_from_rank(5), 4)

    def test_alpha_prefix_keeps_species(self) -> None:
        self.assertEqual(species_code("BOSS_KingBahamut"), "KingBahamut")
        self.assertEqual(species_code("Boss_KingBahamut"), "KingBahamut")
        self.assertEqual(species_code("KingBahamut"), "KingBahamut")

    def test_owned_species_skips_players_and_collapses_alphas(self) -> None:
        def entry(character_id: str, player: bool = False) -> dict:
            return {
                "value": {
                    "RawData": {
                        "value": {
                            "object": {
                                "SaveParameter": {
                                    "value": {
                                        "CharacterID": {"value": character_id},
                                        "IsPlayer": {"value": player},
                                    }
                                }
                            }
                        }
                    }
                }
            }

        world = {
            "CharacterSaveParameterMap": {
                "value": [
                    entry("KingBahamut"),
                    entry("BOSS_KingBahamut"),
                    entry("SheepBall"),
                    entry("Player", True),
                ]
            }
        }
        self.assertEqual(owned_species_from_world(world), ["KingBahamut", "SheepBall"])
