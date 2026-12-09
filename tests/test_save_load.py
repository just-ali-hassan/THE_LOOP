"""Tests for atomic SQLite save/load, schema validation, and corrupt file recovery."""

from __future__ import annotations

from pathlib import Path

from database.database import Database
from database.save_manager import SaveManager
from player.inventory import Inventory, InventoryItem
from systems.ghost_system import GhostSample
from world.world_state import PersistencePolicy


def test_atomic_save_and_load_round_trip(tmp_path: Path, chapter1_bundle):
    db = Database(tmp_path / "test_save.db")
    save_mgr = SaveManager(db)

    world = chapter1_bundle["world"]
    obj_mgr = chapter1_bundle["object_manager"]
    mem_sys = chapter1_bundle["memory_system"]
    narrative_sys = chapter1_bundle["narrative_system"]
    puzzle_sys = chapter1_bundle["puzzle_system"]
    ghost_sys = chapter1_bundle["ghost_system"]

    inv = Inventory()
    inv.add_item(
        InventoryItem(
            item_id="item_storage_keycard",
            name="Storage Keycard",
            description="Keycard",
            persistence=PersistencePolicy.TRANSIENT,
        )
    )

    world.loop_number = 2
    world.progress_flags["relay_powered"] = True
    world.objects["obj_memory_anchor"].current_state["attuned"] = True
    narrative_sys.discover_clue("clue_01_protocol", loop_number=1)
    puzzle_sys.notify_switch_activated("sw_relay_alpha", world)
    puzzle_sys.notify_switch_activated("sw_relay_beta", world)
    ghost_sys.update_recording(0.2, 4.0, 3.5, 0.5)
    ghost_sys.finalize_recording("ch_01_awakening", 1, 4.0, 3.5, 0.5)

    save_mgr.save_game(
        save_id=1,
        save_name="Test Slot",
        world=world,
        player_x=8.25,
        player_y=4.5,
        player_angle=1.25,
        inventory=inv,
        object_manager=obj_mgr,
        memory_system=mem_sys,
        narrative_system=narrative_sys,
        puzzle_system=puzzle_sys,
        ghost_system=ghost_sys,
    )

    assert save_mgr.has_any_save() is True
    loaded = save_mgr.load_game(1)
    assert loaded is not None
    assert loaded.chapter_id == "ch_01_awakening"
    assert loaded.loop_number == 2
    assert loaded.player_x == 8.25
    assert loaded.player_y == 4.5
    assert loaded.memories["obj_memory_anchor"]["state"]["attuned"] is True
    assert loaded.progress_flags["relay_powered"] is True
    assert any(c["clue_id"] == "clue_01_protocol" for c in loaded.clues)
    assert any(p["puzzle_id"] == "puz_relay_sequence" and p["status"] == "solved" for p in loaded.puzzle_progress)
    assert len(loaded.ghost_recordings) == 1
    assert len(loaded.inventory_items) == 1


def test_corrupt_save_database_is_backed_up_and_recovered(tmp_path: Path):
    db_path = tmp_path / "corrupt.db"
    db_path.write_bytes(b"NOT A VALID SQLITE DATABASE FILE!!!")

    db = Database(db_path)
    save_mgr = SaveManager(db)

    assert db.corrupt_backup_path is not None
    assert db.corrupt_backup_path.exists()
    assert save_mgr.last_recovery_notice != ""
    assert save_mgr.has_any_save() is False
    assert save_mgr.load_game(1) is None


def test_multiple_save_slots_and_future_schema_recovery(tmp_path: Path, chapter1_bundle):
    db_path = tmp_path / "slots.db"
    db = Database(db_path)
    save_mgr = SaveManager(db)

    world = chapter1_bundle["world"]
    obj_mgr = chapter1_bundle["object_manager"]
    mem_sys = chapter1_bundle["memory_system"]
    narrative_sys = chapter1_bundle["narrative_system"]
    puzzle_sys = chapter1_bundle["puzzle_system"]
    ghost_sys = chapter1_bundle["ghost_system"]
    inv = Inventory()

    world.loop_number = 2
    save_mgr.save_game(1, "Slot 1", world, 2.5, 3.5, 0.0, inv, obj_mgr, mem_sys, narrative_sys, puzzle_sys, ghost_sys)
    world.loop_number = 4
    save_mgr.save_game(2, "Slot 2", world, 9.5, 5.5, 1.0, inv, obj_mgr, mem_sys, narrative_sys, puzzle_sys, ghost_sys)

    assert save_mgr.load_game(1).loop_number == 2
    assert save_mgr.load_game(2).loop_number == 4

    # Simulate newer incompatible schema version -> safely backed up & recovered
    with db.session() as conn:
        conn.execute("UPDATE schema_meta SET value = '999' WHERE key = 'schema_version';")
    db2 = Database(db_path)
    save_mgr2 = SaveManager(db2)
    assert db2.corrupt_backup_path is not None
    assert save_mgr2.has_any_save() is False

