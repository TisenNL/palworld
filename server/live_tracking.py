"""Read nearby loaded world actors for live tracking, without writing game memory."""

from __future__ import annotations

import math
import re
import struct
import threading
from datetime import datetime
from typing import Optional

from .live_eggs import (
    ACTOR_MAP_OBJECT_MODEL_OFFSET,
    CONCRETE_MODULE_ARRAY_OFFSET,
    ITEM_CONTAINER_SLOTS_OFFSET,
    ITEM_CONTAINER_TARGET_OFFSET,
    ITEM_SLOT_ITEM_ID_OFFSET,
    LEVEL_ACTORS_OFFSET,
    MAP_OBJECT_CONCRETE_MODEL_OFFSET,
    MODULE_ARRAY_ITEMS_OFFSET,
    MODULE_REP_INFO_MODULE_OFFSET,
    MODULE_REP_INFO_SIZE,
    UOBJECT_OUTER_OFFSET,
    WORLD_LEVELS_OFFSET,
    _Memory,
    _actors,
    pal_label,
    split_pal_id,
)
from .player_position import (
    ACTOR_ROOT_COMPONENT_OFFSET,
    LOCATION_VECTOR_OFFSET,
    _open_game_session,
    _position_zone,
    _process_image_path,
    _process_module_base,
    _read_local_player_actor_address,
    _read_player_position_from_memory,
    _valid_pointer,
)

# Build-specific offsets validated on Steam build 27405241.
UOBJECT_INDEX_OFFSET = 0x0C
PAL_PARAMETER_OFFSET = 0x638
# APawn.Controller on Steam build 27405241. Base workers use BaseCamp AI and have no owner.
ACTOR_CONTROLLER_OFFSET = 0x140
WILD_CONTROLLER_CLASS = "BP_MonsterAIController_Wild_C"
PAL_STATIC_PARAMETER_OFFSET = 0x640
PARAMETER_INDIVIDUAL_OFFSET = 0x178
PARAMETER_TRAINER_OFFSET = 0x328
PARAMETER_ELEMENT1_OFFSET = 216
PARAMETER_ELEMENT2_OFFSET = 217
STATIC_IS_BOSS_OFFSET = 2488
STATIC_IS_PREDATOR_OFFSET = 2491
SAVE_PARAMETER_OFFSET = 992
SAVE_GENDER_OFFSET = 16
SAVE_LEVEL_OFFSET = 32
SAVE_RANK_OFFSET = 33
SAVE_HP_OFFSET = 0x78
SAVE_IS_RARE_OFFSET = 80
SAVE_EQUIP_WAZA_OFFSET = 88
SAVE_TALENT_HP_OFFSET = 128
SAVE_TALENT_SHOT_OFFSET = 130
SAVE_TALENT_DEFENSE_OFFSET = 131
SAVE_PASSIVE_OFFSET = 144
SAVE_IS_PLAYER_OFFSET = 176
SAVE_OWNER_OFFSET = 192
SAVE_CHARACTER_ID_OFFSET = 0
# PalFishShadow.CharacterSaveParameter on Steam build 27405241.
FISH_SHADOW_SAVE_OFFSET = 0x2B0
# PalItemSlot.StackCount on Steam build 27405241.
ITEM_SLOT_STACK_OFFSET = 340
TREASURE_MODULE_CLASS = "PalMapObjectItemContainerModule"
TREASURE_CONTAINER_CLASS = "PalItemContainer"
TREASURE_SLOT_CLASS = "PalItemSlot"
ITEM_LABELS = {
    "Money": "Gold Coin",
    "DogCoin": "Dog Coin",
    "Pal_crystal_S": "Paldium Fragment",
    "Pal_crystal_L": "Paldium Chunk",
    "PalSphere": "Pal Sphere",
    "PalSphere_Mega": "Mega Sphere",
    "PalSphere_Giga": "Giga Sphere",
    "PalSphere_Tera": "Hyper Sphere",
    "PalSphere_Master": "Ultra Sphere",
    "PalSphere_Legend": "Legendary Sphere",
    "PalSphere_Ultimate": "Ultimate Sphere",
    "PalSphere_Exotic": "Exotic Sphere",
    "Pan": "Bread",
    "MachineParts": "Nail",
    "MachineParts2": "Circuit Board",
    "PalUpgradeStone": "Small Pal Soul",
    "PalUpgradeStone2": "Medium Pal Soul",
    "PalUpgradeStone3": "Large Pal Soul",
    "PalUpgradeStone4": "Giant Pal Soul",
    "FishingBait": "Simple Bait",
    "FishingBait_1": "Simple Bait",
    "FishingBait_2": "High Quality Bait",
    "FishingBait_3": "Deluxe Bait",
    "Medicines": "Medical Supplies",
    "Herbs": "Low Grade Medical Supplies",
    "LuxuryMedicines": "High Grade Medical Supplies",
    "ExpBoost_01": "Training Manual (S)",
    "ExpBoost_02": "Training Manual (M)",
    "ExpBoost_03": "Training Manual (L)",
    "ExpBoost_04": "Training Manual (XL)",
    "TreasureBoxKey01": "Copper Key",
    "TreasureBoxKey02": "Silver Key",
    "TreasureBoxKey03": "Gold Key",
    "FragGrenade": "Frag Grenade",
    "Blueprint_FurHelmet": "Feathered Hair Band Schematic",
    "Blueprint_FurArmorHeat": "Heat Resistant Pelt Armor Schematic",
    "ManganeseOre": "Coralum Ore",
    "ManganeseIngot": "Coralum Ingot",
}
WAZA_ENUM_INNER_OFFSET = 0x78
WAZA_ENUM_OFFSET = 0x80
ENUM_NAMES_OFFSET = 0x48
MAX_CATEGORY_ITEMS = 180

ELEMENTS = {
    1: "Neutral",
    2: "Fire",
    3: "Water",
    4: "Grass",
    5: "Electric",
    6: "Ice",
    7: "Ground",
    8: "Dark",
    9: "Dragon",
}
GENDERS = {1: "male", 2: "female"}
SKIP_CLASS_PARTS = (
    "Spawner",
    "Controller",
    "Volume",
    "Camera",
    "Settings",
    "HUD",
    "GameState",
    "Gamemode",
    "Trigger",
    "Sound",
    "Niagara",
    "StaticMesh",
    "Player",
    "Weapon",
    "Sphere",
    "Glider",
    "Grappling",
    "Axe",
    "Pickaxe",
    "FishingRod",
    "SkillEffect",
    "Bullet",
    "PalSphere",
)
_READ_LOCK = threading.Lock()
_WAZA_NAMES: dict[int, str] = {}
def humanize_token(value: str) -> str:
    text = value.split("::")[-1]
    for prefix in ("Unique_", "PAL_", "Test_", "EPalWazaID::"):
        if text.startswith(prefix):
            text = text[len(prefix) :]
    text = text.replace("_", " ").strip()
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
    return re.sub(r"\s+", " ", text).strip() or value


def pal_id_from_class(class_name: str) -> tuple[str, bool]:
    name = class_name[3:] if class_name.startswith("BP_") else class_name
    if name.endswith("_C"):
        name = name[:-2]
    alpha = name.endswith("_BOSS") or name.endswith("_Boss")
    if alpha:
        name = name[: -len("_BOSS")] if name.endswith("_BOSS") else name[: -len("_Boss")]
    if name.endswith("_Normal"):
        name = name[: -len("_Normal")]
    return name, alpha


def classify_actor(class_name: str) -> Optional[str]:
    if not class_name or any(part in class_name for part in SKIP_CLASS_PARTS):
        return None
    if "PalEgg" in class_name or class_name.startswith("BP_MapObject_PickupItem_PalEgg"):
        return None
    if class_name.startswith("BP_FishShadow"):
        return "fishable"
    if class_name.startswith("BP_MapObject_DamagableRock"):
        return "mineables"
    if class_name.startswith("BP_MapObject_PickupItem_") or "MushRoom" in class_name:
        return "gatherables"
    if class_name.startswith("BP_LevelObject_Relic"):
        return "effigies"
    if "FishingJunkSpot" in class_name:
        # Spawn markers stay loaded while inactive; only the treasure-box actor is salvageable.
        return "treasures" if "TreasureBox" in class_name else None
    if (
        "TreasureBox" in class_name
        and "Visual" not in class_name
        and "VisibleContent" not in class_name
        and "Spawner" not in class_name
    ):
        return "treasures"
    if class_name.startswith("BP_Item_"):
        return "loot"
    return None


def object_label(class_name: str, category: str) -> str:
    name = class_name[3:] if class_name.startswith("BP_") else class_name
    if name.endswith("_C"):
        name = name[:-2]
    for prefix in (
        "MapObject_PickupItem_",
        "MapObject_DamagableRock",
        "MapObject_",
        "LevelObject_Relic_",
        "LevelObject_",
        "FishShadow",
        "Item_",
    ):
        if name.startswith(prefix):
            name = name[len(prefix) :]
            break
    if category == "treasures":
        if "FishingJunkSpot" in class_name:
            return "Salvage Site"
        return "Junk Pile" if "Junk" in class_name else "Treasure Chest"
    label = humanize_token(name) or category
    if category == "mineables" and (not label or label[0].isdigit()):
        return "Ore node"
    if category == "effigies":
        return "Effigy" if label in {"Relic", "effigies"} else f"{label} Effigy"
    return label


def _status(status: str, *, error: str = "", **payload) -> dict:
    body = {
        "ok": status == "ready",
        "status": status,
        "pals": [],
        "fishable": [],
        "mineables": [],
        "gatherables": [],
        "effigies": [],
        "loot": [],
        "treasures": [],
        "other": [],
        "updatedAt": datetime.now().astimezone().isoformat(),
        "error": error,
    }
    body.update(payload)
    return body


def _actor_location(memory: _Memory, actor: int) -> Optional[tuple[float, float, float]]:
    root = memory.pointer(actor + ACTOR_ROOT_COMPONENT_OFFSET)
    location = memory.read(root + LOCATION_VECTOR_OFFSET, 24) if root else None
    if not location:
        return None
    game_x, game_y, game_z = struct.unpack("<ddd", location)
    if not all(math.isfinite(value) for value in (game_x, game_y, game_z)):
        return None
    return game_x, game_y, game_z


def _actor_id(memory: _Memory, actor: int) -> str:
    raw = memory.read(actor + UOBJECT_INDEX_OFFSET, 4)
    index = struct.unpack("<i", raw)[0] if raw else actor
    return f"{index:x}"


def _fname_list(memory: _Memory, address: int, limit: int = 8) -> list[str]:
    raw = memory.read(address, 16)
    if not raw:
        return []
    data, count, capacity = struct.unpack("<Qii", raw)
    if count <= 0 or count > capacity or count > limit or data < 0x10000:
        return []
    names = []
    for index in range(count):
        name = memory.fname_at(data + index * 8)
        if name and name != "None":
            names.append(name)
    return names


def _waza_ids(memory: _Memory, address: int) -> list[int]:
    raw = memory.read(address, 16)
    if not raw:
        return []
    data, count, capacity = struct.unpack("<Qii", raw)
    if count <= 0 or count > capacity or count > 16 or data < 0x10000:
        return []
    blob = memory.read(data, count * 2)
    if not blob:
        return []
    return [value for value in struct.unpack("<" + "H" * count, blob) if value]


def _enum_names(memory: _Memory, enum_address: Optional[int]) -> dict[int, str]:
    raw = memory.read(enum_address + ENUM_NAMES_OFFSET, 16) if enum_address else None
    if not raw:
        return {}
    data, count, capacity = struct.unpack("<Qii", raw)
    if count <= 0 or count > capacity or count > 1024 or data < 0x10000:
        return {}
    names = {}
    for index in range(count):
        name = memory.fname_at(data + index * 16)
        value_raw = memory.read(data + index * 16 + 8, 8)
        if not name or not value_raw:
            continue
        names[struct.unpack("<q", value_raw)[0]] = humanize_token(name)
    return names


def _ensure_waza_names(memory: _Memory, individual: int) -> None:
    if _WAZA_NAMES:
        return
    cls = memory.pointer(individual + 0x10)
    field = memory.pointer(cls + 0x50) if cls else None
    script = None
    seen: set[int] = set()
    while field and field not in seen:
        seen.add(field)
        if memory.fname_at(field + 0x28) == "SaveParameter":
            script = memory.pointer(field + 0x78)
            break
        field = memory.pointer(field + 0x20)
    child = memory.pointer(script + 0x50) if script else None
    seen.clear()
    while child and child not in seen:
        seen.add(child)
        if memory.fname_at(child + 0x28) == "EquipWaza":
            inner = memory.pointer(child + WAZA_ENUM_INNER_OFFSET)
            enum_address = memory.pointer(inner + WAZA_ENUM_OFFSET) if inner else None
            _WAZA_NAMES.update(_enum_names(memory, enum_address))
            return
        child = memory.pointer(child + 0x20)


def is_wild_pal_controller(class_name: str) -> bool:
    return class_name == WILD_CONTROLLER_CLASS


def pal_hp_alive(raw: Optional[bytes]) -> bool:
    return bool(raw) and len(raw) == 8 and struct.unpack("<q", raw)[0] > 0


def _read_pal(memory: _Memory, actor: int, class_name: str, player: tuple[float, float, float]) -> Optional[dict]:
    parameter = memory.pointer(actor + PAL_PARAMETER_OFFSET)
    if not parameter or memory.class_name(parameter) != "PalCharacterParameterComponent":
        return None
    controller = memory.pointer(actor + ACTOR_CONTROLLER_OFFSET)
    if not controller or not is_wild_pal_controller(memory.class_name(controller) or ""):
        return None
    if memory.pointer(parameter + PARAMETER_TRAINER_OFFSET):
        return None
    individual = memory.pointer(parameter + PARAMETER_INDIVIDUAL_OFFSET)
    if not individual or memory.class_name(individual) != "PalIndividualCharacterParameter":
        return None
    save = individual + SAVE_PARAMETER_OFFSET
    if not pal_hp_alive(memory.read(save + SAVE_HP_OFFSET, 8)):
        return None
    player_flag = memory.read(save + SAVE_IS_PLAYER_OFFSET, 1)
    owner = memory.read(save + SAVE_OWNER_OFFSET, 16)
    if not player_flag or player_flag[0] or not owner or any(owner):
        return None
    character_id = memory.fname_at(save + SAVE_CHARACTER_ID_OFFSET) or ""
    pal_id, alpha = split_pal_id(character_id) if character_id else pal_id_from_class(class_name)
    if character_id.upper().startswith("BOSS_"):
        pal_id, alpha = split_pal_id("BOSS_" + character_id[5:])
    if not pal_id:
        pal_id, class_alpha = pal_id_from_class(class_name)
        alpha = alpha or class_alpha
    _, pal_name, labeled_alpha = pal_label(("BOSS_" if alpha else "") + pal_id)
    location = _actor_location(memory, actor)
    if location is None:
        return None
    _ensure_waza_names(memory, individual)
    level = (memory.read(save + SAVE_LEVEL_OFFSET, 1) or b"\0")[0]
    rank = (memory.read(save + SAVE_RANK_OFFSET, 1) or b"\0")[0]
    gender = GENDERS.get((memory.read(save + SAVE_GENDER_OFFSET, 1) or b"\0")[0], "")
    hp = (memory.read(save + SAVE_TALENT_HP_OFFSET, 1) or b"\0")[0]
    shot = (memory.read(save + SAVE_TALENT_SHOT_OFFSET, 1) or b"\0")[0]
    defense = (memory.read(save + SAVE_TALENT_DEFENSE_OFFSET, 1) or b"\0")[0]
    rare = bool((memory.read(save + SAVE_IS_RARE_OFFSET, 1) or b"\0")[0])
    static = memory.pointer(actor + PAL_STATIC_PARAMETER_OFFSET)
    predator = bool(static and (memory.read(static + STATIC_IS_PREDATOR_OFFSET, 1) or b"\0")[0])
    alpha = alpha or bool(static and (memory.read(static + STATIC_IS_BOSS_OFFSET, 1) or b"\0")[0])
    elements = [
        ELEMENTS[value]
        for value in (
            (memory.read(parameter + PARAMETER_ELEMENT1_OFFSET, 1) or b"\0")[0],
            (memory.read(parameter + PARAMETER_ELEMENT2_OFFSET, 1) or b"\0")[0],
        )
        if value in ELEMENTS
    ]
    passives = [
        {"id": skill, "name": humanize_token(skill)}
        for skill in _fname_list(memory, save + SAVE_PASSIVE_OFFSET)
    ]
    skills = [
        {"id": str(waza), "name": _WAZA_NAMES.get(waza) or f"Skill {waza}"}
        for waza in _waza_ids(memory, save + SAVE_EQUIP_WAZA_OFFSET)
    ]
    game_x, game_y, game_z = location
    average_iv = round((hp + shot + defense) / 3)
    return {
        "id": _actor_id(memory, actor),
        "palId": pal_id,
        "name": pal_name if not labeled_alpha or pal_name.endswith(" Alpha") else f"{pal_name} Alpha",
        "alpha": alpha or labeled_alpha,
        "lucky": rare,
        "wild": True,
        "predator": predator,
        "gender": gender,
        "level": level,
        "rank": rank,
        "hpIv": hp,
        "attackIv": shot,
        "defenseIv": defense,
        "averageIv": average_iv,
        "elements": elements,
        "passives": passives,
        "skills": skills,
        "distanceMeters": round(math.dist(location, player) / 100, 1),
        "gameX": game_x,
        "gameY": game_y,
        "gameZ": game_z,
        "mapZone": _position_zone(game_x, game_y),
    }


def item_label(item_id: str) -> str:
    return ITEM_LABELS.get(item_id) or humanize_token(item_id)


def _treasure_contents(memory: _Memory, actor: int) -> list[dict]:
    model = memory.pointer(actor + ACTOR_MAP_OBJECT_MODEL_OFFSET)
    concrete = memory.pointer(model + MAP_OBJECT_CONCRETE_MODEL_OFFSET) if model else None
    raw = (
        memory.read(concrete + CONCRETE_MODULE_ARRAY_OFFSET + MODULE_ARRAY_ITEMS_OFFSET, 16)
        if concrete
        else None
    )
    if not raw:
        return []
    data, count, capacity = struct.unpack("<Qii", raw)
    if not _valid_pointer(data) or not 0 < count <= capacity <= 16:
        return []
    contents: list[dict] = []
    for index in range(count):
        module = memory.pointer(data + index * MODULE_REP_INFO_SIZE + MODULE_REP_INFO_MODULE_OFFSET)
        if (
            not module
            or memory.class_name(module) != TREASURE_MODULE_CLASS
            or memory.pointer(module + UOBJECT_OUTER_OFFSET) != concrete
        ):
            continue
        container = memory.pointer(module + ITEM_CONTAINER_TARGET_OFFSET)
        if not container or memory.class_name(container) != TREASURE_CONTAINER_CLASS:
            continue
        slots = memory.read(container + ITEM_CONTAINER_SLOTS_OFFSET, 16)
        if not slots:
            continue
        slot_data, slot_count, slot_capacity = struct.unpack("<Qii", slots)
        if not _valid_pointer(slot_data) or not 0 < slot_count <= slot_capacity <= 64:
            continue
        for slot_index in range(slot_count):
            slot = memory.pointer(slot_data + slot_index * 8)
            if not slot or memory.class_name(slot) != TREASURE_SLOT_CLASS:
                continue
            item_id = memory.fname_at(slot + ITEM_SLOT_ITEM_ID_OFFSET) or ""
            stack_raw = memory.read(slot + ITEM_SLOT_STACK_OFFSET, 4)
            stack = struct.unpack("<i", stack_raw)[0] if stack_raw else 0
            if not item_id or item_id == "None" or stack <= 0:
                continue
            contents.append({"id": item_id, "name": item_label(item_id), "count": stack})
    return contents


def _read_object(
    memory: _Memory,
    actor: int,
    class_name: str,
    category: str,
    player: tuple[float, float, float],
) -> Optional[dict]:
    location = _actor_location(memory, actor)
    if location is None:
        return None
    pal_id, alpha = ("", False)
    name = object_label(class_name, category)
    if category == "fishable":
        # The blueprint name is only the shadow mesh; the catch is CharacterSaveParameter.
        character_id = memory.fname_at(actor + FISH_SHADOW_SAVE_OFFSET) or ""
        if not character_id or character_id == "None":
            return None
        pal_id, alpha = split_pal_id(character_id)
        pal_id, name, alpha = pal_label(("BOSS_" if alpha else "") + pal_id)
    game_x, game_y, game_z = location
    return {
        "id": _actor_id(memory, actor),
        "category": category,
        "className": class_name,
        "name": name,
        "palId": pal_id,
        "alpha": alpha,
        "contents": _treasure_contents(memory, actor) if category == "treasures" else [],
        "distanceMeters": round(math.dist(location, player) / 100, 1),
        "gameX": game_x,
        "gameY": game_y,
        "gameZ": game_z,
        "mapZone": _position_zone(game_x, game_y),
    }


def _collect(memory: _Memory, world: int, player: tuple[float, float, float]) -> dict:
    levels_raw = memory.read(world + WORLD_LEVELS_OFFSET, 16)
    empty = {key: [] for key in ("pals", "fishable", "mineables", "gatherables", "effigies", "loot", "treasures", "other")}
    if not levels_raw:
        return empty
    levels_data, levels_count, levels_capacity = struct.unpack("<Qii", levels_raw)
    if levels_data < 0x10000 or not 0 <= levels_count <= levels_capacity <= 4096:
        return empty
    found = {key: [] for key in empty}
    seen: set[str] = set()
    for level_index in range(levels_count):
        level = memory.pointer(levels_data + level_index * 8)
        if not level:
            continue
        raw = memory.read(level + LEVEL_ACTORS_OFFSET, 16)
        if not raw:
            continue
        for actor in _actors(memory, level):
            class_name = memory.class_name(actor) or ""
            pal = _read_pal(memory, actor, class_name, player)
            if pal:
                if pal["id"] not in seen:
                    seen.add(pal["id"])
                    found["pals"].append(pal)
                continue
            category = classify_actor(class_name)
            if not category:
                continue
            item = _read_object(memory, actor, class_name, category, player)
            if not item or item["id"] in seen:
                continue
            seen.add(item["id"])
            found[category].append(item)
    for key, rows in found.items():
        rows.sort(key=lambda row: row["distanceMeters"])
        found[key] = rows[:MAX_CATEGORY_ITEMS]
    return found


def live_track_actor_present(actor_id: str, class_name: str = "") -> dict:
    """Return whether a tracked actor id is still loaded, without a full rescan payload."""
    if not actor_id:
        return {"ok": False, "present": False, "error": "Missing actor id"}
    session, failure = _open_game_session()
    if session is None:
        status = (failure or {}).get("status", "probe_error")
        error = (failure or {}).get("error", "Live tracking is unavailable")
        return {"ok": False, "present": False, "status": status, "error": error}
    try:
        executable = _process_image_path(session._kernel32, session._handle)
        module_base = (
            _process_module_base(session._kernel32, session.pid, executable)
            if executable is not None
            else None
        )
        if module_base is None:
            return {"ok": False, "present": False, "error": "Could not locate the Palworld module"}
        memory = _Memory(session, module_base)
        world = memory.pointer(session.world_global)
        if not world:
            return {"ok": False, "present": False, "error": "World is unavailable"}
        levels_raw = memory.read(world + WORLD_LEVELS_OFFSET, 16)
        if not levels_raw:
            return {"ok": True, "present": False, "error": ""}
        levels_data, levels_count, levels_capacity = struct.unpack("<Qii", levels_raw)
        if levels_data < 0x10000 or not 0 <= levels_count <= levels_capacity <= 4096:
            return {"ok": True, "present": False, "error": ""}
        for level_index in range(levels_count):
            level = memory.pointer(levels_data + level_index * 8)
            if not level:
                continue
            for actor in _actors(memory, level):
                if _actor_id(memory, actor) != actor_id:
                    continue
                actor_class = memory.class_name(actor) or ""
                if class_name and actor_class != class_name:
                    return {"ok": True, "present": False, "error": ""}
                if not class_name:
                    actor_ref = _read_local_player_actor_address(world, session.read_memory)
                    player = (
                        _read_player_position_from_memory(actor_ref, session.read_memory)
                        if actor_ref
                        else None
                    )
                    if _read_pal(memory, actor, actor_class, player or (0.0, 0.0, 0.0)) is None:
                        return {"ok": True, "present": False, "error": ""}
                return {"ok": True, "present": True, "error": ""}
        return {"ok": True, "present": False, "error": ""}
    except (OSError, struct.error, ValueError) as exc:
        return {"ok": False, "present": False, "error": str(exc)}
    finally:
        session.close()


def read_live_tracking() -> dict:
    """Return nearby loaded pals and world objects for the validated game build."""
    with _READ_LOCK:
        session, failure = _open_game_session()
        if session is None:
            status = (failure or {}).get("status", "probe_error")
            error = (failure or {}).get("error", "Live tracking is unavailable")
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
            return _status("ready", **_collect(memory, world, player))
        except (OSError, struct.error, ValueError) as exc:
            return _status("probe_error", error=str(exc))
        finally:
            session.close()
