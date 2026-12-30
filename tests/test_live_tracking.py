from __future__ import annotations

import unittest

from server.live_eggs import split_pal_id
from server.live_tracking import classify_actor, humanize_token, object_label, pal_id_from_class


class LiveTrackingHelpersTest(unittest.TestCase):
    def test_reads_boss_character_ids_from_live_pals(self):
        self.assertEqual(("LazyCatFish", True), split_pal_id("Boss_LazyCatFish"))
        self.assertEqual(("Alpaca", False), split_pal_id("Alpaca"))

    def test_classifies_loaded_world_actors(self):
        self.assertEqual("mineables", classify_actor("BP_MapObject_DamagableRock0002_C"))
        self.assertEqual("gatherables", classify_actor("BP_MapObject_PickupItem_Log_C"))
        self.assertEqual("effigies", classify_actor("BP_LevelObject_Relic_C"))
        self.assertEqual("treasures", classify_actor("BP_MapObject_TreasureBox_C"))
        self.assertEqual("loot", classify_actor("BP_Item_Paldium_C"))
        self.assertEqual("fishable", classify_actor("BP_FishShadow004_StuffedShark_C"))
        self.assertIsNone(classify_actor("BP_FishingSpot_A_River_Common_C"))
        self.assertIsNone(classify_actor("BP_MapObject_PickupItem_PalEgg_Fire_C"))
        self.assertIsNone(classify_actor("BP_PalMapObjectSpawner_RockCopper_C"))

    def test_labels_pals_and_objects(self):
        self.assertEqual(("Alpaca", False), pal_id_from_class("BP_Alpaca_Normal_C"))
        self.assertEqual(("IceHorse", True), pal_id_from_class("BP_IceHorse_BOSS_C"))
        self.assertEqual("Log", object_label("BP_MapObject_PickupItem_Log_C", "gatherables"))
        self.assertEqual("Ore node", object_label("BP_MapObject_DamagableRock0002_C", "mineables"))
        self.assertEqual("Craft Speed up1", humanize_token("CraftSpeed_up1"))
        self.assertEqual("ALL Attack up1", humanize_token("PAL_ALL_Attack_up1"))
        self.assertEqual("Treasure chest", object_label("BP_MapObject_TreasureBox_C", "treasures"))
        self.assertEqual("Effigy", object_label("BP_LevelObject_Relic_C", "effigies"))
