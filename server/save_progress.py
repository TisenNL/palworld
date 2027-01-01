"""Read collected Pal progress from the local Palworld save.

The save is opened read-only. Collected effigies are the true entries of
`RecordData.RelicObtainForInstanceFlag` plus every type map inside
`RecordData.RelicObtainForInstanceFlagByType`. Each GUID is matched to a map
position through `tools/data/effigy-instances.json`.
List checks come from the same player file and `tools/data/list-save-catalog.json`.
Dungeon portal state comes from the matching `Level.sav` and
`tools/data/dungeon-instances.json`.
"""

from __future__ import annotations

import json
import os
import struct
import zlib
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CATALOG_PATH = PROJECT_ROOT / "tools" / "data" / "effigy-instances.json"
LIST_CATALOG_PATH = PROJECT_ROOT / "tools" / "data" / "list-save-catalog.json"
DUNGEON_CATALOG_PATH = PROJECT_ROOT / "tools" / "data" / "dungeon-instances.json"
ZERO_GUID = bytes(16)
FLAG_NAME = b"RelicObtainForInstanceFlag"
BY_TYPE_FLAG = "RelicObtainForInstanceFlagByType"
MATCH_CM = 1.0
LIST_MAPS = (
    ("RelicObtainForInstanceFlag", "effigies", "effigies"),
    ("NoteObtainForInstanceFlag", "notes", "journals"),
    ("FastTravelPointUnlockFlag", "fastTravel", "travel"),
    ("NormalBossDefeatFlag", "alphas", "alphas"),
    ("NormalBossDefeatFlag", "bounties", "bounties"),
    ("TowerBossDefeatFlag", "towers", "towers"),
)
LIST_CATEGORIES = (
    "alphas",
    "bounties",
    "effigies",
    "dungeons",
    "towers",
    "journals",
    "oilrigs",
    "camps",
    "collectibles",
    "travel",
)

_catalog: Optional[list[dict]] = None
_marker_ids: Optional[dict[tuple[float, float], str]] = None
_list_catalog: Optional[dict[str, dict[str, str]]] = None
_dungeon_catalog: Optional[list[dict]] = None
_dungeon_marker_ids: Optional[set[str]] = None
_dungeon_cache_key: Optional[tuple[str, int, int]] = None
_dungeon_cache_value: Optional[dict] = None


def _save_root() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", "")) / "Pal" / "Saved" / "SaveGames"


def decompress_sav(data: bytes) -> bytes:
    if len(data) < 12:
        raise ValueError("Save file is truncated")
    raw_len, comp_len = struct.unpack_from("<II", data, 0)
    magic, kind = data[8:11], data[11]
    payload = data[12:]
    if magic == b"PlZ" and kind == 0x31:
        raw = zlib.decompress(payload)
    elif magic == b"PlZ" and kind == 0x32:
        raw = zlib.decompress(zlib.decompress(payload))
    elif magic == b"PlM" and kind == 0x31:
        try:
            import ooz
        except ImportError as exc:
            raise RuntimeError("Reading this Palworld save needs the pyooz package") from exc
        raw = ooz.decompress(payload[:comp_len], raw_len)
    else:
        raise ValueError(f"Unsupported save format {magic!r}")
    if len(raw) != raw_len or raw[:4] != b"GVAS":
        raise ValueError("Save file did not decompress to a GVAS payload")
    return raw


def _legacy_effigy_guids(gvas: bytes) -> Optional[list[str]]:
    start = gvas.find(FLAG_NAME + b"\x00")
    if start < 0:
        return None
    cursor = start + len(FLAG_NAME) + 1
    cursor = _skip_fstring(gvas, cursor)  # MapProperty
    cursor += 8  # property size
    cursor = _skip_fstring(gvas, cursor)  # key type
    cursor = _skip_fstring(gvas, cursor)  # value type
    cursor += 1  # guid flag
    cursor += 4  # entries to remove
    count = struct.unpack_from("<i", gvas, cursor)[0]
    cursor += 4
    if count < 0 or count > 10_000:
        raise ValueError("The effigy record is not readable")
    found: list[str] = []
    for _ in range(count):
        key, cursor = _read_fstring(gvas, cursor)
        collected = gvas[cursor]
        cursor += 1
        guid = key.strip().upper()
        if collected and len(guid) == 32:
            found.append(guid)
    return found


def _by_type_effigy_guids(gvas: bytes) -> Optional[list[str]]:
    needle = BY_TYPE_FLAG.encode("ascii") + b"\x00"
    at = gvas.find(needle)
    if at < 4:
        return None
    declared = struct.unpack_from("<i", gvas, at - 4)[0]
    if declared != len(needle):
        return None
    cursor = at + len(needle)
    kind, cursor = _read_fstring(gvas, cursor)
    if kind != "ArrayProperty":
        raise ValueError("The typed effigy record is not an array")
    cursor += 8
    inner, cursor = _read_fstring(gvas, cursor)
    if inner != "StructProperty":
        raise ValueError("The typed effigy record is not a struct array")
    if cursor >= len(gvas):
        raise ValueError("The typed effigy record is truncated")
    if gvas[cursor]:
        cursor += 16
    cursor += 1
    count = struct.unpack_from("<i", gvas, cursor)[0]
    cursor += 4
    if count < 0 or count > 64:
        raise ValueError("The typed effigy record is not readable")
    _name, cursor = _read_fstring(gvas, cursor)
    elem_kind, cursor = _read_fstring(gvas, cursor)
    if elem_kind != "StructProperty":
        raise ValueError("The typed effigy record has an unexpected element")
    cursor += 8
    _struct_name, cursor = _read_fstring(gvas, cursor)
    cursor += 16
    if cursor >= len(gvas):
        raise ValueError("The typed effigy record is truncated")
    if gvas[cursor]:
        cursor += 16
    cursor += 1
    found: list[str] = []
    for _ in range(count):
        while True:
            prop, cursor = _read_fstring(gvas, cursor)
            if prop == "None":
                break
            prop_type, cursor = _read_fstring(gvas, cursor)
            cursor += 8
            if prop_type == "EnumProperty":
                _enum_name, cursor = _read_fstring(gvas, cursor)
                cursor += 1
                _enum_value, cursor = _read_fstring(gvas, cursor)
            elif prop_type == "MapProperty":
                _key_ty, cursor = _read_fstring(gvas, cursor)
                _val_ty, cursor = _read_fstring(gvas, cursor)
                cursor += 1
                cursor += 4
                entries = struct.unpack_from("<i", gvas, cursor)[0]
                cursor += 4
                if entries < 0 or entries > 10_000:
                    raise ValueError("The typed effigy flags are not readable")
                for _entry in range(entries):
                    key, cursor = _read_fstring(gvas, cursor)
                    if cursor >= len(gvas):
                        raise ValueError("The typed effigy record is truncated")
                    collected = gvas[cursor]
                    cursor += 1
                    guid = key.strip().upper()
                    if collected and len(guid) == 32:
                        found.append(guid)
            else:
                raise ValueError("The typed effigy record has an unexpected field")
    return found


def collected_effigy_guids(gvas: bytes) -> list[str]:
    legacy = _legacy_effigy_guids(gvas)
    typed = _by_type_effigy_guids(gvas)
    if legacy is None and typed is None:
        raise ValueError("The player save has no effigy record")
    found: list[str] = []
    seen: set[str] = set()
    for guid in (legacy or []) + (typed or []):
        if guid not in seen:
            seen.add(guid)
            found.append(guid)
    return found


def _skip_fstring(data: bytes, cursor: int) -> int:
    _text, cursor = _read_fstring(data, cursor)
    return cursor


def read_true_bool_map(gvas: bytes, name: str) -> list[str]:
    """Return the true keys of a NameProperty -> BoolProperty map, or [] if absent."""
    needle = name.encode("ascii") + b"\x00"
    at = gvas.find(needle)
    if at < 4:
        return []
    declared = struct.unpack_from("<i", gvas, at - 4)[0]
    if declared != len(needle):
        return []
    cursor = at + len(needle)
    kind, cursor = _read_fstring(gvas, cursor)
    if kind != "MapProperty":
        raise ValueError(f"{name} is not a map")
    if cursor + 8 > len(gvas):
        raise ValueError(f"{name} is truncated")
    cursor += 8
    key_ty, cursor = _read_fstring(gvas, cursor)
    val_ty, cursor = _read_fstring(gvas, cursor)
    if key_ty != "NameProperty" or val_ty != "BoolProperty":
        raise ValueError(f"{name} is not a name-to-bool map")
    if cursor >= len(gvas):
        raise ValueError(f"{name} is truncated")
    has_guid = gvas[cursor]
    cursor += 1
    if has_guid:
        cursor += 16
    cursor += 4
    if cursor + 4 > len(gvas):
        raise ValueError(f"{name} is truncated")
    count = struct.unpack_from("<i", gvas, cursor)[0]
    cursor += 4
    if count < 0 or count > 20_000:
        raise ValueError(f"{name} is not readable")
    found: list[str] = []
    for _ in range(count):
        key, cursor = _read_fstring(gvas, cursor)
        if cursor >= len(gvas):
            raise ValueError(f"{name} is truncated")
        if gvas[cursor]:
            found.append(key)
        cursor += 1
    return found


def read_positive_int_map(gvas: bytes, name: str) -> list[str]:
    """Return keys of a NameProperty -> IntProperty map whose value is greater than 0."""
    needle = name.encode("ascii") + b"\x00"
    at = gvas.find(needle)
    if at < 4:
        return []
    declared = struct.unpack_from("<i", gvas, at - 4)[0]
    if declared != len(needle):
        return []
    cursor = at + len(needle)
    kind, cursor = _read_fstring(gvas, cursor)
    if kind != "MapProperty":
        raise ValueError(f"{name} is not a map")
    if cursor + 8 > len(gvas):
        raise ValueError(f"{name} is truncated")
    cursor += 8
    key_ty, cursor = _read_fstring(gvas, cursor)
    val_ty, cursor = _read_fstring(gvas, cursor)
    if key_ty != "NameProperty" or val_ty != "IntProperty":
        raise ValueError(f"{name} is not a name-to-int map")
    if cursor >= len(gvas):
        raise ValueError(f"{name} is truncated")
    has_guid = gvas[cursor]
    cursor += 1
    if has_guid:
        cursor += 16
    cursor += 4
    if cursor + 4 > len(gvas):
        raise ValueError(f"{name} is truncated")
    count = struct.unpack_from("<i", gvas, cursor)[0]
    cursor += 4
    if count < 0 or count > 20_000:
        raise ValueError(f"{name} is not readable")
    found: list[str] = []
    for _ in range(count):
        key, cursor = _read_fstring(gvas, cursor)
        if cursor + 4 > len(gvas):
            raise ValueError(f"{name} is truncated")
        if struct.unpack_from("<i", gvas, cursor)[0] > 0:
            found.append(key)
        cursor += 4
    return found


def _read_fstring(data: bytes, cursor: int) -> tuple[str, int]:
    length = struct.unpack_from("<i", data, cursor)[0]
    cursor += 4
    if length < 0:
        raw = data[cursor:cursor - length * 2]
        return raw.decode("utf-16-le").rstrip("\x00"), cursor - length * 2
    raw = data[cursor:cursor + length]
    return raw.decode("ascii", "replace").rstrip("\x00"), cursor + length


def _load_list_catalog() -> dict[str, dict[str, str]]:
    global _list_catalog
    if _list_catalog is None:
        raw = json.loads(LIST_CATALOG_PATH.read_text(encoding="utf-8"))
        _list_catalog = {
            key: {str(flag): str(item_id) for flag, item_id in rows.items()}
            for key, rows in raw.items()
        }
    return _list_catalog


def _load_catalog() -> list[dict]:
    global _catalog
    if _catalog is None:
        _catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return _catalog


def _marker_id_index() -> dict[tuple[float, float], str]:
    global _marker_ids
    if _marker_ids is None:
        index: dict[tuple[float, float], str] = {}
        for name in ("opgg-markers-palpagos.json", "opgg-markers-worldtree.json"):
            markers = json.loads((PROJECT_ROOT / "public" / name).read_text(encoding="utf-8"))
            for marker in markers:
                if marker.get("type") == "LifmunkEffigy":
                    index[(round(marker["gameX"], 1), round(marker["gameY"], 1))] = marker["id"]
        _marker_ids = index
    return _marker_ids


def _newest_player_save(root: Path) -> Optional[Path]:
    players = [
        path
        for path in root.glob("*/*/Players/*.sav")
        if not path.name.endswith("_dps.sav")
    ]
    if not players:
        return None
    return max(players, key=lambda path: path.stat().st_mtime)


def read_collected_effigies(save_root: Optional[Path] = None) -> dict:
    root = save_root or _save_root()
    player = _newest_player_save(root) if root.is_dir() else None
    if player is None:
        return {
            "ok": True,
            "status": "no_save",
            "collected": 0,
            "matched": 0,
            "markerIds": [],
            "error": "No Palworld save was found",
        }
    try:
        gvas = decompress_sav(player.read_bytes())
        guids = collected_effigy_guids(gvas)
        catalog = {row["guid"]: row for row in _load_catalog()}
        index = _marker_id_index()
        marker_ids: list[str] = []
        for guid in guids:
            row = catalog.get(guid)
            if row is None:
                continue
            marker_id = index.get((round(row["gameX"], 1), round(row["gameY"], 1)))
            if marker_id:
                marker_ids.append(marker_id)
        return {
            "ok": True,
            "status": "ready",
            "collected": len(guids),
            "matched": len(marker_ids),
            "markerIds": marker_ids,
            "error": "",
        }
    except (OSError, ValueError, RuntimeError, struct.error) as exc:
        return {
            "ok": False,
            "status": "error",
            "collected": 0,
            "matched": 0,
            "markerIds": [],
            "error": str(exc),
        }


def _empty_list_checks() -> dict[str, list[str]]:
    return {category: [] for category in LIST_CATEGORIES}


def _list_flag_key(flag: str, catalog_key: str) -> str:
    if catalog_key in {"effigies", "fastTravel"}:
        return flag.strip().upper()
    return flag.strip()


def _catalog_item_id(lookup: dict[str, str], flag: str, catalog_key: str) -> str | None:
    key = _list_flag_key(flag, catalog_key)
    item_id = lookup.get(key)
    if item_id:
        return item_id
    folded = key.casefold()
    for catalog_flag, catalog_id in lookup.items():
        if catalog_flag.casefold() == folded:
            return catalog_id
    return None


def read_list_progress(save_root: Optional[Path] = None) -> dict:
    root = save_root or _save_root()
    player = _newest_player_save(root) if root.is_dir() else None
    if player is None:
        return {
            "ok": True,
            "status": "no_save",
            "matched": 0,
            "checks": _empty_list_checks(),
            "error": "No Palworld save was found",
        }
    try:
        gvas = decompress_sav(player.read_bytes())
        catalog = _load_list_catalog()
        checks = _empty_list_checks()
        seen: dict[str, set[str]] = {category: set() for category in LIST_CATEGORIES}
        maps: dict[str, list[str]] = {}
        for flag_name, catalog_key, category in LIST_MAPS:
            if category == "effigies":
                flags = collected_effigy_guids(gvas)
            else:
                if flag_name not in maps:
                    maps[flag_name] = read_true_bool_map(gvas, flag_name)
                flags = maps[flag_name]
            lookup = catalog.get(catalog_key, {})
            for flag in flags:
                item_id = _catalog_item_id(lookup, flag, catalog_key)
                if item_id and item_id not in seen[category]:
                    seen[category].add(item_id)
                    checks[category].append(item_id)
        # Eye of Cthulhu never writes NormalBossDefeatFlag; a capture is the save record.
        if "YakushimaBoss001" in read_positive_int_map(gvas, "PalCaptureCount"):
            if "eye-of-cthulhu-45" not in seen["alphas"]:
                seen["alphas"].add("eye-of-cthulhu-45")
                checks["alphas"].append("eye-of-cthulhu-45")
        for category in LIST_CATEGORIES:
            checks[category].sort()
        return {
            "ok": True,
            "status": "ready",
            "matched": sum(len(ids) for ids in checks.values()),
            "checks": checks,
            "error": "",
        }
    except (OSError, ValueError, RuntimeError, struct.error, IndexError) as exc:
        return {
            "ok": False,
            "status": "error",
            "matched": 0,
            "checks": _empty_list_checks(),
            "error": str(exc),
        }


def _guid_key(raw: bytes) -> str:
    a, b, c, d = struct.unpack("<IIII", raw)
    return f"{a:08X}{b:08X}{c:08X}{d:08X}"


def _skip_guid(data: bytes, cursor: int) -> int:
    flag = data[cursor]
    cursor += 1
    return cursor + 16 if flag else cursor


def _find_named(gvas: bytes, name: bytes, kind: str) -> int:
    needle = name + b"\x00"
    start = 0
    while True:
        index = gvas.find(needle, start)
        if index < 0:
            raise ValueError(f"{name.decode()} was not found")
        if index >= 4 and struct.unpack_from("<i", gvas, index - 4)[0] == len(needle):
            cursor = index - 4
            _, cursor = _read_fstring(gvas, cursor)
            found, _ = _read_fstring(gvas, cursor)
            if found == kind:
                return index - 4
        start = index + 1


def _parse_struct_fields(gvas: bytes, cursor: int) -> tuple[dict[str, bytes], int]:
    fields: dict[str, bytes] = {}
    while True:
        name, cursor = _read_fstring(gvas, cursor)
        if name == "None":
            return fields, cursor
        kind, cursor = _read_fstring(gvas, cursor)
        size = struct.unpack_from("<q", gvas, cursor)[0]
        cursor += 8
        if kind == "StructProperty":
            _, cursor = _read_fstring(gvas, cursor)
            cursor += 16
            cursor = _skip_guid(gvas, cursor)
            fields[name] = gvas[cursor : cursor + size]
            cursor += size
        elif kind in {"ArrayProperty", "MapProperty"}:
            _, cursor = _read_fstring(gvas, cursor)
            if kind == "MapProperty":
                _, cursor = _read_fstring(gvas, cursor)
            cursor = _skip_guid(gvas, cursor)
            cursor += size
        elif kind == "BoolProperty":
            cursor += 1
            cursor = _skip_guid(gvas, cursor)
        else:
            cursor = _skip_guid(gvas, cursor)
            cursor += size or 0


def dungeon_portal_states(gvas: bytes) -> list[tuple[str, bool]]:
    cursor = _find_named(gvas, b"DungeonPointMarkerSaveData", "ArrayProperty")
    _, cursor = _read_fstring(gvas, cursor)
    _, cursor = _read_fstring(gvas, cursor)
    cursor += 8
    _, cursor = _read_fstring(gvas, cursor)
    cursor = _skip_guid(gvas, cursor)
    count = struct.unpack_from("<i", gvas, cursor)[0]
    cursor += 4
    _, cursor = _read_fstring(gvas, cursor)
    _, cursor = _read_fstring(gvas, cursor)
    cursor += 8
    _, cursor = _read_fstring(gvas, cursor)
    cursor += 16
    cursor = _skip_guid(gvas, cursor)
    rows: list[tuple[str, bool]] = []
    for _ in range(count):
        fields, cursor = _parse_struct_fields(gvas, cursor)
        marker = fields.get("MarkerPointId", b"")
        connected = fields.get("ConnectedDungeonInstanceId", ZERO_GUID)
        if len(marker) != 16 or len(connected) != 16:
            raise ValueError("Dungeon marker row is truncated")
        rows.append((_guid_key(marker), connected != ZERO_GUID))
    return rows


def _load_dungeon_catalog() -> list[dict]:
    global _dungeon_catalog
    if _dungeon_catalog is None:
        _dungeon_catalog = json.loads(DUNGEON_CATALOG_PATH.read_text(encoding="utf-8"))
    return _dungeon_catalog


def _dungeon_marker_ids_on_map() -> set[str]:
    global _dungeon_marker_ids
    if _dungeon_marker_ids is None:
        markers = json.loads(
            (PROJECT_ROOT / "public" / "opgg-markers-palpagos.json").read_text(encoding="utf-8")
        )
        _dungeon_marker_ids = {
            marker["id"]
            for marker in markers
            if marker.get("type") == "Dungeon" and marker.get("subtype") == "portal"
        }
    return _dungeon_marker_ids


def _empty_dungeon_progress(status: str, error: str) -> dict:
    return {
        "ok": status != "error",
        "status": status,
        "matched": 0,
        "active": 0,
        "cooldown": 0,
        "activeMarkerIds": [],
        "cooldownMarkerIds": [],
        "error": error,
    }


def read_dungeon_progress(save_root: Optional[Path] = None) -> dict:
    global _dungeon_cache_key, _dungeon_cache_value
    root = save_root or _save_root()
    player = _newest_player_save(root) if root.is_dir() else None
    if player is None:
        return _empty_dungeon_progress("no_save", "No Palworld save was found")
    level = player.parent.parent / "Level.sav"
    if not level.is_file():
        return _empty_dungeon_progress("no_save", "No Palworld world save was found")
    try:
        stat = level.stat()
        cache_key = (str(level), stat.st_mtime_ns, stat.st_size)
        if cache_key == _dungeon_cache_key and _dungeon_cache_value is not None:
            return dict(_dungeon_cache_value)
        gvas = decompress_sav(level.read_bytes())
        states = dungeon_portal_states(gvas)
        catalog = {row["guid"]: row for row in _load_dungeon_catalog()}
        known = _dungeon_marker_ids_on_map()
        active_ids: list[str] = []
        cooldown_ids: list[str] = []
        for guid, active in states:
            row = catalog.get(guid)
            if row is None:
                continue
            marker_id = row.get("markerId")
            if not marker_id or marker_id not in known:
                continue
            if active:
                active_ids.append(marker_id)
            else:
                cooldown_ids.append(marker_id)
        active_ids.sort()
        cooldown_ids.sort()
        result = {
            "ok": True,
            "status": "ready",
            "matched": len(active_ids) + len(cooldown_ids),
            "active": len(active_ids),
            "cooldown": len(cooldown_ids),
            "activeMarkerIds": active_ids,
            "cooldownMarkerIds": cooldown_ids,
            "error": "",
        }
        _dungeon_cache_key = cache_key
        _dungeon_cache_value = result
        return dict(result)
    except (OSError, ValueError, RuntimeError, struct.error, IndexError) as exc:
        return _empty_dungeon_progress("error", str(exc))
