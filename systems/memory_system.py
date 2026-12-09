"""Memory and persistence policy management across Reality Resets."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

from systems.event_bus import EventBus
from world.object_manager import ObjectManager
from world.world_state import PersistencePolicy, WorldState


@dataclass
class MemorySnapshot:
    """Captured persistent memory and progress state preserved across resets."""

    persistent_objects: dict[str, dict[str, Any]] = field(default_factory=dict)
    progress_flags: dict[str, Any] = field(default_factory=dict)


class MemorySystem:
    """Enforces TRANSIENT vs PERSISTENT vs PROGRESS state rules."""

    def __init__(self, event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus

    def capture_persistent_snapshot(
        self,
        world: WorldState,
        object_manager: ObjectManager,
    ) -> MemorySnapshot:
        """Capture all PERSISTENT/PROGRESS object states and progress flags."""
        return MemorySnapshot(
            persistent_objects=object_manager.export_persistent_states(world),
            progress_flags=copy.deepcopy(world.progress_flags),
        )

    def restore_transient_baseline(
        self,
        world: WorldState,
        object_manager: ObjectManager,
    ) -> None:
        """Restore baseline grid and reset TRANSIENT objects only."""
        object_manager.reset_transient_objects(world)

    def apply_persistent_snapshot(
        self,
        world: WorldState,
        object_manager: ObjectManager,
        snapshot: MemorySnapshot,
    ) -> None:
        """Reapply preserved persistent object states and progress flags onto world."""
        object_manager.apply_persistent_states(world, snapshot.persistent_objects)
        world.progress_flags = copy.deepcopy(snapshot.progress_flags)

    def set_object_state(
        self,
        world: WorldState,
        object_id: str,
        updates: dict[str, Any],
    ) -> bool:
        """Update an object's current_state and emit memory events if persistent."""
        obj = world.objects.get(object_id)
        if obj is None:
            return False
        obj.current_state.update(updates)
        if self.event_bus is not None and obj.persistence == PersistencePolicy.PERSISTENT:
            self.event_bus.emit(
                "memory_updated",
                object_id=object_id,
                room_id=obj.room_id,
                state=copy.deepcopy(obj.current_state),
            )
        return True
