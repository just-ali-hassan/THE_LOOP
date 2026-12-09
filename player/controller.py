"""Player movement, mouse look, flashlight, and collision integration."""

from __future__ import annotations

import math

import config
from engine.collision import resolve_circle_grid_collision
from world.world_state import WorldState


class PlayerController:
    """First-person player controller with clamped delta-time movement."""

    def __init__(
        self,
        x: float = 2.5,
        y: float = 3.5,
        angle: float = 0.0,
        radius: float = config.PLAYER_RADIUS,
    ) -> None:
        self.x = x
        self.y = y
        self.angle = angle % math.tau
        self.radius = radius
        self.flashlight_on: bool = True
        self.bob_phase: float = 0.0
        self.footstep_cooldown: float = 0.0
        self.is_moving: bool = False

    def set_pose(self, x: float, y: float, angle: float) -> None:
        """Teleport/reposition player cleanly."""
        self.x = x
        self.y = y
        self.angle = angle % math.tau

    def apply_mouse_look(self, dx: float, sensitivity: float) -> None:
        """Rotate player camera angle by horizontal mouse delta (unbounded 360 deg)."""
        self.angle = (self.angle + dx * sensitivity) % math.tau

    def toggle_flashlight(self) -> bool:
        """Toggle flashlight and return new state."""
        self.flashlight_on = not self.flashlight_on
        return self.flashlight_on

    def update(
        self,
        dt: float,
        forward_input: float,
        strafe_input: float,
        turn_input: float,
        world: WorldState,
    ) -> bool:
        """Move and collide player in 2D grid space. Returns True if a footstep sound should play."""
        if turn_input != 0.0:
            self.angle = (self.angle + turn_input * config.KEY_TURN_SPEED * dt) % math.tau

        vx = 0.0
        vy = 0.0
        cos_a = math.cos(self.angle)
        sin_a = math.sin(self.angle)

        if forward_input != 0.0:
            vx += cos_a * forward_input * config.PLAYER_MOVE_SPEED
            vy += sin_a * forward_input * config.PLAYER_MOVE_SPEED

        if strafe_input != 0.0:
            # Right vector is (-sin_a, cos_a)
            vx += -sin_a * strafe_input * config.PLAYER_STRAFE_SPEED
            vy += cos_a * strafe_input * config.PLAYER_STRAFE_SPEED

        # Normalize diagonal speed so strafe+forward isn't faster than move speed
        speed = math.hypot(vx, vy)
        max_spd = config.PLAYER_MOVE_SPEED
        if speed > max_spd:
            scale = max_spd / speed
            vx *= scale
            vy *= scale

        self.is_moving = speed > 0.05
        if self.is_moving:
            target_x = self.x + vx * dt
            target_y = self.y + vy * dt
            self.x, self.y = resolve_circle_grid_collision(
                world.grid, self.x, self.y, target_x, target_y, self.radius
            )
            self.bob_phase += dt * 8.5
            self.footstep_cooldown -= dt
            if self.footstep_cooldown <= 0.0:
                self.footstep_cooldown = 0.44
                return True
        else:
            self.footstep_cooldown = 0.08
        return False
