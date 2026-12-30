"""Read loaded wild eggs and the Pal inside each one, without writing game memory."""

from __future__ import annotations

import json
import math
import os
import struct
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

from .player_position import (
    ACTOR_ROOT_COMPONENT_OFFSET,
    LOCATION_VECTOR_OFFSET,
    _open_game_session,
    _position_zone,
    _process_image_path,
    _process_module_base,
    _read_local_player_actor_address,
    _read_player_position_from_memory,
    _read_pointer,
    _valid_pointer,
)

# Build-specific offsets validated on Steam build 27405241.
NAME_POOL_RVA = 0x90F4650
WORLD_LEVELS_OFFSET = 0x170
LEVEL_ACTORS_OFFSET = 0x98
ACTOR_MAP_OBJECT_MODEL_OFFSET = 0x3C0
MAP_OBJECT_CONCRETE_MODEL_OFFSET = 0x238
MAP_OBJECT_INSTANCE_ID_OFFSET = 0x14C
CONCRETE_MODULE_ARRAY_OFFSET = 0xC8
MODULE_ARRAY_ITEMS_OFFSET = 0x108
MODULE_REP_INFO_SIZE = 0x18
MODULE_REP_INFO_MODULE_OFFSET = 0x10
VISUAL_STATIC_ITEM_ID_OFFSET = 0x260
ITEM_CONTAINER_TARGET_OFFSET = 0x78
ITEM_CONTAINER_SLOTS_OFFSET = 0x70
ITEM_SLOT_ITEM_ID_OFFSET = 0x12C
DYNAMIC_ITEM_ID_SIZE = 0x20
DYNAMIC_EGG_STATIC_ID_OFFSET = 0x60
DYNAMIC_EGG_CHARACTER_ID_OFFSET = 0x70
WORLD_SUBSYSTEM_COLLECTION_OFFSET = 0x7E0
DYNAMIC_ITEM_SUBSYSTEM_OFFSET = 0x218
DYNAMIC_ITEM_SERVER_MAP_OFFSET = 0xB0
DYNAMIC_ITEM_MAP_STRIDE = 0x30
UOBJECT_CLASS_OFFSET = 0x10
UOBJECT_NAME_OFFSET = 0x18
UOBJECT_OUTER_OFFSET = 0x20

EGG_ACTOR_PREFIX = "BP_MapObject_PickupItem_PalEgg"
EGG_MODEL_CLASS = "PalMapObjectPalEggModel"
EGG_MODULE_CLASS = "PalMapObjectItemContainerModule"
EGG_CONTAINER_CLASS = "PalItemContainer"
EGG_SLOT_CLASS = "PalItemSlot"
DYNAMIC_EGG_CLASS = "PalDynamicPalEggItemDataBase"
DYNAMIC_ITEM_SUBSYSTEM_CLASS = "PalDynamicItemWorldSubsystem"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BREED_PATH = PROJECT_ROOT / "public" / "breed.json"
CACHE_PATH = PROJECT_ROOT / ".cache" / "live-eggs.json"
# Pickup confirmation stays well inside the loaded-egg radius.
NEAR_GONE_METERS = 35.0
NEST_MATCH_CM = 500.0
CACHE_EGG_FIELDS = (
    "id",
    "eggId",
    "eggName",
    "palId",
    "palName",
    "alpha",
    "gameX",
    "gameY",
    "gameZ",
    "mapZone",
)

EGG_ELEMENTS = {
    "Normal": "Common",
    "Fire": "Scorching",
    "Ice": "Frozen",
    "Earth": "Rocky",
    "Leaf": "Verdant",
    "Electricity": "Electric",
    "Dark": "Dark",
    "Dragon": "Dragon",
    "Water": "Damp",
    "WorldTree": "Ominous",
    "MutationPal": "Mutated",
    "SpecialMutationPal": "Radiant Mutated",
    "WorldTreeDragon": "Astralym",
}
# 01/02, 03/04 and 05 share the same size name; the extra ids only change rarity.
EGG_SIZES = {
    "01": "",
    "02": "",
    "03": "Large",
    "04": "Large",
    "05": "Huge",
}

_READ_LOCK = threading.Lock()
_PAL_NAMES: Optional[dict[str, str]] = None
_CACHE_EGGS: dict[str, dict] = {}
_CACHE_WORLD_KEY = ""
_CACHE_LOADED = False


def egg_label(egg_id: str) -> str:
    if egg_id == "PalEgg_MutationPal":
        return "Huge Mutated Egg"
    parts = egg_id.split("_")
    if len(parts) != 3 or parts[0] != "PalEgg":
        return egg_id or "Egg"
    element = EGG_ELEMENTS.get(parts[1], parts[1])
    size = EGG_SIZES.get(parts[2])
    if size is None:
        return egg_id
    if element in ("Common", "Astralym"):
        return f"{size} {element} Egg".strip()
    if size:
        return f"{size} {element} Egg"
    return f"{element} Egg"


def split_pal_id(character_id: str) -> tuple[str, bool]:
    if character_id[:5].upper() == "BOSS_":
        return character_id[5:], True
    return character_id, False


def _pal_names() -> dict[str, str]:
    global _PAL_NAMES
    if _PAL_NAMES is None:
        payload = json.loads(BREED_PATH.read_text(encoding="utf-8"))
        # Game CharacterIDs and PalDB codes can differ only by letter case.
        _PAL_NAMES = {
            str(row["code"]).lower(): str(row["name"])
            for row in payload.get("pals", [])
            if row.get("code") and row.get("name")
        }
    return _PAL_NAMES


def pal_label(character_id: str) -> tuple[str, str, bool]:
    pal_id, alpha = split_pal_id(character_id)
    name = _pal_names().get(pal_id.lower(), pal_id)
    return pal_id, f"{name} Alpha" if alpha else name, alpha


def _with_official_pal_name(egg: dict) -> dict:
    pal_id = str(egg.get("palId") or "")
    if not pal_id:
        return egg
    _, pal_name, labeled_alpha = pal_label(("BOSS_" if egg.get("alpha") else "") + pal_id)
    egg["palName"] = pal_name
    egg["alpha"] = bool(egg.get("alpha")) or labeled_alpha
    return egg


def _status(status: str, *, error: str = "", eggs: Optional[list] = None) -> dict:
    return {
        "ok": status == "ready",
        "status": status,
        "eggs": eggs or [],
        "updatedAt": datetime.now().astimezone().isoformat(),
        "error": error,
    }


class _Memory:
    def __init__(self, session, module_base: int) -> None:
        self.session = session
        self.module_base = module_base
        self.pool = module_base + NAME_POOL_RVA

    def read(self, address: int, size: int) -> Optional[bytes]:
        return self.session.read_memory(address, size)

    def pointer(self, address: int) -> Optional[int]:
        return _read_pointer(address, self.read)

    def fname(self, index: int) -> Optional[str]:
        if index < 0:
            return None
        block = self.pointer(self.pool + (index >> 16) * 8)
        if not block:
            return None
        entry = block + (index & 0xFFFF) * 2
        raw = self.read(entry, 2)
        if not raw:
            return None
        header = struct.unpack("<H", raw)[0]
        length = header >> 6
        wide = header & 1
        if length <= 0 or length > 256:
            return None
        text = self.read(entry + 2, length * (2 if wide else 1))
        if text is None:
            return None
        return text.decode("utf-16le" if wide else "latin1", errors="replace")

    def object_name(self, address: Optional[int]) -> Optional[str]:
        raw = self.read(address + UOBJECT_NAME_OFFSET, 4) if address else None
        return self.fname(struct.unpack("<I", raw)[0]) if raw else None

    def class_name(self, address: Optional[int]) -> Optional[str]:
        class_address = self.pointer(address + UOBJECT_CLASS_OFFSET) if address else None
        return self.object_name(class_address)

    def fname_at(self, address: int) -> Optional[str]:
        raw = self.read(address, 4)
        return self.fname(struct.unpack("<I", raw)[0]) if raw else None


def _actors(memory: _Memory, level: int) -> list[int]:
    raw = memory.read(level + LEVEL_ACTORS_OFFSET, 16)
    if not raw:
        return []
    data, count, capacity = struct.unpack("<Qii", raw)
    if not _valid_pointer(data) or not 0 <= count <= capacity <= 200_000:
        return []
    actors = []
    for index in range(count):
        actor = memory.pointer(data + index * 8)
        if actor:
            actors.append(actor)
    return actors


def _module_for(memory: _Memory, concrete: int) -> Optional[int]:
    raw = memory.read(concrete + CONCRETE_MODULE_ARRAY_OFFSET + MODULE_ARRAY_ITEMS_OFFSET, 16)
    if not raw:
        return None
    data, count, capacity = struct.unpack("<Qii", raw)
    if not _valid_pointer(data) or not 0 < count <= capacity <= 16:
        return None
    for index in range(count):
        module = memory.pointer(data + index * MODULE_REP_INFO_SIZE + MODULE_REP_INFO_MODULE_OFFSET)
        if (
            module
            and memory.class_name(module) == EGG_MODULE_CLASS
            and memory.pointer(module + UOBJECT_OUTER_OFFSET) == concrete
        ):
            return module
    return None


def _dynamic_eggs(memory: _Memory, world: int) -> dict[bytes, int]:
    collection = memory.pointer(world + WORLD_SUBSYSTEM_COLLECTION_OFFSET)
    subsystem = memory.pointer(collection + DYNAMIC_ITEM_SUBSYSTEM_OFFSET) if collection else None
    if (
        not subsystem
        or memory.class_name(subsystem) != DYNAMIC_ITEM_SUBSYSTEM_CLASS
        or memory.pointer(subsystem + UOBJECT_OUTER_OFFSET) != world
    ):
        return {}
    raw = memory.read(subsystem + DYNAMIC_ITEM_SERVER_MAP_OFFSET, 16)
    if not raw:
        return {}
    data, _count, capacity = struct.unpack("<Qii", raw)
    if not _valid_pointer(data) or not 0 <= capacity <= 4096:
        return {}
    found: dict[bytes, int] = {}
    for index in range(capacity):
        element = memory.read(data + index * DYNAMIC_ITEM_MAP_STRIDE, DYNAMIC_ITEM_MAP_STRIDE)
        if not element:
            continue
        key = element[:DYNAMIC_ITEM_ID_SIZE]
        value = struct.unpack_from("<Q", element, DYNAMIC_ITEM_ID_SIZE)[0]
        if not _valid_pointer(value) or memory.class_name(value) != DYNAMIC_EGG_CLASS:
            continue
        if memory.read(value + 0x40, DYNAMIC_ITEM_ID_SIZE) == key:
            found[key] = value
    return found


def _read_eggs(memory: _Memory, world: int, player: tuple[float, float, float]) -> list[dict]:
    records = _dynamic_eggs(memory, world)
    levels_raw = memory.read(world + WORLD_LEVELS_OFFSET, 16)
    if not levels_raw:
        return []
    levels_data, levels_count, levels_capacity = struct.unpack("<Qii", levels_raw)
    if not _valid_pointer(levels_data) or not 0 <= levels_count <= levels_capacity <= 4096:
        return []

    eggs = []
    seen: set[str] = set()
    for level_index in range(levels_count):
        level = memory.pointer(levels_data + level_index * 8)
        if not level:
            continue
        for actor in _actors(memory, level):
            class_name = memory.class_name(actor) or ""
            if not class_name.startswith(EGG_ACTOR_PREFIX):
                continue
            model = memory.pointer(actor + ACTOR_MAP_OBJECT_MODEL_OFFSET)
            concrete = memory.pointer(model + MAP_OBJECT_CONCRETE_MODEL_OFFSET) if model else None
            if not model or not concrete or memory.class_name(concrete) != EGG_MODEL_CLASS:
                continue
            instance = memory.read(model + MAP_OBJECT_INSTANCE_ID_OFFSET, 16)
            if not instance or not any(instance):
                continue
            egg_key = instance.hex()
            if egg_key in seen:
                continue
            root = memory.pointer(actor + ACTOR_ROOT_COMPONENT_OFFSET)
            location = memory.read(root + LOCATION_VECTOR_OFFSET, 24) if root else None
            if not location:
                continue
            game_x, game_y, game_z = struct.unpack("<ddd", location)
            if not all(math.isfinite(value) for value in (game_x, game_y, game_z)):
                continue
            egg_id = memory.fname_at(concrete + VISUAL_STATIC_ITEM_ID_OFFSET) or ""
            module = _module_for(memory, concrete)
            container = memory.pointer(module + ITEM_CONTAINER_TARGET_OFFSET) if module else None
            character_id = ""
            if container and memory.class_name(container) == EGG_CONTAINER_CLASS:
                slots = memory.read(container + ITEM_CONTAINER_SLOTS_OFFSET, 16)
                if slots:
                    slot_data, slot_count, slot_capacity = struct.unpack("<Qii", slots)
                    if _valid_pointer(slot_data) and 0 < slot_count <= slot_capacity <= 16:
                        slot = memory.pointer(slot_data)
                        if slot and memory.class_name(slot) == EGG_SLOT_CLASS:
                            dynamic_id = memory.read(
                                slot + ITEM_SLOT_ITEM_ID_OFFSET + 8,
                                DYNAMIC_ITEM_ID_SIZE,
                            )
                            record = records.get(dynamic_id) if dynamic_id else None
                            if record:
                                character_id = memory.fname_at(record + DYNAMIC_EGG_CHARACTER_ID_OFFSET) or ""
                                if not egg_id:
                                    egg_id = memory.fname_at(record + DYNAMIC_EGG_STATIC_ID_OFFSET) or ""
            pal_id, pal_name, alpha = pal_label(character_id) if character_id else ("", "Unknown", False)
            seen.add(egg_key)
            eggs.append(
                {
                    "id": egg_key,
                    "eggId": egg_id,
                    "eggName": egg_label(egg_id),
                    "palId": pal_id,
                    "palName": pal_name,
                    "alpha": alpha,
                    "distanceMeters": round(
                        math.dist((game_x, game_y, game_z), player) / 100,
                        1,
                    ),
                    "gameX": game_x,
                    "gameY": game_y,
                    "gameZ": game_z,
                    "mapZone": _position_zone(game_x, game_y),
                }
            )
    eggs.sort(key=lambda egg: egg["distanceMeters"])
    return eggs


def _egg_distance_m(egg: dict, player: tuple[float, float, float]) -> float:
    return math.dist((egg["gameX"], egg["gameY"], egg["gameZ"]), player) / 100


def _same_nest(left: dict, right: dict) -> bool:
    return (
        math.dist(
            (left["gameX"], left["gameY"], left["gameZ"]),
            (right["gameX"], right["gameY"], right["gameZ"]),
        )
        <= NEST_MATCH_CM
    )


def _known_pal(egg: dict) -> bool:
    return bool(egg.get("palId")) and egg.get("palName") not in ("", "Unknown")


def _with_official_egg_name(egg: dict) -> dict:
    egg_id = str(egg.get("eggId") or "")
    if egg_id:
        egg["eggName"] = egg_label(egg_id)
    return egg


def _cache_record(egg: dict) -> dict:
    record = {field: egg[field] for field in CACHE_EGG_FIELDS}
    return _with_official_egg_name(_with_official_pal_name(record))


def _with_live_fields(
    egg: dict,
    player: tuple[float, float, float],
    *,
    loaded: bool,
) -> dict:
    presented = _cache_record(egg)
    presented["distanceMeters"] = round(_egg_distance_m(egg, player), 1)
    presented["loaded"] = loaded
    if presented["mapZone"] is None:
        presented["mapZone"] = _position_zone(egg["gameX"], egg["gameY"])
    return presented


def merge_remembered_eggs(
    cached: dict[str, dict],
    live_eggs: list[dict],
    player: tuple[float, float, float],
) -> dict[str, dict]:
    """Keep eggs seen nearby until they are picked up or replaced at the same nest."""
    merged: dict[str, dict] = {}

    for live in live_eggs:
        previous = cached.get(live["id"])
        record = _cache_record(live)
        if previous and _known_pal(previous):
            record["palId"] = previous["palId"]
            record["palName"] = previous["palName"]
            record["alpha"] = previous["alpha"]
            if previous.get("eggId") and not record["eggId"]:
                record["eggId"] = previous["eggId"]
        merged[live["id"]] = _cache_record(record)

    live_ids = {egg["id"] for egg in live_eggs}
    for egg_id, remembered in cached.items():
        if egg_id in live_ids:
            continue
        replaced = any(
            live["id"] != egg_id and _same_nest(remembered, live) for live in live_eggs
        )
        if replaced:
            continue
        if _egg_distance_m(remembered, player) <= NEAR_GONE_METERS:
            continue
        merged[egg_id] = _cache_record(remembered)
    return merged


def present_remembered_eggs(
    cached: dict[str, dict],
    live_eggs: list[dict],
    player: tuple[float, float, float],
) -> list[dict]:
    live_ids = {egg["id"] for egg in live_eggs}
    eggs = [
        _with_live_fields(egg, player, loaded=egg_id in live_ids)
        for egg_id, egg in cached.items()
    ]
    eggs.sort(key=lambda egg: egg["distanceMeters"])
    return eggs


def _current_world_key() -> str:
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "Pal" / "Saved" / "SaveGames"
    try:
        players = [
            path
            for path in root.glob("*/*/Players/*.sav")
            if not path.name.endswith("_dps.sav")
        ]
        if not players:
            return ""
        newest = max(players, key=lambda path: path.stat().st_mtime)
        return newest.parent.parent.name
    except OSError:
        return ""


def _load_egg_cache() -> None:
    global _CACHE_EGGS, _CACHE_WORLD_KEY, _CACHE_LOADED
    if _CACHE_LOADED:
        return
    _CACHE_LOADED = True
    try:
        payload = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    world_key = str(payload.get("worldKey") or "")
    eggs = payload.get("eggs")
    if not isinstance(eggs, list):
        return
    loaded: dict[str, dict] = {}
    for row in eggs:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        try:
            loaded[str(row["id"])] = _cache_record(
                {
                    "id": str(row["id"]),
                    "eggId": str(row.get("eggId") or ""),
                    "eggName": str(row.get("eggName") or "Egg"),
                    "palId": str(row.get("palId") or ""),
                    "palName": str(row.get("palName") or "Unknown"),
                    "alpha": bool(row.get("alpha")),
                    "gameX": float(row["gameX"]),
                    "gameY": float(row["gameY"]),
                    "gameZ": float(row["gameZ"]),
                    "mapZone": row.get("mapZone")
                    if row.get("mapZone") in ("palpagos", "world-tree")
                    else None,
                }
            )
        except (KeyError, TypeError, ValueError):
            continue
    _CACHE_WORLD_KEY = world_key
    _CACHE_EGGS = loaded


def _save_egg_cache() -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "worldKey": _CACHE_WORLD_KEY,
            "eggs": [_cache_record(egg) for egg in _CACHE_EGGS.values()],
        }
        tmp_path = CACHE_PATH.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(payload), encoding="utf-8")
        tmp_path.replace(CACHE_PATH)
    except OSError:
        pass


def remember_live_eggs(
    live_eggs: list[dict],
    player: tuple[float, float, float],
) -> list[dict]:
    global _CACHE_EGGS, _CACHE_WORLD_KEY
    _load_egg_cache()
    world_key = _current_world_key()
    if world_key and _CACHE_WORLD_KEY and world_key != _CACHE_WORLD_KEY:
        _CACHE_EGGS = {}
    if world_key:
        _CACHE_WORLD_KEY = world_key
    _CACHE_EGGS = merge_remembered_eggs(_CACHE_EGGS, live_eggs, player)
    _save_egg_cache()
    return present_remembered_eggs(_CACHE_EGGS, live_eggs, player)


def read_live_eggs() -> dict:
    """Return remembered wild eggs for the validated game build."""
    with _READ_LOCK:
        session, failure = _open_game_session()
        if session is None:
            status = (failure or {}).get("status", "probe_error")
            error = (failure or {}).get("error", "Live egg reading is unavailable")
            return _status(status, error=error)
        try:
            executable = _process_image_path(session._kernel32, session._handle)
            module_base = (
                _process_module_base(session._kernel32, session.pid, executable)
                if executable is not None
                else None
            )
            if module_base is None:
                return _status("probe_error", error="Could not locate the Palworld module")
            memory = _Memory(session, module_base)
            if memory.fname(0) != "None":
                return _status("probe_error", error="The validated name pool could not be read")
            world = memory.pointer(session.world_global)
            actor = (
                _read_local_player_actor_address(world, session.read_memory) if world else None
            )
            player = (
                _read_player_position_from_memory(actor, session.read_memory) if actor else None
            )
            if not world or player is None:
                return _status(
                    "waiting_for_player",
                    error="Waiting for the local player character to be available",
                )
            live_eggs = _read_eggs(memory, world, player)
            return _status("ready", eggs=remember_live_eggs(live_eggs, player))
        except (OSError, struct.error, ValueError, json.JSONDecodeError) as exc:
            return _status("probe_error", error=str(exc))
        finally:
            session.close()
