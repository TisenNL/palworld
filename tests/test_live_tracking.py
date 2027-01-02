from __future__ import annotations

import unittest

from server.live_eggs import split_pal_id
from server.live_tracking import (
    classify_actor,
    humanize_token,
    is_wild_pal_controller,
    item_label,
    live_track_actor_present,
    object_label,
    pal_hp_alive,
    pal_id_from_class,
)


class LiveTrackingHelpersTest(unittest.TestCase):
    def test_reads_boss_character_ids_from_live_pals(self):
        self.assertEqual(("LazyCatFish", True), split_pal_id("Boss_LazyCatFish"))
        self.assertEqual(("Alpaca", False), split_pal_id("Alpaca"))

    def test_classifies_loaded_world_actors(self):
        self.assertEqual("mineables", classify_actor("BP_MapObject_DamagableRock0002_C"))
        self.assertEqual("gatherables", classify_actor("BP_MapObject_PickupItem_Log_C"))
        self.assertEqual("effigies", classify_actor("BP_LevelObject_Relic_C"))
        self.assertEqual("treasures", classify_actor("BP_MapObject_TreasureBox_C"))
        self.assertIsNone(classify_actor("BP_MapObject_FishingJunkSpot_Rank1_A_C"))
        self.assertEqual(
            "treasures",
            classify_actor("BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank2_C"),
        )
        self.assertIsNone(classify_actor("BP_MapObject_TreasureBox_VisibleContent_AdjustFloor_C"))
        self.assertEqual("loot", classify_actor("BP_Item_Paldium_C"))
        self.assertEqual("fishable", classify_actor("BP_FishShadow004_StuffedShark_C"))
        self.assertIsNone(classify_actor("BP_FishingSpot_A_River_Common_C"))
        self.assertIsNone(classify_actor("BP_MapObject_PickupItem_PalEgg_Fire_C"))
        self.assertIsNone(classify_actor("BP_PalMapObjectSpawner_RockCopper_C"))
        self.assertTrue(is_wild_pal_controller("BP_MonsterAIController_Wild_C"))
        self.assertFalse(is_wild_pal_controller("BP_MonsterAIController_BaseCamp_C"))
        self.assertFalse(is_wild_pal_controller("BP_MonsterAIController_Otomo_C"))
        self.assertFalse(is_wild_pal_controller(""))
        self.assertTrue(pal_hp_alive((3290000).to_bytes(8, "little", signed=True)))
        self.assertFalse(pal_hp_alive((0).to_bytes(8, "little", signed=True)))
        self.assertFalse(pal_hp_alive(None))

    def test_labels_pals_and_objects(self):
        self.assertEqual(("Alpaca", False), pal_id_from_class("BP_Alpaca_Normal_C"))
        self.assertEqual(("IceHorse", True), pal_id_from_class("BP_IceHorse_BOSS_C"))
        self.assertEqual("Log", object_label("BP_MapObject_PickupItem_Log_C", "gatherables"))
        self.assertEqual("Ore node", object_label("BP_MapObject_DamagableRock0002_C", "mineables"))
        self.assertEqual("Craft Speed up1", humanize_token("CraftSpeed_up1"))
        self.assertEqual("ALL Attack up1", humanize_token("PAL_ALL_Attack_up1"))
        self.assertEqual("Treasure Chest", object_label("BP_MapObject_TreasureBox_C", "treasures"))
        self.assertEqual(
            "Junk Pile",
            object_label("BP_MapObject_TreasureBox_RequiredLongHold_Junk_C", "treasures"),
        )
        self.assertEqual(
            "Salvage Site",
            object_label("BP_MapObject_TreasureBox_FishingJunkSpot_Junk_Rank2_C", "treasures"),
        )
        self.assertEqual("Gold Coin", item_label("Money"))
        self.assertEqual("Paldium Fragment", item_label("Pal_crystal_S"))
        self.assertEqual("Small Pal Soul", item_label("PalUpgradeStone"))
        self.assertEqual("Simple Bait", item_label("FishingBait"))
        self.assertEqual("Coralum Ore", item_label("ManganeseOre"))
        self.assertEqual("Coralum Ingot", item_label("ManganeseIngot"))
        self.assertEqual("Effigy", object_label("BP_LevelObject_Relic_C", "effigies"))

    def test_present_requires_an_actor_id(self):
        result = live_track_actor_present("")
        self.assertFalse(result["ok"])
        self.assertFalse(result["present"])
