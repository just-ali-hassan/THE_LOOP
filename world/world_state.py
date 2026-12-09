"""World state definitions and persistence policies for THE LOOP."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np


class PersistencePolicy(str, Enum):
    """Explicit persistence rules for world objects and state (Section 4.1)."""

    TRANSIENT = "transient"
    PERSISTENT = "persistent"
    PROGRESS = "progress"

    @classmethod
    def from_str(cls, value: str) -> "PersistencePolicy":
        try:
            return cls(value.lower())
        except ValueError as exc:
            raise ValueError(f"Unknown persistence policy: {value!r}") from exc


@dataclass
class GameObject:
    """Data-driven interactive or scenic object with explicit persistence policy."""

    object_id: str
    room_id: str
    object_type: str
    display_name: str
    x: float
    y: float
    persistence: PersistencePolicy
    initial_state: dict[str, Any] = field(default_factory=dict)
    current_state: dict[str, Any] = field(default_factory=dict)
    ghost_interactable: bool = False
    sprite: str = ""
    inspect_text: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def reset_to_initial(self) -> None:
        """Restore current_state from initial_state."""
        self.current_state = copy.deepcopy(self.initial_state)

    def active_sprite(self) -> str:
        """Return the sprite filename corresponding to the object's current state."""
        if self.object_type == "switch":
            if self.current_state.get("active", False) and self.extra.get("sprite_on"):
                return str(self.extra["sprite_on"])
        elif self.object_type == "memory_anchor":
            if self.current_state.get("attuned", False) and self.extra.get("sprite_attuned"):
                return str(self.extra["sprite_attuned"])
        elif self.object_type == "pressure_plate":
            is_active = self.current_state.get("pressed", False) or self.current_state.get(
                "pressed_by_ghost", False
            )
            if is_active and self.extra.get("sprite_active"):
                return str(self.extra["sprite_active"])
        elif self.object_type == "exit_conduit":
            if self.current_state.get("stabilized", False) and self.extra.get("sprite_open"):
                return str(self.extra["sprite_open"])
        elif self.object_type == "placement_pedestal":
            if self.current_state.get("placed_item_id") and self.extra.get("sprite_filled"):
                return str(self.extra["sprite_filled"])
        elif self.object_type == "inspectable":
            if self.current_state.get("sprite"):
                return str(self.current_state["sprite"])
        return self.sprite

    def is_visible_sprite(self) -> bool:
        """Return whether this object should be rendered as a billboard sprite."""
        if self.object_type == "door":
            return False
        if self.object_type == "pickup" and self.current_state.get("collected", False):
            return False
        return bool(self.active_sprite())


@dataclass
class RoomDef:
    """Room metadata and spatial bounding box."""

    room_id: str
    name: str
    description: str
    x1: int
    y1: int
    x2: int
    y2: int
    ambient_light: float = 0.34

    def contains(self, x: float, y: float) -> bool:
        """Return True if world coordinate (x, y) lies inside this room's bounds."""
        return self.x1 <= x < (self.x2 + 1) and self.y1 <= y < (self.y2 + 1)


@dataclass
class WorldState:
    """Central mutable world snapshot for the active chapter and loop."""

    chapter_id: str
    map_id: str
    grid: np.ndarray
    base_grid: np.ndarray
    texture_map: dict[int, str]
    rooms: dict[str, RoomDef]
    objects: dict[str, GameObject]
    dynamic_rules: list[dict[str, Any]] = field(default_factory=list)
    loop_number: int = 1
    elapsed_loop_time: float = 0.0
    progress_flags: dict[str, Any] = field(default_factory=dict)
    chapter_completed: bool = False

    def copy_baseline_objects(self) -> dict[str, GameObject]:
        """Return a deep copy of objects reset to initial_state."""
        cloned: dict[str, GameObject] = {}
        for obj_id, obj in self.objects.items():
            c = copy.deepcopy(obj)
            c.reset_to_initial()
            cloned[obj_id] = c
        return cloned
