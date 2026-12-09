"""NumPy-accelerated 2.5D DDA raycasting decoupled from rendering and game state."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import config
from engine.camera import Camera


@dataclass
class RaycastResult:
    """Vectorized per-column raycast output."""

    perp_dist: np.ndarray     # float32[num_rays]
    wall_id: np.ndarray       # int32[num_rays]
    side: np.ndarray          # int8[num_rays] (0 = X wall, 1 = Y wall)
    tex_u: np.ndarray         # float32[num_rays] in [0, 1)
    ray_alignment: np.ndarray # float32[num_rays] cosine with camera forward
    hit_x: np.ndarray         # int32[num_rays]
    hit_y: np.ndarray         # int32[num_rays]


class Raycaster:
    """Performs vectorized DDA raycasting across a 2D integer grid map."""

    def __init__(self, num_rays: int) -> None:
        self.num_rays = num_rays
        self._cam_x = np.linspace(-1.0, 1.0, num_rays, dtype=np.float32)

    def resize(self, num_rays: int) -> None:
        """Reallocate column coordinate vector when resolution changes."""
        if num_rays != self.num_rays:
            self.num_rays = num_rays
            self._cam_x = np.linspace(-1.0, 1.0, num_rays, dtype=np.float32)

    def cast_rays(
        self,
        camera: Camera,
        grid: np.ndarray,
        max_steps: int = 64,
    ) -> RaycastResult:
        """Cast num_rays simultaneously using vectorized DDA."""
        h, w = grid.shape
        n = self.num_rays

        ray_dir_x = camera.dir_x + camera.plane_x * self._cam_x
        ray_dir_y = camera.dir_y + camera.plane_y * self._cam_x

        ray_len = np.hypot(ray_dir_x, ray_dir_y)
        ray_alignment = (
            (ray_dir_x * camera.dir_x + ray_dir_y * camera.dir_y) / np.maximum(ray_len, 1e-6)
        ).astype(np.float32)

        delta_dist_x = np.where(np.abs(ray_dir_x) < 1e-8, 1e30, np.abs(1.0 / ray_dir_x))
        delta_dist_y = np.where(np.abs(ray_dir_y) < 1e-8, 1e30, np.abs(1.0 / ray_dir_y))

        start_gx = int(camera.x)
        start_gy = int(camera.y)
        map_x = np.full(n, start_gx, dtype=np.int32)
        map_y = np.full(n, start_gy, dtype=np.int32)

        step_x = np.where(ray_dir_x < 0, -1, 1).astype(np.int32)
        step_y = np.where(ray_dir_y < 0, -1, 1).astype(np.int32)

        side_dist_x = np.where(
            ray_dir_x < 0,
            (camera.x - map_x) * delta_dist_x,
            (map_x + 1.0 - camera.x) * delta_dist_x,
        ).astype(np.float64)
        side_dist_y = np.where(
            ray_dir_y < 0,
            (camera.y - map_y) * delta_dist_y,
            (map_y + 1.0 - camera.y) * delta_dist_y,
        ).astype(np.float64)

        hit = np.zeros(n, dtype=bool)
        side = np.zeros(n, dtype=np.int8)
        wall_id = np.ones(n, dtype=np.int32)

        for _ in range(max_steps):
            if np.all(hit):
                break
            active = ~hit
            step_x_mask = active & (side_dist_x < side_dist_y)
            step_y_mask = active & (~step_x_mask)

            side_dist_x[step_x_mask] += delta_dist_x[step_x_mask]
            map_x[step_x_mask] += step_x[step_x_mask]
            side[step_x_mask] = 0

            side_dist_y[step_y_mask] += delta_dist_y[step_y_mask]
            map_y[step_y_mask] += step_y[step_y_mask]
            side[step_y_mask] = 1

            oob = active & ((map_x < 0) | (map_x >= w) | (map_y < 0) | (map_y >= h))
            if np.any(oob):
                hit[oob] = True
                wall_id[oob] = 1

            in_bounds = active & (~oob)
            if np.any(in_bounds):
                ib_idx = np.flatnonzero(in_bounds)
                cells = grid[map_y[ib_idx], map_x[ib_idx]]
                solid_local = cells > 0
                if np.any(solid_local):
                    hit_idx = ib_idx[solid_local]
                    hit[hit_idx] = True
                    wall_id[hit_idx] = cells[solid_local]

        perp_dist = np.where(
            side == 0,
            side_dist_x - delta_dist_x,
            side_dist_y - delta_dist_y,
        )
        perp_dist = np.clip(perp_dist, 0.05, config.MAX_RAY_DISTANCE).astype(np.float32)

        wall_x = np.where(
            side == 0,
            camera.y + perp_dist * ray_dir_y,
            camera.x + perp_dist * ray_dir_x,
        )
        tex_u = (wall_x - np.floor(wall_x)).astype(np.float32)

        # Flip texture U orientation for consistent left-to-right reading
        flip_mask = ((side == 0) & (ray_dir_x > 0)) | ((side == 1) & (ray_dir_y < 0))
        tex_u = np.where(flip_mask, 1.0 - tex_u, tex_u)
        tex_u = np.clip(tex_u, 0.0, 0.9999).astype(np.float32)

        return RaycastResult(
            perp_dist=perp_dist,
            wall_id=wall_id,
            side=side,
            tex_u=tex_u,
            ray_alignment=ray_alignment,
            hit_x=map_x,
            hit_y=map_y,
        )
