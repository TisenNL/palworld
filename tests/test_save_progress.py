from __future__ import annotations

import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from server.save_progress import (
    collected_effigy_guids,
    decompress_sav,
    dungeon_portal_states,
    read_collected_effigies,
    read_dungeon_progress,
    read_list_progress,
    read_positive_int_map,
    read_true_bool_map,
)


def _fstring(text: str) -> bytes:
    raw = text.encode("ascii") + b"\x00"
    return struct.pack("<i", len(raw)) + raw


def _player_gvas(entries: list[tuple[str, bool]]) -> bytes:
    body = bytearray(b"GVAS")
    body += FLAG_NAME_BLOCK(entries)
    return bytes(body)


def _lists_gvas(maps: dict[str, list[tuple[str, bool]]]) -> bytes:
    body = bytearray(b"GVAS")
    for name, entries in maps.items():
        body += FLAG_NAME_BLOCK(entries, name)
    return bytes(body)


def INT_MAP_BLOCK(entries: list[tuple[str, int]], name: str) -> bytes:
    payload = name.encode("ascii") + b"\x00"
    block = bytearray(struct.pack("<i", len(payload)) + payload)
    block += _fstring("MapProperty")
    block += struct.pack("<Q", 0)
    block += _fstring("NameProperty")
    block += _fstring("IntProperty")
    block += b"\x00"
    block += struct.pack("<i", 0)
    block += struct.pack("<i", len(entries))
    for key, value in entries:
        block += _fstring(key)
        block += struct.pack("<i", value)
    return bytes(block)


def FLAG_NAME_BLOCK(entries: list[tuple[str, bool]], name: str = "RelicObtainForInstanceFlag") -> bytes:
    payload = name.encode("ascii") + b"\x00"
    block = bytearray(struct.pack("<i", len(payload)) + payload)
    block += _fstring("MapProperty")
    block += struct.pack("<Q", 0)
    block += _fstring("NameProperty")
    block += _fstring("BoolProperty")
    block += b"\x00"
    block += struct.pack("<i", 0)
    block += struct.pack("<i", len(entries))
    for guid, collected in entries:
        block += _fstring(guid)
        block += b"\x01" if collected else b"\x00"
    return bytes(block)


def _by_type_block(entries: list[tuple[str, list[tuple[str, bool]]]]) -> bytes:
    name = "RelicObtainForInstanceFlagByType"
    payload = name.encode("ascii") + b"\x00"
    block = bytearray(struct.pack("<i", len(payload)) + payload)
    block += _fstring("ArrayProperty")
    block += struct.pack("<Q", 0)
    block += _fstring("StructProperty")
    block += b"\x00"
    block += struct.pack("<i", len(entries))
    block += _fstring(name)
    block += _fstring("StructProperty")
    block += struct.pack("<Q", 0)
    block += _fstring("PalRelicObtainFlagSaveEntry")
    block += bytes(16)
    block += b"\x00"
    for relic_type, flags in entries:
        block += _fstring("Type")
        block += _fstring("EnumProperty")
        block += struct.pack("<Q", 0)
        block += _fstring("EPalRelicType")
        block += b"\x00"
        block += _fstring(relic_type)
        block += _fstring("Flags")
        block += _fstring("MapProperty")
        block += struct.pack("<Q", 0)
        block += _fstring("NameProperty")
        block += _fstring("BoolProperty")
        block += b"\x00"
        block += struct.pack("<i", 0)
        block += struct.pack("<i", len(flags))
        for guid, collected in flags:
            block += _fstring(guid)
            block += b"\x01" if collected else b"\x00"
        block += _fstring("None")
    return bytes(block)


def _guid_bytes(text: str) -> bytes:
    parts = [int(text[index : index + 8], 16) for index in range(0, 32, 8)]
    return struct.pack("<IIII", *parts)


def _struct_field(name: str, struct_name: str, payload: bytes) -> bytes:
    block = bytearray(_fstring(name))
    block += _fstring("StructProperty")
    block += struct.pack("<Q", len(payload))
    block += _fstring(struct_name)
    block += bytes(16)
    block += b"\x00"
    block += payload
    return bytes(block)


def _dungeon_gvas(rows: list[tuple[str, bool]]) -> bytes:
    body = bytearray()
    for guid, active in rows:
        body += _struct_field("MarkerPointId", "Guid", _guid_bytes(guid))
        body += _struct_field("NextRespawnGameTime", "GameDateTime", bytes(54))
        connected = bytes(16) if not active else _guid_bytes("1" * 32)
        body += _struct_field("ConnectedDungeonInstanceId", "Guid", connected)
        body += _fstring("None")
    header = bytearray(b"GVAS")
    header += _fstring("DungeonPointMarkerSaveData")
    header += _fstring("ArrayProperty")
    header += struct.pack("<Q", 0)
    header += _fstring("StructProperty")
    header += b"\x00"
    header += struct.pack("<i", len(rows))
    header += _fstring("DungeonPointMarkerSaveData")
    header += _fstring("StructProperty")
    header += struct.pack("<Q", 0)
    header += _fstring("PalDungeonPointMarkerSaveData")
    header += bytes(16)
    header += b"\x00"
    header += body
    return bytes(header)


def _plz(gvas: bytes) -> bytes:
    payload = zlib.compress(gvas)
    return struct.pack("<II", len(gvas), len(payload)) + b"PlZ1" + payload


class SaveProgressTest(unittest.TestCase):
    def test_reads_only_collected_guids(self):
        gvas = _player_gvas([
            ("A" * 32, True),
            ("B" * 32, False),
            ("C" * 32, True),
        ])
        self.assertEqual(["A" * 32, "C" * 32], collected_effigy_guids(gvas))

    def test_decompresses_a_zlib_save(self):
        gvas = _player_gvas([("D" * 32, True)])
        self.assertEqual(gvas, decompress_sav(_plz(gvas)))

    def test_reports_a_missing_save_without_raising(self):
        with tempfile.TemporaryDirectory() as folder:
            state = read_collected_effigies(Path(folder))
        self.assertEqual("no_save", state["status"])
        self.assertEqual([], state["markerIds"])

    def test_matches_a_collected_guid_to_its_map_marker(self):
        from server.save_progress import _load_catalog, _marker_id_index

        row = _load_catalog()[0]
        marker_id = _marker_id_index()[(round(row["gameX"], 1), round(row["gameY"], 1))]
        gvas = _player_gvas([(row["guid"], True), ("E" * 32, True)])
        with tempfile.TemporaryDirectory() as folder:
            player = Path(folder) / "1" / "world" / "Players"
            player.mkdir(parents=True)
            (player / "0001.sav").write_bytes(_plz(gvas))
            state = read_collected_effigies(Path(folder))
        self.assertEqual("ready", state["status"])
        self.assertEqual(2, state["collected"])
        self.assertEqual([marker_id], state["markerIds"])

    def test_reads_true_keys_from_a_name_bool_map(self):
        gvas = _lists_gvas({
            "NoteObtainForInstanceFlag": [("Day2", True), ("Day8", False), ("GrassBoss1", True)],
        })
        self.assertEqual(["Day2", "GrassBoss1"], read_true_bool_map(gvas, "NoteObtainForInstanceFlag"))
        self.assertEqual([], read_true_bool_map(gvas, "TowerBossDefeatFlag"))

    def test_marks_list_ids_from_save_flags(self):
        from server.save_progress import _load_list_catalog

        catalog = _load_list_catalog()
        relic = next(iter(catalog["effigies"]))
        travel = next(iter(catalog["fastTravel"]))
        gvas = _lists_gvas({
            "RelicObtainForInstanceFlag": [(relic, True), ("E" * 32, True)],
            "NoteObtainForInstanceFlag": [("Day2", True), ("ForestBoss4", True), ("Day8", False)],
            "FastTravelPointUnlockFlag": [(travel.lower(), True)],
            "NormalBossDefeatFlag": [
                ("1_10_plain_F_Boss_FairyDragon", True),
                ("BOSS_Female_People03", True),
                ("unknown-spawner", True),
            ],
            "TowerBossDefeatFlag": [("BOSS_BATTLE_NAME_GrassBoss", True)],
        })
        with tempfile.TemporaryDirectory() as folder:
            player = Path(folder) / "1" / "world" / "Players"
            player.mkdir(parents=True)
            (player / "0001.sav").write_bytes(_plz(gvas))
            state = read_list_progress(Path(folder))
        self.assertEqual("ready", state["status"])
        self.assertEqual([catalog["effigies"][relic]], state["checks"]["effigies"])
        self.assertEqual(
            sorted([catalog["notes"]["Day2"], catalog["notes"]["ForestBoss4"]]),
            state["checks"]["journals"],
        )
        self.assertEqual([catalog["fastTravel"][travel]], state["checks"]["travel"])
        self.assertEqual(["chillet-11"], state["checks"]["alphas"])
        self.assertEqual([catalog["bounties"]["BOSS_Female_People03"]], state["checks"]["bounties"])
        self.assertEqual(
            ["tower-rayne-syndicate-boss-zoe-grizzbolt-lv10"],
            state["checks"]["towers"],
        )
        self.assertEqual([], state["checks"]["dungeons"])
        self.assertEqual(7, state["matched"])

    def test_marks_serial_borrower_pinch_when_flag_case_differs(self):
        gvas = _lists_gvas({
            "RelicObtainForInstanceFlag": [("A" * 32, False)],
            "NormalBossDefeatFlag": [("BOSS_Police_Old", True)],
        })
        with tempfile.TemporaryDirectory() as folder:
            player = Path(folder) / "1" / "world" / "Players"
            player.mkdir(parents=True)
            (player / "0001.sav").write_bytes(_plz(gvas))
            state = read_list_progress(Path(folder))
        self.assertEqual(["bounty-serial-borrower-pinch-57"], state["checks"]["bounties"])

    def test_marks_eye_of_cthulhu_from_capture_count(self):
        gvas = _lists_gvas({
            "RelicObtainForInstanceFlag": [("A" * 32, False)],
            "NormalBossDefeatFlag": [("1_10_plain_F_Boss_FairyDragon", True)],
        }) + INT_MAP_BLOCK([("YakushimaBoss001", 1), ("YakushimaBoss001_Small", 3)], "PalCaptureCount")
        self.assertEqual(["YakushimaBoss001", "YakushimaBoss001_Small"], read_positive_int_map(gvas, "PalCaptureCount"))
        with tempfile.TemporaryDirectory() as folder:
            player = Path(folder) / "1" / "world" / "Players"
            player.mkdir(parents=True)
            (player / "0001.sav").write_bytes(_plz(gvas))
            state = read_list_progress(Path(folder))
        self.assertEqual("ready", state["status"])
        self.assertEqual(["chillet-11", "eye-of-cthulhu-45"], state["checks"]["alphas"])

    def test_reads_relaxaurus_guids_from_the_typed_effigy_record(self):
        from server.save_progress import _load_list_catalog

        catalog = _load_list_catalog()
        relax = "550EDF6940B6ED14E7766ABEAF65F0C9"
        gvas = b"GVAS" + _by_type_block([
            ("EPalRelicType::CapturePower", [("A" * 32, True)]),
            ("EPalRelicType::ExpBonus", [(relax, True), ("B" * 32, False)]),
        ])
        self.assertEqual(["A" * 32, relax], collected_effigy_guids(gvas))
        with tempfile.TemporaryDirectory() as folder:
            player = Path(folder) / "1" / "world" / "Players"
            player.mkdir(parents=True)
            (player / "0001.sav").write_bytes(_plz(gvas))
            state = read_list_progress(Path(folder))
        self.assertEqual("ready", state["status"])
        self.assertEqual([catalog["effigies"][relax]], state["checks"]["effigies"])

    def test_reports_a_missing_save_for_lists_without_raising(self):
        with tempfile.TemporaryDirectory() as folder:
            state = read_list_progress(Path(folder))
        self.assertEqual("no_save", state["status"])
        self.assertEqual([], state["checks"]["journals"])

    def test_reads_active_and_cooldown_dungeon_portals(self):
        catalog = json.loads(
            (Path(__file__).resolve().parent.parent / "tools" / "data" / "dungeon-instances.json").read_text(
                encoding="utf-8"
            )
        )
        active = catalog[0]
        cooldown = catalog[1]
        gvas = _dungeon_gvas([(active["guid"], True), (cooldown["guid"], False)])
        self.assertEqual(
            [(active["guid"], True), (cooldown["guid"], False)],
            dungeon_portal_states(gvas),
        )
        with tempfile.TemporaryDirectory() as folder:
            world = Path(folder) / "1" / "world"
            player = world / "Players"
            player.mkdir(parents=True)
            (player / "0001.sav").write_bytes(_plz(b"GVAS"))
            (world / "Level.sav").write_bytes(_plz(gvas))
            state = read_dungeon_progress(Path(folder))
        self.assertEqual("ready", state["status"])
        self.assertEqual([active["markerId"]], state["activeMarkerIds"])
        self.assertEqual([cooldown["markerId"]], state["cooldownMarkerIds"])
        self.assertEqual(1, state["active"])
        self.assertEqual(1, state["cooldown"])

    def test_reports_a_missing_save_for_dungeons_without_raising(self):
        with tempfile.TemporaryDirectory() as folder:
            state = read_dungeon_progress(Path(folder))
        self.assertEqual("no_save", state["status"])
        self.assertEqual([], state["activeMarkerIds"])


if __name__ == "__main__":
    unittest.main()
