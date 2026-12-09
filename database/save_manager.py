"""Atomic SQLite save/load manager with validation and recovery."""

from __future__ import annotations

import json
import logging
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from database.database import Database, DatabaseError
from player.inventory import Inventory
from systems.ghost_system import GhostRecording, GhostSystem
from systems.memory_system import MemorySystem
from systems.narrative_system import NarrativeSystem
from systems.puzzle_system import PuzzleSystem
from world.object_manager import ObjectManager
from world.world_state import WorldState

logger = logging.getLogger("the_loop.save_manager")


@dataclass(frozen=True)
class SaveSlotSummary:
    """Metadata summary of a saved game slot."""

    save_id: int
    save_name: str
    chapter_id: str
    loop_number: int
    updated_at: str


@dataclass
class LoadedSaveData:
    """Validated save payload ready to restore into active game systems."""

    save_id: int
    save_name: str
    chapter_id: str
    loop_number: int
    player_x: float
    player_y: float
    player_angle: float
    inventory_items: list[dict[str, Any]]
    progress_flags: dict[str, Any]
    memories: dict[str, dict[str, Any]]
    clues: list[dict[str, Any]]
    puzzle_progress: list[dict[str, Any]]
    ghost_recordings: list[GhostRecording]


class SaveManager:
    """Handles atomic persistence and validated restoration of game state."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self.last_recovery_notice: str = ""
        healthy = self.db.initialize()
        if not healthy and self.db.corrupt_backup_path is not None:
            self.last_recovery_notice = (
                f"Damaged save file backed up to {self.db.corrupt_backup_path.name}. "
                "Starting with a clean save database."
            )

    def has_any_save(self) -> bool:
        """Return True if at least one valid save slot exists."""
        return len(self.list_saves()) > 0

    def list_saves(self) -> list[SaveSlotSummary]:
        """Return all save slot summaries ordered by updated_at descending."""
        try:
            with self.db.session() as conn:
                rows = conn.execute(
                    """
                    SELECT save_id, save_name, chapter_id, loop_number, updated_at
                    FROM save_games
                    ORDER BY updated_at DESC;
                    """
                ).fetchall()
            return [
                SaveSlotSummary(
                    save_id=int(r["save_id"]),
                    save_name=str(r["save_name"]),
                    chapter_id=str(r["chapter_id"]),
                    loop_number=int(r["loop_number"]),
                    updated_at=str(r["updated_at"]),
                )
                for r in rows
            ]
        except sqlite3.DatabaseError as exc:
            logger.error("Failed listing saves: %s", exc)
            self.db.backup_corrupt_db()
            self.db.initialize()
            return []

    def save_game(
        self,
        save_id: int,
        save_name: str,
        world: WorldState,
        player_x: float,
        player_y: float,
        player_angle: float,
        inventory: Inventory,
        object_manager: ObjectManager,
        memory_system: MemorySystem,
        narrative_system: NarrativeSystem,
        puzzle_system: PuzzleSystem,
        ghost_system: GhostSystem,
    ) -> None:
        """Atomically persist all durable game state inside a single transaction."""
        updated_at = datetime.now(timezone.utc).isoformat()
        snapshot = memory_system.capture_persistent_snapshot(world, object_manager)
        inv_json = json.dumps(inventory.export_items())
        flags_json = json.dumps(snapshot.progress_flags)
        clue_rows = narrative_system.export_clues()
        puzzle_rows = puzzle_system.export_progress()
        recordings = list(ghost_system.recordings)

        try:
            with self.db.session(immediate=True) as conn:
                conn.execute(
                    """
                    INSERT INTO save_games (
                        save_id, save_name, chapter_id, loop_number,
                        player_x, player_y, player_angle,
                        inventory_json, progress_flags_json, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(save_id) DO UPDATE SET
                        save_name = excluded.save_name,
                        chapter_id = excluded.chapter_id,
                        loop_number = excluded.loop_number,
                        player_x = excluded.player_x,
                        player_y = excluded.player_y,
                        player_angle = excluded.player_angle,
                        inventory_json = excluded.inventory_json,
                        progress_flags_json = excluded.progress_flags_json,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        save_id,
                        save_name,
                        world.chapter_id,
                        int(world.loop_number),
                        float(player_x),
                        float(player_y),
                        float(player_angle),
                        inv_json,
                        flags_json,
                        updated_at,
                    ),
                )

                conn.execute("DELETE FROM memories WHERE save_id = ?;", (save_id,))
                for obj_id, mem_data in snapshot.persistent_objects.items():
                    conn.execute(
                        """
                        INSERT INTO memories (save_id, object_id, room_id, serialized_state)
                        VALUES (?, ?, ?, ?);
                        """,
                        (
                            save_id,
                            obj_id,
                            str(mem_data.get("room_id", "")),
                            json.dumps(mem_data.get("state", {})),
                        ),
                    )

                conn.execute("DELETE FROM clues WHERE save_id = ?;", (save_id,))
                for c in clue_rows:
                    conn.execute(
                        """
                        INSERT INTO clues (save_id, clue_id, discovered, discovered_at)
                        VALUES (?, ?, ?, ?);
                        """,
                        (save_id, c["clue_id"], int(c["discovered"]), str(c["discovered_at"])),
                    )

                conn.execute("DELETE FROM puzzle_progress WHERE save_id = ?;", (save_id,))
                for p in puzzle_rows:
                    conn.execute(
                        """
                        INSERT INTO puzzle_progress (save_id, puzzle_id, status, completion_loop)
                        VALUES (?, ?, ?, ?);
                        """,
                        (save_id, p["puzzle_id"], str(p["status"]), p["completion_loop"]),
                    )

                conn.execute("DELETE FROM ghost_recordings WHERE save_id = ?;", (save_id,))
                for rec in recordings:
                    conn.execute(
                        """
                        INSERT INTO ghost_recordings (
                            save_id, recording_id, chapter_id, loop_number, recording_json, duration
                        )
                        VALUES (?, ?, ?, ?, ?, ?);
                        """,
                        (
                            save_id,
                            rec.recording_id,
                            rec.chapter_id,
                            int(rec.loop_number),
                            rec.to_json(),
                            float(rec.duration),
                        ),
                    )
        except Exception as exc:
            logger.exception("Atomic save failed for slot %s: %s", save_id, exc)
            raise

    def load_game(self, save_id: int = 1) -> LoadedSaveData | None:
        """Load and validate a saved game slot. Backs up corrupt data if damaged."""
        try:
            with self.db.session() as conn:
                row = conn.execute(
                    "SELECT * FROM save_games WHERE save_id = ?;", (save_id,)
                ).fetchone()
                if row is None:
                    return None

                loop_number = int(row["loop_number"])
                px = float(row["player_x"])
                py = float(row["player_y"])
                pangle = float(row["player_angle"])
                if loop_number < 1 or not (
                    math.isfinite(px) and math.isfinite(py) and math.isfinite(pangle)
                ):
                    raise DatabaseError("Invalid player coordinates or loop number in save_games.")

                inv_items = json.loads(row["inventory_json"])
                progress_flags = json.loads(row["progress_flags_json"])
                if not isinstance(inv_items, list) or not isinstance(progress_flags, dict):
                    raise DatabaseError("Corrupt inventory or progress_flags JSON structure.")

                mem_rows = conn.execute(
                    "SELECT object_id, room_id, serialized_state FROM memories WHERE save_id = ?;",
                    (save_id,),
                ).fetchall()
                memories: dict[str, dict[str, Any]] = {}
                for mr in mem_rows:
                    memories[str(mr["object_id"])] = {
                        "room_id": str(mr["room_id"]),
                        "state": json.loads(mr["serialized_state"]),
                    }

                clue_rows = conn.execute(
                    "SELECT clue_id, discovered, discovered_at FROM clues WHERE save_id = ?;",
                    (save_id,),
                ).fetchall()
                clues = [
                    {
                        "clue_id": str(cr["clue_id"]),
                        "discovered": int(cr["discovered"]),
                        "discovered_at": str(cr["discovered_at"]),
                    }
                    for cr in clue_rows
                ]

                puz_rows = conn.execute(
                    "SELECT puzzle_id, status, completion_loop FROM puzzle_progress WHERE save_id = ?;",
                    (save_id,),
                ).fetchall()
                puzzle_progress = [
                    {
                        "puzzle_id": str(pr["puzzle_id"]),
                        "status": str(pr["status"]),
                        "completion_loop": pr["completion_loop"],
                    }
                    for pr in puz_rows
                ]

                rec_rows = conn.execute(
                    """
                    SELECT recording_json FROM ghost_recordings
                    WHERE save_id = ? ORDER BY loop_number ASC;
                    """,
                    (save_id,),
                ).fetchall()
                recordings = [GhostRecording.from_json(rr["recording_json"]) for rr in rec_rows]

                return LoadedSaveData(
                    save_id=int(row["save_id"]),
                    save_name=str(row["save_name"]),
                    chapter_id=str(row["chapter_id"]),
                    loop_number=loop_number,
                    player_x=px,
                    player_y=py,
                    player_angle=pangle,
                    inventory_items=inv_items,
                    progress_flags=progress_flags,
                    memories=memories,
                    clues=clues,
                    puzzle_progress=puzzle_progress,
                    ghost_recordings=recordings,
                )
        except (sqlite3.DatabaseError, json.JSONDecodeError, KeyError, ValueError, DatabaseError) as exc:
            logger.error("Failed to load save slot %s: %s", save_id, exc)
            backup = self.db.backup_corrupt_db()
            self.db.initialize()
            if backup is not None:
                self.last_recovery_notice = (
                    f"Save data was damaged and backed up to {backup.name}."
                )
            return None

    def delete_save(self, save_id: int) -> None:
        """Delete a save slot."""
        with self.db.session() as conn:
            conn.execute("DELETE FROM save_games WHERE save_id = ?;", (save_id,))
