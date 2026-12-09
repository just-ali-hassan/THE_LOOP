"""Vectorized distance shading, directional flashlight, and atmospheric fog calculations."""

from __future__ import annotations

import numpy as np

import config


def compute_column_lighting(
    perp_dist: np.ndarray,
    side: np.ndarray,
    ray_alignment: np.ndarray,
    ambient: float,
    flashlight_on: bool,
    effects_enabled: bool,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute per-column light multipliers and fog blend weights.

    Returns:
        light: float32 array shape (N,) in [0.08, 1.15]
        fog_factor: float32 array shape (N,) in [0.0, 1.0] where 1.0 = full fog
    """
    # Base distance falloff + directional side contrast (Y-facing walls slightly darker)
    dist_atten = 1.0 / (1.0 + 0.11 * perp_dist + 0.025 * perp_dist * perp_dist)
    side_shade = np.where(side == 1, 0.80, 1.0).astype(np.float32)

    light = np.maximum(ambient, dist_atten * 0.92) * side_shade

    if flashlight_on:
        cone = np.clip(
            (ray_alignment - config.FLASHLIGHT_CONE_COS) / (1.0 - config.FLASHLIGHT_CONE_COS),
            0.0,
            1.0,
        )
        range_falloff = np.clip(1.0 - (perp_dist / config.FLASHLIGHT_RANGE), 0.0, 1.0)
        light = light + (cone * cone) * range_falloff * config.FLASHLIGHT_INTENSITY

    light = np.clip(light, 0.08, 1.25).astype(np.float32)

    if effects_enabled:
        fog_span = max(0.5, config.FOG_END_DISTANCE - config.FOG_START_DISTANCE)
        fog_factor = np.clip((perp_dist - config.FOG_START_DISTANCE) / fog_span, 0.0, 0.92)
    else:
        fog_factor = np.zeros_like(perp_dist, dtype=np.float32)

    return light, fog_factor.astype(np.float32)


def compute_point_lighting(
    dist: float,
    alignment: float,
    ambient: float,
    flashlight_on: bool,
    effects_enabled: bool,
) -> tuple[float, float]:
    """Scalar version of lighting & fog for billboard sprites."""
    atten = 1.0 / (1.0 + 0.11 * dist + 0.025 * dist * dist)
    light = max(ambient, atten * 0.95)
    if flashlight_on and alignment > config.FLASHLIGHT_CONE_COS:
        cone = (alignment - config.FLASHLIGHT_CONE_COS) / (1.0 - config.FLASHLIGHT_CONE_COS)
        falloff = max(0.0, 1.0 - dist / config.FLASHLIGHT_RANGE)
        light += (cone * cone) * falloff * config.FLASHLIGHT_INTENSITY
    light = min(1.25, max(0.12, light))

    if effects_enabled:
        fog_span = max(0.5, config.FOG_END_DISTANCE - config.FOG_START_DISTANCE)
        fog = min(0.90, max(0.0, (dist - config.FOG_START_DISTANCE) / fog_span))
    else:
        fog = 0.0
    return light, fog
