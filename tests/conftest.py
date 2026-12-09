"""Shared pytest fixtures for THE LOOP test suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from systems.event_bus import EventBus  # noqa: E402
from systems.ghost_system import GhostSystem  # noqa: E402
from systems.loop_manager import LoopManager  # noqa: E402
from systems.memory_system import MemorySystem  # noqa: E402
from systems.narrative_system import NarrativeSystem  # noqa: E402
from systems.puzzle_system import PuzzleSystem  # noqa: E402
from world.map_loader import MapLoader  # noqa: E402
from world.object_manager import ObjectManager  # noqa: E402
from world.room_manager import RoomManager  # noqa: E402


@pytest.fixture
def chapter1_bundle():
    """Load a fresh Chapter 01 world and all core subsystems."""
    loader = MapLoader()
    world, ch_cfg = loader.load_chapter_world("ch_01_awakening")
    puzzles_cfg = loader.load_puzzles_config("ch_01_awakening")
    bus = EventBus()
    obj_mgr = ObjectManager()
    room_mgr = RoomManager()
    mem_sys = MemorySystem(bus)
    ghost_sys = GhostSystem(bus)
    puzzle_sys = PuzzleSystem(puzzles_cfg, bus)
    narrative_sys = NarrativeSystem(ch_cfg.get("clues", []), bus)
    loop_mgr = LoopManager(mem_sys, ghost_sys, obj_mgr, room_mgr, bus)

    spawn = ch_cfg["spawn"]
    ghost_sys.start_recording(
        world.chapter_id, world.loop_number, spawn["x"], spawn["y"], spawn["angle"]
    )
    return {
        "world": world,
        "chapter_cfg": ch_cfg,
        "bus": bus,
        "object_manager": obj_mgr,
        "room_manager": room_mgr,
        "memory_system": mem_sys,
        "ghost_system": ghost_sys,
        "puzzle_system": puzzle_sys,
        "narrative_system": narrative_sys,
        "loop_manager": loop_mgr,
    }
