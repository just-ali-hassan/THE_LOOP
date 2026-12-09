"""Room tracking and deterministic Dynamic Reality rule evaluation."""

from __future__ import annotations

from typing import Any

from world.world_state import RoomDef, WorldState


class RoomManager:
    """Queries room context and applies deterministic dynamic reality rules."""

    def get_room_at(self, world: WorldState, x: float, y: float) -> RoomDef | None:
        """Return the RoomDef containing (x, y), or None if in a wall/threshold."""
        for room in world.rooms.values():
            if room.contains(x, y):
                return room
        return None

    def get_ambient_light(self, world: WorldState, x: float, y: float, default: float) -> float:
        """Return room ambient light at position or default."""
        room = self.get_room_at(world, x, y)
        return room.ambient_light if room is not None else default

    def apply_dynamic_reality(
        self,
        world: WorldState,
        solved_puzzles: set[str],
    ) -> list[str]:
        """Deterministically evaluate chapter dynamic rules against current state.

        Returns a list of rule_ids that applied.
        """
        applied: list[str] = []
        for rule in world.dynamic_rules:
            if not self._matches_condition(world, rule.get("condition", {}), solved_puzzles):
                continue

            changes: dict[str, Any] = rule.get("apply", {})
            rule_applied = False

            for tile_op in changes.get("set_tiles", []):
                gx, gy, tile_val = int(tile_op["x"]), int(tile_op["y"]), int(tile_op["tile"])
                h, w = world.grid.shape
                if 0 <= gy < h and 0 <= gx < w:
                    world.grid[gy, gx] = tile_val
                    rule_applied = True

            target_id = rule.get("target_object_id")
            if target_id and target_id in world.objects:
                obj = world.objects[target_id]
                if "inspect_text" in changes:
                    obj.inspect_text = str(changes["inspect_text"])
                if "sprite" in changes:
                    obj.current_state["sprite"] = str(changes["sprite"])
                for key, val in changes.items():
                    if key not in ("inspect_text", "set_tiles"):
                        obj.current_state[key] = val
                rule_applied = True

            if rule_applied:
                applied.append(str(rule.get("rule_id", target_id or "grid_rule")))
        return applied

    @staticmethod
    def _matches_condition(
        world: WorldState,
        condition: dict[str, Any],
        solved_puzzles: set[str],
    ) -> bool:
        if "min_loop" in condition and world.loop_number < int(condition["min_loop"]):
            return False
        if "puzzle_solved" in condition and condition["puzzle_solved"] not in solved_puzzles:
            return False
        if "flag" in condition and not world.progress_flags.get(condition["flag"]):
            return False
        req_obj = condition.get("required_object_state")
        if req_obj:
            obj = world.objects.get(req_obj["object_id"])
            if obj is None or obj.current_state.get(req_obj["key"]) != req_obj["value"]:
                return False
        return True
