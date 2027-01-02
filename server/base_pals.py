"""Read base workers from the local Palworld Level.sav. Read-only."""
from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path
from typing import Optional

from .save_progress import _newest_player_save, _save_root, decompress_sav

_cache_key: Optional[tuple[str, int, int]] = None
_cache_value: Optional[dict] = None

ZERO_GUID = "00000000-0000-0000-0000-000000000000"


def species_code(character_id: str) -> str:
    return character_id[5:] if character_id[:5].upper() == "BOSS_" else character_id


def stars_from_rank(rank: object) -> int:
    if isinstance(rank, bool) or not isinstance(rank, (int, float, str)):
        value = 1
    elif rank == "":
        value = 1
    else:
        value = int(rank)
    return max(0, min(4, value - 1))


def _unwrap(node: object, default: object = None) -> object:
    if not isinstance(node, dict):
        return default
    value = node.get("value", default)
    if isinstance(value, dict) and "value" in value and "type" in value:
        return value.get("value", default)
    return value


def _empty(status: str, error: str) -> dict:
    return {"ok": status != "error", "status": status, "bases": [], "error": error}


def _decode_character(reader, type_name, size, path):
    value = reader.property(type_name, size, path, nested_caller_path=path)
    raw = bytes(value["value"]["values"])
    inner = reader.internal_copy(raw, debug=False)
    value["value"] = {"object": inner.properties_until_end()}
    return value


def _tolerant(decode_fn):
    def decode(reader, type_name, size, path):
        value = reader.property(type_name, size, path, nested_caller_path=path)
        raw = bytes(value["value"]["values"])
        inner = reader.internal_copy(raw, debug=False)
        value["value"] = decode_fn(inner, raw)
        return value

    return decode


def _decode_base(inner, _raw):
    inner.guid()
    return {"name": inner.fstring()}


def _decode_worker(inner, _raw):
    inner.guid()
    inner.ftransform()
    inner.byte()
    inner.byte()
    return {"container_id": str(inner.guid())}


def _decode_slot(inner, raw):
    if not raw:
        return None
    inner.guid()
    return {"instance_id": str(inner.guid())}


def _parse_world(gvas: bytes) -> dict:
    from palworld_save_tools.gvas import GvasFile
    from palworld_save_tools.paltypes import PALWORLD_CUSTOM_PROPERTIES, PALWORLD_TYPE_HINTS

    custom = {
        ".worldSaveData.CharacterSaveParameterMap.Value.RawData": (
            _decode_character,
            PALWORLD_CUSTOM_PROPERTIES[".worldSaveData.CharacterSaveParameterMap.Value.RawData"][1],
        ),
        ".worldSaveData.BaseCampSaveData.Value.RawData": (
            _tolerant(_decode_base),
            PALWORLD_CUSTOM_PROPERTIES[".worldSaveData.BaseCampSaveData.Value.RawData"][1],
        ),
        ".worldSaveData.BaseCampSaveData.Value.WorkerDirector.RawData": (
            _tolerant(_decode_worker),
            PALWORLD_CUSTOM_PROPERTIES[".worldSaveData.BaseCampSaveData.Value.WorkerDirector.RawData"][1],
        ),
        ".worldSaveData.CharacterContainerSaveData.Value.Slots.Slots.RawData": (
            _tolerant(_decode_slot),
            PALWORLD_CUSTOM_PROPERTIES[
                ".worldSaveData.CharacterContainerSaveData.Value.Slots.Slots.RawData"
            ][1],
        ),
    }
    with redirect_stdout(io.StringIO()):
        parsed = GvasFile.read(gvas, PALWORLD_TYPE_HINTS, custom)
    return parsed.properties["worldSaveData"]["value"]


def bases_from_world(world: dict) -> list[dict]:
    chars: dict[str, dict] = {}
    for entry in world.get("CharacterSaveParameterMap", {}).get("value", []):
        inst = str(entry["key"]["InstanceId"]["value"])
        save = entry["value"]["RawData"]["value"]["object"].get("SaveParameter", {}).get("value", {})
        if _unwrap(save.get("IsPlayer"), False) is True:
            continue
        character_id = str(_unwrap(save.get("CharacterID"), "") or "")
        if not character_id:
            continue
        level = _unwrap(save.get("Level"))
        if isinstance(level, dict):
            level = level.get("value")
        rank = _unwrap(save.get("Rank"))
        if isinstance(rank, dict):
            rank = _unwrap(rank)
        chars[inst] = {
            "instanceId": inst,
            "characterId": character_id,
            "species": species_code(character_id),
            "nickname": str(_unwrap(save.get("NickName"), "") or ""),
            "level": int(level) if isinstance(level, int) else 1,
            "stars": stars_from_rank(rank),
            "alpha": character_id.startswith("BOSS_"),
        }

    containers: dict[str, list[str]] = {}
    for entry in world.get("CharacterContainerSaveData", {}).get("value", []):
        container_id = str(entry["key"]["ID"]["value"])
        members: list[str] = []
        slots = entry.get("value", {}).get("Slots", {}).get("value", {}).get("values", [])
        for slot in slots:
            raw = slot.get("RawData", {}).get("value")
            if not isinstance(raw, dict):
                continue
            inst = str(raw.get("instance_id") or "")
            if inst and inst != ZERO_GUID:
                members.append(inst)
        containers[container_id] = members

    bases: list[dict] = []
    for index, base in enumerate(world.get("BaseCampSaveData", {}).get("value", []), 1):
        raw = base.get("value", {}).get("RawData", {}).get("value", {})
        worker = (
            base.get("value", {})
            .get("WorkerDirector", {})
            .get("value", {})
            .get("RawData", {})
            .get("value", {})
        )
        container_id = str(worker.get("container_id") or "")
        pals = [chars[inst] for inst in containers.get(container_id, []) if inst in chars]
        bases.append(
            {
                "id": str(base.get("key") or index),
                "index": index,
                "name": str(raw.get("name") or ""),
                "pals": pals,
            }
        )
    return bases


def owned_species_from_world(world: dict) -> list[str]:
    species: set[str] = set()
    for entry in world.get("CharacterSaveParameterMap", {}).get("value", []):
        save = entry["value"]["RawData"]["value"]["object"].get("SaveParameter", {}).get("value", {})
        if _unwrap(save.get("IsPlayer"), False) is True:
            continue
        character_id = str(_unwrap(save.get("CharacterID"), "") or "")
        if character_id:
            species.add(species_code(character_id))
    return sorted(species)


def read_owned_pals(save_root: Optional[Path] = None) -> dict:
    root = save_root or _save_root()
    player = _newest_player_save(root) if root.is_dir() else None
    if player is None:
        return {"ok": True, "status": "no_save", "species": [], "error": "No Palworld save was found"}
    level = player.parent.parent / "Level.sav"
    if not level.is_file():
        return {"ok": True, "status": "no_save", "species": [], "error": "No Palworld world save was found"}
    try:
        try:
            import palworld_save_tools  # noqa: F401
        except ImportError:
            return {
                "ok": False,
                "status": "error",
                "species": [],
                "error": "Reading owned Pals needs the palworld-save-tools package",
            }
        world = _parse_world(decompress_sav(level.read_bytes()))
        return {"ok": True, "status": "ready", "species": owned_species_from_world(world), "error": ""}
    except Exception as exc:
        return {"ok": False, "status": "error", "species": [], "error": str(exc) or exc.__class__.__name__}


def read_base_pals(save_root: Optional[Path] = None) -> dict:
    global _cache_key, _cache_value
    root = save_root or _save_root()
    player = _newest_player_save(root) if root.is_dir() else None
    if player is None:
        return _empty("no_save", "No Palworld save was found")
    level = player.parent.parent / "Level.sav"
    if not level.is_file():
        return _empty("no_save", "No Palworld world save was found")
    try:
        stat = level.stat()
        cache_key = (str(level), stat.st_mtime_ns, stat.st_size)
        if cache_key == _cache_key and _cache_value is not None:
            return dict(_cache_value)
        try:
            import palworld_save_tools  # noqa: F401
        except ImportError:
            return _empty("error", "Reading base Pals needs the palworld-save-tools package")
        world = _parse_world(decompress_sav(level.read_bytes()))
        result = {"ok": True, "status": "ready", "bases": bases_from_world(world), "error": ""}
        _cache_key = cache_key
        _cache_value = result
        return dict(result)
    except Exception as exc:
        return _empty("error", str(exc) or exc.__class__.__name__)
