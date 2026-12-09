"""2D circle-vs-grid collision resolution preventing corner and doorway snags."""

from __future__ import annotations

import math
import numpy as np


def is_solid_cell(grid: np.ndarray, gx: int, gy: int) -> bool:
    """Return True if grid coordinate (gx, gy) is out of bounds or solid."""
    h, w = grid.shape
    if gx < 0 or gy < 0 or gx >= w or gy >= h:
        return True
    return int(grid[gy, gx]) > 0


def _collides_circle(grid: np.ndarray, cx: float, cy: float, radius: float) -> bool:
    min_gx = int(math.floor(cx - radius))
    max_gx = int(math.floor(cx + radius))
    min_gy = int(math.floor(cy - radius))
    max_gy = int(math.floor(cy + radius))
    r2 = radius * radius

    for gy in range(min_gy, max_gy + 1):
        for gx in range(min_gx, max_gx + 1):
            if not is_solid_cell(grid, gx, gy):
                continue
            nearest_x = max(float(gx), min(cx, float(gx + 1)))
            nearest_y = max(float(gy), min(cy, float(gy + 1)))
            dx = cx - nearest_x
            dy = cy - nearest_y
            if dx * dx + dy * dy < r2:
                return True
    return False


def _push_out_corners(grid: np.ndarray, cx: float, cy: float, radius: float) -> tuple[float, float]:
    min_gx = int(math.floor(cx - radius)) - 1
    max_gx = int(math.floor(cx + radius)) + 1
    min_gy = int(math.floor(cy - radius)) - 1
    max_gy = int(math.floor(cy + radius)) + 1

    for gy in range(min_gy, max_gy + 1):
        for gx in range(min_gx, max_gx + 1):
            if not is_solid_cell(grid, gx, gy):
                continue
            nearest_x = max(float(gx), min(cx, float(gx + 1)))
            nearest_y = max(float(gy), min(cy, float(gy + 1)))
            dx = cx - nearest_x
            dy = cy - nearest_y
            dist_sq = dx * dx + dy * dy
            if 1e-10 < dist_sq < radius * radius:
                dist = math.sqrt(dist_sq)
                overlap = radius - dist
                cx += (dx / dist) * overlap
                cy += (dy / dist) * overlap
    return cx, cy


def resolve_circle_grid_collision(
    grid: np.ndarray,
    x: float,
    y: float,
    target_x: float,
    target_y: float,
    radius: float,
) -> tuple[float, float]:
    """Slide a circular collider smoothly against solid grid cells."""
    # Subdivide large steps to prevent tunneling on frame spikes
    dx = target_x - x
    dy = target_y - y
    total_dist = math.hypot(dx, dy)
    steps = max(1, int(math.ceil(total_dist / max(0.05, radius * 0.4))))

    cur_x, cur_y = x, y
    step_dx = dx / steps
    step_dy = dy / steps

    for _ in range(steps):
        cand_x = cur_x + step_dx
        if not _collides_circle(grid, cand_x, cur_y, radius):
            cur_x = cand_x

        cand_y = cur_y + step_dy
        if not _collides_circle(grid, cur_x, cand_y, radius):
            cur_y = cand_y

        cur_x, cur_y = _push_out_corners(grid, cur_x, cur_y, radius)

    return cur_x, cur_y
