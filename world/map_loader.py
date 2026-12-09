"""Data-driven JSON loader for chapters, maps, rooms, objects, and puzzles."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

import config
from world.world_state import GameObject, PersistencePolicy, RoomDef, WorldState


class MapLoader:
    """Loads chapter, room, object, and puzzle definitions from JSON files."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else config.DATA_DIR

    def _read_json(self, filename: str) -> dict[str, Any]:
        path = self.data_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing data file: {path}")
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def load_chapters(self) -> dict[str, dict[str, Any]]:
        """Return chapter configs keyed by chapter_id."""
        raw = self._read_json("chapters.json")
        return {ch["chapter_id"]: ch for ch in raw.get("chapters", [])}

    def load_puzzles_config(self, chapter_id: str | None = None) -> list[dict[str, Any]]:
        """Return list of puzzle definition dicts, optionally filtered by chapter_id."""
        raw = self._read_json("puzzles.json")
        puzzles = list(raw.get("puzzles", []))
        if chapter_id is not None:
            puzzles = [p for p in puzzles if p.get("chapter_id", "ch_01_awakening") == chapter_id]
        return puzzles

    def load_chapter_world(self, chapter_id: str = "ch_01_awakening") -> tuple[WorldState, dict[str, Any]]:
        """Build a fresh baseline WorldState and return (world_state, chapter_config)."""
        chapters = self.load_chapters()
        if chapter_id not in chapters:
            raise KeyError(f"Unknown chapter_id: {chapter_id!r}")
        chapter_cfg = chapters[chapter_id]
        map_id = chapter_cfg["map_id"]

        rooms_raw = self._read_json("rooms.json")
        maps = {m["map_id"]: m for m in rooms_raw.get("maps", [])}
        if map_id not in maps:
            raise KeyError(f"Unknown map_id {map_id!r} for chapter {chapter_id!r}")
        map_cfg = maps[map_id]

        grid = np.array(map_cfg["grid"], dtype=np.int32)
        base_grid = grid.copy()
        texture_map = {int(k): str(v) for k, v in map_cfg.get("textures", {}).items()}

        rooms: dict[str, RoomDef] = {}
        for r in map_cfg.get("rooms", []):
            b = r["bounds"]
            rooms[r["room_id"]] = RoomDef(
                room_id=r["room_id"],
                name=r["name"],
                description=r.get("description", ""),
                x1=int(b["x1"]),
                y1=int(b["y1"]),
                x2=int(b["x2"]),
                y2=int(b["y2"]),
                ambient_light=float(r.get("ambient_light", config.AMBIENT_LIGHT_BASE)),
            )

        objects_raw = self._read_json("objects.json")
        objects: dict[str, GameObject] = {}
        known_keys = {
            "object_id",
            "room_id",
            "object_type",
            "display_name",
            "x",
            "y",
            "persistence",
            "initial_state",
            "ghost_interactable",
            "sprite",
            "inspect_text",
        }
        for obj_cfg in objects_raw.get("objects", []):
            if obj_cfg.get("chapter_id", "ch_01_awakening") != chapter_id:
                continue
            initial = dict(obj_cfg.get("initial_state", {}))
            extra = {k: v for k, v in obj_cfg.items() if k not in known_keys}
            obj = GameObject(
                object_id=obj_cfg["object_id"],
                room_id=obj_cfg["room_id"],
                object_type=obj_cfg["object_type"],
                display_name=obj_cfg["display_name"],
                x=float(obj_cfg["x"]),
                y=float(obj_cfg["y"]),
                persistence=PersistencePolicy.from_str(obj_cfg["persistence"]),
                initial_state=initial,
                current_state=dict(initial),
                ghost_interactable=bool(obj_cfg.get("ghost_interactable", False)),
                sprite=str(obj_cfg.get("sprite", "")),
                inspect_text=str(obj_cfg.get("inspect_text", "")),
                extra=extra,
            )
            objects[obj.object_id] = obj

        world = WorldState(
            chapter_id=chapter_id,
            map_id=map_id,
            grid=grid,
            base_grid=base_grid,
            texture_map=texture_map,
            rooms=rooms,
            objects=objects,
            dynamic_rules=list(chapter_cfg.get("dynamic_rules", [])),
        )
        return world, chapter_cfg
