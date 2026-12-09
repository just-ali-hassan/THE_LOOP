"""Loop Manager executing the 6-step Reality Reset algorithm (Section 4.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import config
from systems.event_bus import EventBus
from systems.ghost_system import GhostSystem
from systems.memory_system import MemorySystem
from world.object_manager import ObjectManager
from world.room_manager import RoomManager
from world.world_state import WorldState


@dataclass
class ResetTransitionState:
    """Tracks visual/audio reset transition progress."""

    active: bool = False
    elapsed: float = 0.0
    duration: float = config.RESET_TRANSITION_DURATION

    @property
    def progress(self) -> float:
        if self.duration <= 0:
            return 1.0
        return min(1.0, self.elapsed / self.duration)


class LoopManager:
    """Coordinates world resets, loop increments, memory preservation, and ghost handoff."""

    def __init__(
        self,
        memory_system: MemorySystem,
        ghost_system: GhostSystem,
        object_manager: ObjectManager,
        room_manager: RoomManager,
        event_bus: EventBus | None = None,
    ) -> None:
        self.memory_system = memory_system
        self.ghost_system = ghost_system
        self.object_manager = object_manager
        self.room_manager = room_manager
        self.event_bus = event_bus
        self.transition = ResetTransitionState()

    def trigger_reset(
        self,
        world: WorldState,
        player_pose: tuple[float, float, float],
        chapter_spawn: tuple[float, float, float],
        solved_puzzles: set[str],
    ) -> tuple[float, float, float]:
        """Execute the 6-step reset algorithm and return the new player spawn pose.

        Steps:
        1. Finalize and save the current ghost recording.
        2. Preserve persistent object states and progress flags.
        3. Restore the chapter's baseline transient world snapshot.
        4. Reapply persistent object states and progress flags.
        5. Increment loop number and select previous ghost recording for replay.
        6. Start reset transition, reposition player at chapter spawn, and resume.
        """
        px, py, pangle = player_pose
        sx, sy, sangle = chapter_spawn

        if self.event_bus is not None:
            self.event_bus.emit("loop_reset_started", from_loop=world.loop_number)

        # 1. Finalize and save current ghost recording
        recorded = self.ghost_system.finalize_recording(
            chapter_id=world.chapter_id,
            loop_number=world.loop_number,
            x=px,
            y=py,
            angle=pangle,
        )

        # 2. Preserve persistent object states and progress flags
        snapshot = self.memory_system.capture_persistent_snapshot(world, self.object_manager)

        # 3. Restore baseline transient world snapshot
        self.memory_system.restore_transient_baseline(world, self.object_manager)

        # 4. Reapply persistent object states and progress flags
        self.memory_system.apply_persistent_snapshot(world, self.object_manager, snapshot)

        # 5. Increment loop number and select the recorded run for ghost playback
        world.loop_number += 1
        world.elapsed_loop_time = 0.0
        self.ghost_system.select_recording_for_playback(recorded)
        self.ghost_system.start_recording(
            chapter_id=world.chapter_id,
            loop_number=world.loop_number,
            x=sx,
            y=sy,
            angle=sangle,
        )

        # Re-apply deterministic dynamic reality rules for the new loop
        self.room_manager.apply_dynamic_reality(world, solved_puzzles)
        self.object_manager.update_doors(world, 0.0)

        # 6. Play reset transition and return spawn pose
        self.transition = ResetTransitionState(active=True, elapsed=0.0)

        if self.event_bus is not None:
            self.event_bus.emit(
                "loop_reset_completed",
                loop_number=world.loop_number,
                recording_id=recorded.recording_id,
            )

        return sx, sy, sangle

    def update_transition(self, dt: float) -> None:
        """Advance reset transition overlay animation."""
        if not self.transition.active:
            return
        self.transition.elapsed += dt
        if self.transition.elapsed >= self.transition.duration:
            self.transition.active = False
            self.transition.elapsed = self.transition.duration
