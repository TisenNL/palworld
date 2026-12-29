"""Bake tools/data/dungeon-instances.json from a dungeon navigation catalogue.

The helper matches Level.sav MarkerPointId GUIDs to map portals through this
file. Rebuild when the game adds or moves dungeon entrances:

    py -3 tools/build_dungeon_catalog.py <navigation.json>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKERS = ROOT / "public" / "opgg-markers-palpagos.json"
OUT = ROOT / "tools" / "data" / "dungeon-instances.json"
MATCH_CM = 1.0


def _guid(value: str) -> str:
    return "".join(ch for ch in value.upper() if ch in "0123456789ABCDEF")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: py -3 tools/build_dungeon_catalog.py <navigation.json>")
    source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    rows = source["locations"] if isinstance(source, dict) else source
    portals = [
        marker
        for marker in json.loads(MARKERS.read_text(encoding="utf-8"))
        if marker.get("type") == "Dungeon" and marker.get("subtype") == "portal"
    ]
    catalog: list[dict] = []
    used: set[str] = set()
    for row in rows:
        if row.get("category") not in {None, "dungeon-entrances"}:
            continue
        guid = _guid(str(row.get("stateKey") or row.get("instanceId") or row.get("guid") or ""))
        if len(guid) != 32:
            continue
        game_x = float(row["x"] if "x" in row else row["gameX"])
        game_y = float(row["y"] if "y" in row else row["gameY"])
        best = None
        best_d = MATCH_CM
        for marker in portals:
            if marker["id"] in used:
                continue
            dist = abs(marker["gameX"] - game_x) + abs(marker["gameY"] - game_y)
            if dist <= best_d:
                best = marker
                best_d = dist
        if best is None:
            raise SystemExit(f"no map portal within {MATCH_CM} cm of a catalog entrance")
        used.add(best["id"])
        catalog.append(
            {"guid": guid, "markerId": best["id"], "gameX": game_x, "gameY": game_y}
        )
    if len(catalog) != len(portals):
        raise SystemExit(f"catalog {len(catalog)} does not cover {len(portals)} map portals")
    catalog.sort(key=lambda item: item["guid"])
    OUT.write_text(json.dumps(catalog, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {len(catalog)} dungeon portals")


if __name__ == "__main__":
    main()
