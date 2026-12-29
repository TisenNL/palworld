from __future__ import annotations

import unittest

from server.live_eggs import egg_label, pal_label, split_pal_id


class LiveEggLabelsTest(unittest.TestCase):
    def test_names_common_and_element_eggs(self):
        self.assertEqual("Common Egg", egg_label("PalEgg_Normal_01"))
        self.assertEqual("Large Common Egg", egg_label("PalEgg_Normal_03"))
        self.assertEqual("Scorching Egg", egg_label("PalEgg_Fire_01"))
        self.assertEqual("Large Frozen Egg", egg_label("PalEgg_Ice_03"))
        self.assertEqual("Huge Rocky Egg", egg_label("PalEgg_Earth_05"))

    def test_marks_boss_character_ids_as_alpha(self):
        self.assertEqual(("Boar", True), split_pal_id("BOSS_Boar"))
        self.assertEqual(("LavaGirl", False), split_pal_id("LavaGirl"))
        pal_id, name, alpha = pal_label("BOSS_Kitsunebi_Ice")
        self.assertEqual("Kitsunebi_Ice", pal_id)
        self.assertEqual("Foxparks Cryst Alpha", name)
        self.assertTrue(alpha)
        self.assertEqual(("LavaGirl", "Flambelle", False), pal_label("LavaGirl"))


if __name__ == "__main__":
    unittest.main()
