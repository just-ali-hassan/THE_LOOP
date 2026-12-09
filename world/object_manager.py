"""Object management, door animation/collision sync, and persistence snapshots."""

from __future__ import annotations

import copy
import math
from typing import Any

import config
from world.world_state import GameObject, PersistencePolicy, WorldState


class ObjectManager:
    """Manages object state transitions, doors, and spatial targeting."""

    def get_object(self, world: WorldState, object_id: str) -> GameObject | None:
        """Return object by stable unique object_id."""
        return world.objects.get(object_id)

    def reset_transient_objects(self, world: WorldState) -> None:
        """Restore baseline grid and reset TRANSIENT objects only."""
        world.grid[:] = world.base_grid
        for obj in world.objects.values():
            if obj.persistence == PersistencePolicy.TRANSIENT:
                obj.reset_to_initial()

    def export_persistent_states(self, world: WorldState) -> dict[str, dict[str, Any]]:
        """Serialize all PERSISTENT and PROGRESS objects' states by object_id."""
        saved: dict[str, dict[str, Any]] = {}
        for obj_id, obj in world.objects.items():
            if obj.persistence in (PersistencePolicy.PERSISTENT, PersistencePolicy.PROGRESS):
                saved[obj_id] = {
                    "room_id": obj.room_id,
                    "state": copy.deepcopy(obj.current_state),
                }
        return saved

    def apply_persistent_states(
        self,
        world: WorldState,
        saved_states: dict[str, dict[str, Any]],
    ) -> None:
        """Reapply saved persistent/progress states onto matching object IDs."""
        for obj_id, data in saved_states.items():
            obj = world.objects.get(obj_id)
            if obj is not None and obj.persistence in (
                PersistencePolicy.PERSISTENT,
                PersistencePolicy.PROGRESS,
            ):
                state_dict = data.get("state", data)
                if isinstance(state_dict, dict):
                    obj.current_state = copy.deepcopy(state_dict)

    def update_doors(self, world: WorldState, dt: float) -> None:
        """Smoothly animate doors and update grid cell passability."""
        speed = 2.6
        for obj in world.objects.values():
            if obj.object_type != "door":
                continue
            target = 1.0 if obj.current_state.get("open", False) else 0.0
            progress = float(obj.current_state.get("open_progress", 0.0))
            if progress < target:
                progress = min(target, progress + speed * dt)
            elif progress > target:
                progress = max(target, progress - speed * dt)
            obj.current_state["open_progress"] = progress

            gx = int(obj.extra.get("grid_x", int(obj.x)))
            gy = int(obj.extra.get("grid_y", int(obj.y)))
            if 0 <= gy < world.grid.shape[0] and 0 <= gx < world.grid.shape[1]:
                if progress >= 0.72:
                    world.grid[gy, gx] = 0
                else:
                    # Show locked door texture (6) if locked else standard door (5)
                    world.grid[gy, gx] = 6 if obj.current_state.get("locked", False) else 5

    def find_target_object(
        self,
        world: WorldState,
        px: float,
        py: float,
        angle: float,
        max_distance: float = config.INTERACT_DISTANCE,
        cos_threshold: float = config.INTERACT_COS_THRESHOLD,
    ) -> GameObject | None:
        """Find the best interactable object in front of the player within range."""
        look_dx = math.cos(angle)
        look_dy = math.sin(angle)
        best_obj: GameObject | None = None
        best_score = float("inf")

        for obj in world.objects.values():
            if obj.object_type == "pickup" and obj.current_state.get("collected", False):
                continue
            dx = obj.x - px
            dy = obj.y - py
            dist = math.hypot(dx, dy)
            if dist < 0.05 or dist > max_distance:
                continue
            dot = (dx / dist) * look_dx + (dy / dist) * look_dy
            if dot < cos_threshold:
                continue
            # Ensure no solid wall blocks line-of-sight between player and object
            if self._has_wall_between(world, px, py, obj.x, obj.y, obj):
                continue
            score = dist - (dot - cos_threshold) * 1.2
            if score < best_score:
                best_score = score
                best_obj = obj
        return best_obj

    @staticmethod
    def _has_wall_between(
        world: WorldState,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        target_obj: GameObject,
    ) -> bool:
        steps = max(4, int(math.hypot(x1 - x0, y1 - y0) * 8))
        target_gx = int(target_obj.extra.get("grid_x", -1))
        target_gy = int(target_obj.extra.get("grid_y", -1))
        h, w = world.grid.shape
        for i in range(1, steps):
            t = i / steps
            gx = int(x0 + (x1 - x0) * t)
            gy = int(y0 + (y1 - y0) * t)
            if gx == target_gx and gy == target_gy:
                continue
            if 0 <= gy < h and 0 <= gx < w and world.grid[gy, gx] > 0:
                return True
        return False
