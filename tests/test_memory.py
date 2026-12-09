"""Tests for transient vs persistent vs progress memory policies."""

from __future__ import annotations

import pytest

from player.inventory import Inventory, InventoryItem
from world.world_state import PersistencePolicy


def test_persistence_policy_parsing():
    assert PersistencePolicy.from_str("transient") == PersistencePolicy.TRANSIENT
    assert PersistencePolicy.from_str("PERSISTENT") == PersistencePolicy.PERSISTENT
    assert PersistencePolicy.from_str("progress") == PersistencePolicy.PROGRESS
    with pytest.raises(ValueError):
        PersistencePolicy.from_str("invalid_policy")


def test_transient_objects_reset_while_persistent_objects_survive(chapter1_bundle):
    world = chapter1_bundle["world"]
    obj_mgr = chapter1_bundle["object_manager"]
    mem_sys = chapter1_bundle["memory_system"]

    breaker = world.objects["obj_temp_breaker"]
    door = world.objects["door_rec_hall"]
    anchor = world.objects["obj_memory_anchor"]

    breaker.current_state["active"] = True
    door.current_state["open"] = True
    door.current_state["open_progress"] = 1.0
    mem_sys.set_object_state(world, "obj_memory_anchor", {"attuned": True})
    world.progress_flags["relay_powered"] = True

    snapshot = mem_sys.capture_persistent_snapshot(world, obj_mgr)
    mem_sys.restore_transient_baseline(world, obj_mgr)
    mem_sys.apply_persistent_snapshot(world, obj_mgr, snapshot)

    assert breaker.current_state["active"] is False
    assert door.current_state["open"] is False
    assert door.current_state["open_progress"] == 0.0
    assert anchor.current_state["attuned"] is True
    assert world.progress_flags["relay_powered"] is True


def test_inventory_drops_transient_items_and_keeps_persistent_items():
    inv = Inventory()
    inv.add_item(
        InventoryItem(
            item_id="item_storage_keycard",
            name="Storage Keycard",
            description="Transient pass",
            persistence=PersistencePolicy.TRANSIENT,
        )
    )
    inv.add_item(
        InventoryItem(
            item_id="item_memory_shard",
            name="Memory Shard",
            description="Persistent relic",
            persistence=PersistencePolicy.PERSISTENT,
        )
    )

    inv.reset_transient_items()
    assert not inv.has_item("item_storage_keycard")
    assert inv.has_item("item_memory_shard")
