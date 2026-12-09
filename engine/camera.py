"""First-person camera state and perspective plane projection vectors."""

from __future__ import annotations

import math

import config


class Camera:
    """Represents camera position, facing angle, FOV plane, and view bob."""

    def __init__(
        self,
        x: float = 2.5,
        y: float = 3.5,
        angle: float = 0.0,
        fov_deg: float = config.DEFAULT_FOV_DEG,
    ) -> None:
        self.x = x
        self.y = y
        self.angle = angle % math.tau
        self.fov_deg = fov_deg
        self.bob_offset: float = 0.0

        self.dir_x: float = 1.0
        self.dir_y: float = 0.0
        self.plane_x: float = 0.0
        self.plane_y: float = 0.66
        self.sync_vectors()

    def set_fov(self, fov_deg: float) -> None:
        """Update horizontal field of view in degrees and recompute camera plane."""
        self.fov_deg = max(45.0, min(110.0, fov_deg))
        self.sync_vectors()

    def sync_from_player(self, x: float, y: float, angle: float, bob_phase: float, is_moving: bool) -> None:
        """Sync camera pose with player controller."""
        self.x = x
        self.y = y
        self.angle = angle % math.tau
        self.bob_offset = math.sin(bob_phase) * 5.0 if is_moving else self.bob_offset * 0.8
        self.sync_vectors()

    def sync_vectors(self) -> None:
        """Recompute forward direction and perpendicular camera plane vectors."""
        self.dir_x = math.cos(self.angle)
        self.dir_y = math.sin(self.angle)
        half_fov_tan = math.tan(math.radians(self.fov_deg) * 0.5)
        # Camera plane perpendicular to (dir_x, dir_y): (-dir_y, dir_x)
        self.plane_x = -self.dir_y * half_fov_tan
        self.plane_y = self.dir_x * half_fov_tan
