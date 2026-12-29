"""Build tools/data/list-save-catalog.json from public list data and source catalogs.

The helper matches save flags to list ids through this file. Coordinates stay in
the generator inputs; the committed catalog only stores flag -> list id.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "data" / "list-save-catalog.json"

LAND_MIN = (-1099400.0, -724400.0)
PER_PIXEL = 459.0
INGAME_X_START = 1000.0 + (-582888.0 - LAND_MIN[0]) / PER_PIXEL
INGAME_Y_START = 1000.0 + (-301000.0 - LAND_MIN[1]) / PER_PIXEL

TOWER_FLAGS = {
    "BOSS_BATTLE_NAME_GrassBoss": "tower-rayne-syndicate-boss-zoe-grizzbolt-lv10",
    "BOSS_BATTLE_NAME_ForestBoss": "tower-free-pal-alliance-founder-lily-lyleen-lv20",
    "BOSS_BATTLE_NAME_DesertBoss": "tower-pidf-commander-marcus-faleris-lv30",
    "BOSS_BATTLE_NAME_DessertBoss": "tower-pidf-commander-marcus-faleris-lv30",
    "BOSS_BATTLE_NAME_ElectricBoss": "tower-brothers-of-the-eternal-pyre-soul-leader-axel-orserk-lv40",
    "BOSS_BATTLE_NAME_VoltBoss": "tower-brothers-of-the-eternal-pyre-soul-leader-axel-orserk-lv40",
    "BOSS_BATTLE_NAME_VolcanoBoss": "tower-brothers-of-the-eternal-pyre-soul-leader-axel-orserk-lv40",
    "BOSS_BATTLE_NAME_SnowBoss": "tower-pal-genetic-research-unit-commander-victor-shadowbeak-lv50",
    "BOSS_BATTLE_NAME_IceBoss": "tower-pal-genetic-research-unit-commander-victor-shadowbeak-lv50",
    "BOSS_BATTLE_NAME_SakurajimaBoss": "tower-leader-of-the-moonflowers-saya-selyne-lv55",
    "BOSS_BATTLE_NAME_VikingBoss": "tower-jarl-of-feybreak-bjorn-bastigor-lv60",
    "BOSS_BATTLE_NAME_KingWhale": "tower-high-keeper-of-the-azure-covenant-auri-shaolong-lv68",
}


def rpos(x: float, y: float) -> tuple[int, int]:
    sx = (x - LAND_MIN[0]) / PER_PIXEL
    sy = (y - LAND_MIN[1]) / PER_PIXEL
    return round(sy - INGAME_Y_START), round(sx - INGAME_X_START)


def nearest(items: list[dict], x: int, y: int, limit: int) -> dict | None:
    best = None
    best_d = limit + 1
    for item in items:
        dist = abs(item["x"] - x) + abs(item["y"] - y)
        if dist < best_d:
            best = item
            best_d = dist
    return best


def note_id_for(name: str) -> str | None:
    text = name.replace("’", "'").replace(":", "").strip()
    day = re.search(r"Day\s+([0-9]+(?:-[0-9]+)?|XX)$", text, re.I)
    if "Castaway" in text and day:
        token = day.group(1)
        return "Day-xx" if token.upper() == "XX" else f"Day{token}"
    series = (
        ("Zoe Rayne", "GrassBoss"),
        ("Lily Everhart", "ForestBoss"),
        ("Marcus Dryden", "DesertBoss"),
        ("Victor Ashford", "SnowBoss"),
        ("Axel Travers", "VolcanoBoss"),
        ("Saya Kurosaki", "SakurajimaBoss"),
        ("Bjorn Seligsson", "VikingBoss"),
        ("Auri", "SorajimaBoss"),
    )
    for prefix, key in series:
        if prefix in text:
            num = re.search(r"(\d+)\s*$", text)
            if num:
                return f"{key}{num.group(1)}"
    if text.lower().startswith("a letter penned"):
        return "ForestBoss4"
    return None


def main() -> None:
    data = json.loads((ROOT / "public" / "data.json").read_text(encoding="utf-8"))
    notes: dict[str, str] = {}
    for item in data["journals"]:
        note = note_id_for(item["name"])
        if note is None or note in notes:
            raise SystemExit(f"Journal note id missing or duplicated: {item['id']}")
        notes[note] = item["id"]

    ft_src = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    poi_src = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if ft_src is None or poi_src is None:
        raise SystemExit("Usage: py -3 tools/build_list_save_catalog.py <fast-travel-guids.json> <pois.json>")

    travel: dict[str, str] = {}
    for guid, row in json.loads(ft_src.read_text(encoding="utf-8")).items():
        if "x" not in row or "y" not in row:
            continue
        item = nearest(data["travel"], *rpos(float(row["x"]), float(row["y"])), 2)
        if item:
            travel[guid.upper()] = item["id"]

    effigies: dict[str, str] = {}
    for row in json.loads((ROOT / "tools" / "data" / "effigy-instances.json").read_text(encoding="utf-8")):
        item = nearest(data["effigies"], *rpos(float(row["gameX"]), float(row["gameY"])), 2)
        if item:
            effigies[str(row["guid"]).upper()] = item["id"]

    alphas: dict[str, str] = {}
    for poi in json.loads(poi_src.read_text(encoding="utf-8")):
        if poi.get("mapId") != "palpagos" or poi.get("layerId") not in {"alpha_pals", "sealed_realm"}:
            continue
        spawner = str(poi.get("notes") or "").split("|")[0].strip()
        item = nearest(data["alphas"], *rpos(float(poi["x"]), float(poi["y"])), 3)
        if spawner and item:
            alphas[spawner] = item["id"]
    if any(item["id"] == "eye-of-cthulhu-45" for item in data["alphas"]):
        alphas["BOSS_YakushimaBoss001"] = "eye-of-cthulhu-45"

    bounties: dict[str, str] = {}
    text = (ROOT / "tools" / "data" / "map_data_en.js").read_text(encoding="utf-8")
    for x, y, boss_id in re.findall(
        r'\{"pos":\{"X":(-?\d+(?:\.\d+)?),"Y":(-?\d+(?:\.\d+)?)[^}]*\},"type":"NPC"[^}]*"id":"(BOSS_[^"]+)"',
        text,
    ):
        item = nearest(data["bounties"], *rpos(float(x), float(y)), 3)
        if item:
            bounties[boss_id] = item["id"]

    catalog = {
        "notes": notes,
        "fastTravel": travel,
        "effigies": effigies,
        "alphas": alphas,
        "bounties": bounties,
        "towers": TOWER_FLAGS,
    }
    OUT.write_text(json.dumps(catalog, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "notes", len(notes),
        "travel", len(travel),
        "effigies", len(effigies),
        "alphas", len(alphas),
        "bounties", len(bounties),
        "towers", len(TOWER_FLAGS),
    )


if __name__ == "__main__":
    main()
