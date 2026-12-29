from __future__ import annotations

import unittest

from server.live_eggs import (
    egg_label,
    merge_remembered_eggs,
    pal_label,
    present_remembered_eggs,
    split_pal_id,
)


def _egg(
    egg_id: str,
    *,
    pal_id: str = "LavaGirl",
    pal_name: str = "Flambelle",
    game_x: float = 10_000,
    game_y: float = 0,
    game_z: float = 0,
) -> dict:
    return {
        "id": egg_id,
        "eggId": "PalEgg_Fire_01",
        "eggName": "Scorching Egg",
        "palId": pal_id,
        "palName": pal_name,
        "alpha": False,
        "gameX": game_x,
        "gameY": game_y,
        "gameZ": game_z,
        "mapZone": "palpagos",
    }


class LiveEggLabelsTest(unittest.TestCase):
    def test_names_common_and_element_eggs(self):
        self.assertEqual("Common Egg", egg_label("PalEgg_Normal_01"))
        self.assertEqual("Large Common Egg", egg_label("PalEgg_Normal_03"))
        self.assertEqual("Scorching Egg", egg_label("PalEgg_Fire_01"))
        self.assertEqual("Large Frozen Egg", egg_label("PalEgg_Ice_03"))
        self.assertEqual("Huge Rocky Egg", egg_label("PalEgg_Earth_05"))
        self.assertEqual("Frozen Egg", egg_label("PalEgg_Ice_02"))
        self.assertEqual("Common Egg", egg_label("PalEgg_Normal_02"))
        self.assertEqual("Large Dark Egg", egg_label("PalEgg_Dark_04"))
        self.assertEqual("Large Common Egg", egg_label("PalEgg_Normal_04"))
        self.assertEqual("Ominous Egg", egg_label("PalEgg_WorldTree_01"))
        self.assertEqual("Large Ominous Egg", egg_label("PalEgg_WorldTree_04"))
        self.assertEqual("Huge Mutated Egg", egg_label("PalEgg_MutationPal_05"))
        self.assertEqual("Huge Mutated Egg", egg_label("PalEgg_MutationPal"))
        self.assertEqual("Radiant Mutated Egg", egg_label("PalEgg_SpecialMutationPal_02"))
        self.assertEqual("Astralym Egg", egg_label("PalEgg_WorldTreeDragon_01"))

    def test_marks_boss_character_ids_as_alpha(self):
        self.assertEqual(("Boar", True), split_pal_id("BOSS_Boar"))
        self.assertEqual(("LavaGirl", False), split_pal_id("LavaGirl"))
        pal_id, name, alpha = pal_label("BOSS_Kitsunebi_Ice")
        self.assertEqual("Kitsunebi_Ice", pal_id)
        self.assertEqual("Foxparks Cryst Alpha", name)
        self.assertTrue(alpha)
        self.assertEqual(("LavaGirl", "Flambelle", False), pal_label("LavaGirl"))

    def test_maps_game_character_ids_that_differ_only_by_case(self):
        self.assertEqual(("WereWolf_Ice", "Loupmoon Cryst", False), pal_label("WereWolf_Ice"))
        self.assertEqual(("GhostAnglerFish", "Ghangler", False), pal_label("GhostAnglerFish"))
        pal_id, name, alpha = pal_label("BOSS_WereWolf_Ice")
        self.assertEqual("WereWolf_Ice", pal_id)
        self.assertEqual("Loupmoon Cryst Alpha", name)
        self.assertTrue(alpha)


class RememberedEggsTest(unittest.TestCase):
    def test_keeps_an_egg_after_the_player_walks_away(self):
        cached = {"nest-a": _egg("nest-a")}
        merged = merge_remembered_eggs(cached, [], (0.0, 0.0, 0.0))
        presented = present_remembered_eggs(merged, [], (0.0, 0.0, 0.0))

        self.assertEqual(["nest-a"], list(merged))
        self.assertEqual("Flambelle", presented[0]["palName"])
        self.assertFalse(presented[0]["loaded"])
        self.assertEqual(100.0, presented[0]["distanceMeters"])

    def test_drops_the_egg_when_the_player_is_close_and_it_is_gone(self):
        cached = {"nest-a": _egg("nest-a", game_x=1_000)}
        merged = merge_remembered_eggs(cached, [], (0.0, 0.0, 0.0))
        self.assertEqual({}, merged)

    def test_replaces_the_pal_only_when_a_new_egg_takes_the_nest(self):
        cached = {"old": _egg("old", pal_id="LavaGirl", pal_name="Flambelle")}
        live = [_egg("new", pal_id="SheepBall", pal_name="Lamball", game_x=10_100)]
        merged = merge_remembered_eggs(cached, live, (0.0, 0.0, 0.0))

        self.assertEqual(["new"], list(merged))
        self.assertEqual("Lamball", merged["new"]["palName"])

    def test_keeps_the_first_known_pal_for_the_same_egg(self):
        cached = {"nest-a": _egg("nest-a", pal_id="LavaGirl", pal_name="Flambelle")}
        live = [_egg("nest-a", pal_id="", pal_name="Unknown")]
        merged = merge_remembered_eggs(cached, live, (20_000.0, 0.0, 0.0))

        self.assertEqual("Flambelle", merged["nest-a"]["palName"])
        self.assertEqual("LavaGirl", merged["nest-a"]["palId"])

    def test_fills_in_the_pal_when_the_first_reading_was_unknown(self):
        cached = {"nest-a": _egg("nest-a", pal_id="", pal_name="Unknown")}
        live = [_egg("nest-a")]
        merged = merge_remembered_eggs(cached, live, (0.0, 0.0, 0.0))
        self.assertEqual("Flambelle", merged["nest-a"]["palName"])

    def test_relabels_remembered_internal_pal_ids(self):
        cached = {
            "nest-a": _egg("nest-a", pal_id="WereWolf_Ice", pal_name="WereWolf_Ice"),
        }
        merged = merge_remembered_eggs(cached, [], (0.0, 0.0, 0.0))
        presented = present_remembered_eggs(merged, [], (0.0, 0.0, 0.0))

        self.assertEqual("Loupmoon Cryst", merged["nest-a"]["palName"])
        self.assertEqual("Loupmoon Cryst", presented[0]["palName"])

    def test_relabels_remembered_internal_egg_ids(self):
        cached = {
            "nest-a": _egg("nest-a"),
        }
        cached["nest-a"]["eggId"] = "PalEgg_Ice_02"
        cached["nest-a"]["eggName"] = "PalEgg_Ice_02"
        merged = merge_remembered_eggs(cached, [], (0.0, 0.0, 0.0))
        presented = present_remembered_eggs(merged, [], (0.0, 0.0, 0.0))

        self.assertEqual("Frozen Egg", merged["nest-a"]["eggName"])
        self.assertEqual("Frozen Egg", presented[0]["eggName"])


if __name__ == "__main__":
    unittest.main()
