"""Data-driven JSON puzzle engine supporting all 6 Section 4.4 puzzle types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from systems.event_bus import EventBus
from world.world_state import WorldState


class PuzzleStatus(str, Enum):
    """Evaluation status of a puzzle."""

    UNSOLVED = "unsolved"
    ACTIVE = "active"
    SOLVED = "solved"


@dataclass
class PuzzleState:
    """Runtime tracking for a single JSON-defined puzzle."""

    puzzle_id: str
    title: str
    puzzle_type: str
    config: dict[str, Any]
    status: PuzzleStatus = PuzzleStatus.UNSOLVED
    completion_loop: int | None = None
    sequence_progress: list[str] = field(default_factory=list)
    timer_elapsed: float = 0.0
    timer_running: bool = False

    @property
    def persistent(self) -> bool:
        return bool(self.config.get("persistent", True))


class PuzzleSystem:
    """Evaluates reusable JSON puzzle definitions and emits solve events."""

    SUPPORTED_TYPES = {
        "item_requirement",
        "switch_sequence",
        "object_placement",
        "timed_event",
        "ghost_triggered_plate",
        "multi_loop_condition",
    }

    def __init__(self, puzzle_defs: list[dict[str, Any]], event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus
        self.puzzles: dict[str, PuzzleState] = {}
        for pdef in puzzle_defs:
            ptype = pdef["puzzle_type"]
            if ptype not in self.SUPPORTED_TYPES:
                raise ValueError(f"Unsupported puzzle_type: {ptype!r}")
            pid = pdef["puzzle_id"]
            self.puzzles[pid] = PuzzleState(
                puzzle_id=pid,
                title=pdef.get("title", pid),
                puzzle_type=ptype,
                config=dict(pdef),
            )

    @property
    def solved_ids(self) -> set[str]:
        """Return set of currently solved puzzle IDs."""
        return {pid for pid, st in self.puzzles.items() if st.status == PuzzleStatus.SOLVED}

    def reset_non_persistent_puzzles(self) -> None:
        """Reset transient puzzles (such as ghost plates or sequence progress) on loop reset."""
        for p in self.puzzles.values():
            if not p.persistent:
                p.status = PuzzleStatus.UNSOLVED
                p.completion_loop = None
            p.sequence_progress.clear()
            p.timer_elapsed = 0.0
            p.timer_running = False

    def notify_switch_activated(self, switch_id: str, world: WorldState) -> list[str]:
        """Record a switch activation for switch_sequence and timed_event puzzles."""
        newly_solved: list[str] = []
        for p in self.puzzles.values():
            if p.status == PuzzleStatus.SOLVED:
                continue
            if p.puzzle_type == "switch_sequence":
                seq: list[str] = list(p.config.get("sequence", []))
                if switch_id not in seq:
                    continue
                expected = seq[len(p.sequence_progress)]
                if switch_id == expected:
                    p.sequence_progress.append(switch_id)
                    if len(p.sequence_progress) == len(seq):
                        self._mark_solved(p, world)
                        newly_solved.append(p.puzzle_id)
                else:
                    # Wrong order resets sequence (and restarts from step 0 if it equals seq[0])
                    p.sequence_progress = [switch_id] if switch_id == seq[0] else []
            elif p.puzzle_type == "timed_event":
                trigger_id = p.config.get("trigger_object_id")
                if switch_id == trigger_id:
                    p.timer_running = True
                    p.timer_elapsed = 0.0
        return newly_solved

    def check_item_requirement(
        self,
        puzzle_id: str,
        inventory_items: set[str],
        world: WorldState,
    ) -> PuzzleStatus:
        """Evaluate an item_requirement puzzle when the player interacts with its target."""
        p = self.puzzles.get(puzzle_id)
        if p is None:
            return PuzzleStatus.UNSOLVED
        if p.status == PuzzleStatus.SOLVED:
            return PuzzleStatus.SOLVED
        required_item = p.config.get("required_item_id")
        if required_item in inventory_items:
            self._mark_solved(p, world)
        return p.status

    def evaluate_all(
        self,
        world: WorldState,
        inventory_items: set[str] | None = None,
        dt: float = 0.0,
    ) -> dict[str, PuzzleStatus]:
        """Evaluate continuous puzzle conditions (plates, placement, timed, multi-loop)."""
        inv = inventory_items or set()
        for p in self.puzzles.values():
            if p.puzzle_type == "ghost_triggered_plate":
                self._eval_ghost_plate(p, world)
            elif p.puzzle_type == "object_placement":
                self._eval_object_placement(p, world)
            elif p.puzzle_type == "timed_event":
                self._eval_timed_event(p, world, dt)
            elif p.puzzle_type == "multi_loop_condition":
                self._eval_multi_loop(p, world)
            elif p.puzzle_type == "item_requirement" and p.status != PuzzleStatus.SOLVED:
                # Remains unsolved until explicit interaction unless auto_check=True
                if p.config.get("auto_check") and p.config.get("required_item_id") in inv:
                    self._mark_solved(p, world)
        return {pid: p.status for pid, p in self.puzzles.items()}

    def _eval_ghost_plate(self, p: PuzzleState, world: WorldState) -> None:
        plate_id = p.config.get("plate_object_id", "")
        plate = world.objects.get(plate_id)
        if plate is None:
            p.status = PuzzleStatus.UNSOLVED
            return

        require_ghost = bool(p.config.get("require_ghost", True))
        by_ghost = bool(plate.current_state.get("pressed_by_ghost", False))
        by_player = bool(plate.current_state.get("pressed", False))
        active = by_ghost if require_ghost else (by_ghost or by_player)

        if active:
            if p.status != PuzzleStatus.SOLVED:
                self._mark_solved(p, world)
        else:
            # Plate puzzle resets when ghost steps off if non-persistent
            if not p.persistent:
                p.status = PuzzleStatus.UNSOLVED
                flag = p.config.get("unlock_flag")
                if flag:
                    world.progress_flags[flag] = False

    def _eval_object_placement(self, p: PuzzleState, world: WorldState) -> None:
        if p.status == PuzzleStatus.SOLVED:
            return
        target_id = p.config.get("target_object_id", "")
        required_item = p.config.get("placed_item_id", "")
        obj = world.objects.get(target_id)
        if obj is not None and obj.current_state.get("placed_item_id") == required_item:
            self._mark_solved(p, world)

    def _eval_timed_event(self, p: PuzzleState, world: WorldState, dt: float) -> None:
        if p.status == PuzzleStatus.SOLVED or not p.timer_running:
            return
        p.timer_elapsed += dt
        limit = float(p.config.get("time_limit", 10.0))
        if p.timer_elapsed > limit:
            p.timer_running = False
            p.timer_elapsed = 0.0
            return
        target_id = p.config.get("goal_object_id", "")
        target_key = p.config.get("goal_state_key", "active")
        target_val = p.config.get("goal_state_value", True)
        obj = world.objects.get(target_id)
        if obj is not None and obj.current_state.get(target_key) == target_val:
            p.timer_running = False
            self._mark_solved(p, world)

    def _eval_multi_loop(self, p: PuzzleState, world: WorldState) -> None:
        cond = p.config.get("conditions", {})
        min_loop = int(cond.get("min_loop", 1))
        if world.loop_number < min_loop:
            if not p.persistent or p.status != PuzzleStatus.SOLVED:
                p.status = PuzzleStatus.UNSOLVED
            return

        req_obj = cond.get("required_object_state")
        if req_obj:
            obj = world.objects.get(req_obj["object_id"])
            if obj is None or obj.current_state.get(req_obj["key"]) != req_obj["value"]:
                p.status = PuzzleStatus.UNSOLVED
                return

        for req_pid in cond.get("required_puzzles_solved", []):
            req_state = self.puzzles.get(req_pid)
            if req_state is None or req_state.status != PuzzleStatus.SOLVED:
                p.status = PuzzleStatus.UNSOLVED
                return

        if p.status != PuzzleStatus.SOLVED:
            self._mark_solved(p, world)

    def _mark_solved(self, p: PuzzleState, world: WorldState) -> None:
        p.status = PuzzleStatus.SOLVED
        p.completion_loop = world.loop_number
        flag = p.config.get("unlock_flag")
        if flag:
            world.progress_flags[flag] = True
        if self.event_bus is not None:
            self.event_bus.emit(
                "puzzle_solved",
                puzzle_id=p.puzzle_id,
                title=p.title,
                puzzle_type=p.puzzle_type,
                loop_number=world.loop_number,
                unlock_clue_id=p.config.get("unlock_clue_id"),
                unlock_flag=flag,
            )

    def export_progress(self) -> list[dict[str, Any]]:
        """Serialize puzzle progress rows for SQLite."""
        return [
            {
                "puzzle_id": pid,
                "status": p.status.value,
                "completion_loop": p.completion_loop,
            }
            for pid, p in self.puzzles.items()
        ]

    def apply_progress(self, rows: list[dict[str, Any]], world: WorldState) -> None:
        """Restore saved puzzle progress rows."""
        for row in rows:
            pid = row["puzzle_id"]
            if pid not in self.puzzles:
                continue
            p = self.puzzles[pid]
            status = PuzzleStatus(row["status"])
            p.status = status
            p.completion_loop = row.get("completion_loop")
            if status == PuzzleStatus.SOLVED and p.config.get("unlock_flag"):
                world.progress_flags[p.config["unlock_flag"]] = True
