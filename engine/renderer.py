"""2.5D textured wall, depth-sorted sprite, ghost, fog, and vignette renderer."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pygame
from PIL import Image

import config
from engine.camera import Camera
from engine.lighting import compute_column_lighting, compute_point_lighting
from engine.raycasting import RaycastResult, Raycaster
from systems.ghost_system import GhostPose
from systems.loop_manager import ResetTransitionState
from world.world_state import WorldState

logger = logging.getLogger("the_loop.renderer")


@dataclass
class _SpriteRenderItem:
    dist_sq: float
    dist: float
    screen_x: int
    size_px: int
    surface: pygame.Surface
    light: float
    fog: float
    is_ghost: bool = False


class Renderer:
    """Renders the 2.5D world using NumPy wall buffers and depth-sorted Pygame sprites."""

    def __init__(
        self,
        screen_width: int = config.SCREEN_WIDTH,
        screen_height: int = config.SCREEN_HEIGHT,
        render_scale: float = config.RAY_RESOLUTION_SCALE,
    ) -> None:
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.render_scale = render_scale
        self.render_w = max(config.MIN_RENDER_WIDTH, int(screen_width * render_scale))
        self.render_h = max(360, int(screen_height * render_scale))

        self.raycaster = Raycaster(self.render_w)
        self.effects_enabled: bool = True

        self._tex_size = config.WALL_TEXTURE_SIZE
        self._wall_atlas: np.ndarray | None = None
        self._sprite_cache: dict[str, pygame.Surface] = {}
        self._vignette_surface: pygame.Surface | None = None

        self._init_buffers()

    def _init_buffers(self) -> None:
        rw, rh = self.render_w, self.render_h
        self._render_surface = pygame.Surface((rw, rh))
        self._frame_buf = np.zeros((rw, rh, 3), dtype=np.uint8)
        self._y_grid = np.arange(rh, dtype=np.float32)[None, :]  # (1, rh)

        # Precompute ceiling & floor vertical gradients (rw, rh, 3)
        half_h = rh // 2
        ceil_t = np.linspace(0.0, 1.0, half_h, dtype=np.float32)[:, None]
        c_top = np.array(config.COLOR_CEILING_TOP, dtype=np.float32)
        c_hor = np.array(config.COLOR_CEILING_HORIZON, dtype=np.float32)
        ceil_row = (c_top * (1.0 - ceil_t) + c_hor * ceil_t).astype(np.uint8)
        self._ceil_bg = np.broadcast_to(ceil_row[None, :, :], (rw, half_h, 3)).copy()

        floor_h = rh - half_h
        fl_t = np.linspace(0.0, 1.0, floor_h, dtype=np.float32)[:, None]
        f_hor = np.array(config.COLOR_FLOOR_HORIZON, dtype=np.float32)
        f_bot = np.array(config.COLOR_FLOOR_BOTTOM, dtype=np.float32)
        floor_row = (f_hor * (1.0 - fl_t) + f_bot * fl_t).astype(np.uint8)
        self._floor_bg = np.broadcast_to(floor_row[None, :, :], (rw, floor_h, 3)).copy()

        self._fog_color = np.array(config.COLOR_FOG, dtype=np.float32)

    def resize(self, screen_width: int, screen_height: int, render_scale: float | None = None) -> None:
        """Update render resolution cleanly."""
        if render_scale is not None:
            self.render_scale = render_scale
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.render_w = max(config.MIN_RENDER_WIDTH, int(screen_width * self.render_scale))
        self.render_h = max(360, int(screen_height * self.render_scale))
        self.raycaster.resize(self.render_w)
        self._vignette_surface = None
        self._init_buffers()

    def load_textures(self, texture_map: dict[int, str]) -> None:
        """Load wall textures into a contiguous NumPy atlas indexed by wall_id."""
        max_id = max(texture_map.keys(), default=1)
        s = self._tex_size
        atlas = np.full((max_id + 1, s, s, 3), (60, 76, 92), dtype=np.uint8)

        for wall_id, filename in texture_map.items():
            path = config.TEXTURES_DIR / filename
            if not path.exists():
                logger.warning("Missing wall texture %s; using procedural fallback.", path)
                continue
            try:
                with Image.open(path) as img:
                    rgb = img.convert("RGB").resize((s, s), Image.Resampling.BILINEAR)
                    # Transpose to (x, y, 3) to match Pygame surfarray orientation
                    arr = np.asarray(rgb, dtype=np.uint8).transpose(1, 0, 2)
                    atlas[wall_id] = arr
            except Exception as exc:
                logger.warning("Failed loading wall texture %s: %s", path, exc)

        self._wall_atlas = atlas

    def _get_sprite_surface(self, filename: str) -> pygame.Surface | None:
        if not filename:
            return None
        if filename in self._sprite_cache:
            return self._sprite_cache[filename]

        path = config.SPRITES_DIR / filename
        if not path.exists():
            logger.warning("Missing sprite asset %s; creating fallback marker.", path)
            fallback = pygame.Surface((64, 64), pygame.SRCALPHA)
            pygame.draw.circle(fallback, config.COLOR_COOL_LIGHT, (32, 32), 20, 3)
            self._sprite_cache[filename] = fallback
            return fallback

        surf = pygame.image.load(str(path)).convert_alpha()
        self._sprite_cache[filename] = surf
        return surf

    def _get_vignette(self) -> pygame.Surface:
        if self._vignette_surface is not None:
            return self._vignette_surface
        w, h = self.screen_width, self.screen_height
        xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[:, None]
        ys = np.linspace(-1.0, 1.0, h, dtype=np.float32)[None, :]
        r = np.sqrt(xs * xs + ys * ys)
        alpha = np.clip((r - 0.55) * 140.0, 0.0, 145.0).astype(np.uint8)

        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        rgba = pygame.surfarray.pixels_alpha(surf)
        rgba[:] = alpha
        del rgba
        surf.fill((8, 12, 18), special_flags=pygame.BLEND_RGB_MIN)
        self._vignette_surface = surf
        return surf

    def render_scene(
        self,
        target_surface: pygame.Surface,
        camera: Camera,
        world: WorldState,
        ambient: float,
        flashlight_on: bool,
        ghost_pose: GhostPose,
        transition: ResetTransitionState,
    ) -> None:
        """Render walls, doors, sprites, ghost, fog, and reset transition onto target_surface."""
        if self._wall_atlas is None:
            self.load_textures(world.texture_map)

        ray_res = self.raycaster.cast_rays(camera, world.grid)
        self._draw_walls(ray_res, world, camera.bob_offset, ambient, flashlight_on)

        pygame.surfarray.blit_array(self._render_surface, self._frame_buf)
        self._draw_sprites(ray_res, camera, world, ambient, flashlight_on, ghost_pose)

        if self.render_w != self.screen_width or self.render_h != self.screen_height:
            pygame.transform.smoothscale(
                self._render_surface, (self.screen_width, self.screen_height), target_surface
            )
        else:
            target_surface.blit(self._render_surface, (0, 0))

        if self.effects_enabled:
            target_surface.blit(self._get_vignette(), (0, 0))

        if transition.active:
            self._draw_reset_transition(target_surface, transition)

    def _draw_walls(
        self,
        ray_res: RaycastResult,
        world: WorldState,
        bob_offset: float,
        ambient: float,
        flashlight_on: bool,
    ) -> None:
        rw, rh = self.render_w, self.render_h
        half_h = rh // 2

        # Copy precomputed ceiling & floor gradients
        self._frame_buf[:, :half_h] = self._ceil_bg
        self._frame_buf[:, half_h:] = self._floor_bg

        assert self._wall_atlas is not None
        atlas = self._wall_atlas
        max_wid = atlas.shape[0] - 1
        wall_ids = np.clip(ray_res.wall_id, 0, max_wid)

        # Slide door texture U coordinate as door opens
        tex_u = ray_res.tex_u
        door_mask = (wall_ids == 5) | (wall_ids == 6)
        if np.any(door_mask):
            tex_u = tex_u.copy()
            for obj in world.objects.values():
                if obj.object_type != "door":
                    continue
                prog = float(obj.current_state.get("open_progress", 0.0))
                if prog <= 0.01:
                    continue
                gx = int(obj.extra.get("grid_x", int(obj.x)))
                gy = int(obj.extra.get("grid_y", int(obj.y)))
                dm = door_mask & (ray_res.hit_x == gx) & (ray_res.hit_y == gy)
                if np.any(dm):
                    tex_u[dm] = np.mod(tex_u[dm] + prog * 0.85, 1.0)

        light, fog_factor = compute_column_lighting(
            ray_res.perp_dist,
            ray_res.side,
            ray_res.ray_alignment,
            ambient,
            flashlight_on,
            self.effects_enabled,
        )

        # Compute column height and vertical texture coordinates vectorized
        line_h = (rh / np.maximum(ray_res.perp_dist, 0.05)).astype(np.float32)
        center_y = half_h + bob_offset * (rh / 720.0)
        y_start = center_y - line_h * 0.5
        y_end = center_y + line_h * 0.5

        mask = (self._y_grid >= y_start[:, None]) & (self._y_grid < y_end[:, None])
        rx, ry = np.nonzero(mask)
        if rx.size == 0:
            return

        inv_line_h = np.float32(self._tex_size) / np.maximum(line_h, np.float32(1.0))
        tex_v = np.clip(((ry - y_start[rx]) * inv_line_h[rx]).astype(np.int32), 0, self._tex_size - 1)
        tex_u_px = np.clip((tex_u * self._tex_size).astype(np.int32), 0, self._tex_size - 1)

        sampled = atlas[wall_ids[rx], tex_u_px[rx], tex_v].astype(np.uint16)

        # Combine per-column lighting and fog into fixed-point column multipliers
        if self.effects_enabled:
            l_eff = light * (1.0 - fog_factor)
            fog_add = np.rint(self._fog_color[None, :] * fog_factor[:, None]).astype(np.uint16)
        else:
            l_eff = light
            fog_add = np.zeros((rw, 3), dtype=np.uint16)

        l_q = np.clip(np.rint(l_eff * 256.0), 0, 320).astype(np.uint16)
        lit = (sampled * l_q[rx, None]) >> 8
        if self.effects_enabled:
            lit = lit + fog_add[rx]

        self._frame_buf[rx, ry] = np.clip(lit, 0, 255).astype(np.uint8)

    def _draw_sprites(
        self,
        ray_res: RaycastResult,
        camera: Camera,
        world: WorldState,
        ambient: float,
        flashlight_on: bool,
        ghost_pose: GhostPose,
    ) -> None:
        items: list[_SpriteRenderItem] = []
        inv_det = 1.0 / max(1e-6, abs(camera.plane_x * camera.dir_y - camera.dir_x * camera.plane_y))
        sign_det = 1.0 if (camera.plane_x * camera.dir_y - camera.dir_x * camera.plane_y) >= 0 else -1.0
        inv_det *= sign_det

        def project_sprite(
            sx: float,
            sy: float,
            surf: pygame.Surface,
            is_ghost: bool = False,
        ) -> None:
            dx = sx - camera.x
            dy = sy - camera.y
            dist_sq = dx * dx + dy * dy
            if dist_sq < 0.04:
                return

            transform_x = inv_det * (camera.dir_y * dx - camera.dir_x * dy)
            transform_y = inv_det * (-camera.plane_y * dx + camera.plane_x * dy)
            if transform_y <= 0.18:
                return

            screen_x = int((self.render_w * 0.5) * (1.0 + transform_x / transform_y))
            size_px = int(abs(self.render_h / transform_y))
            if size_px < 4 or screen_x + size_px < 0 or screen_x - size_px >= self.render_w:
                return

            dist = math.sqrt(dist_sq)
            alignment = (dx * camera.dir_x + dy * camera.dir_y) / max(dist, 1e-5)
            light, fog = compute_point_lighting(
                dist, alignment, ambient, flashlight_on, self.effects_enabled
            )
            items.append(
                _SpriteRenderItem(
                    dist_sq=dist_sq,
                    dist=dist,
                    screen_x=screen_x,
                    size_px=size_px,
                    surface=surf,
                    light=light,
                    fog=fog,
                    is_ghost=is_ghost,
                )
            )

        for obj in world.objects.values():
            if not obj.is_visible_sprite():
                continue
            surf = self._get_sprite_surface(obj.active_sprite())
            if surf is not None:
                project_sprite(obj.x, obj.y, surf, is_ghost=False)

        if ghost_pose.active:
            ghost_surf = self._get_sprite_surface("sprite_ghost.png")
            if ghost_surf is not None:
                project_sprite(ghost_pose.x, ghost_pose.y, ghost_surf, is_ghost=True)

        items.sort(key=lambda it: it.dist_sq, reverse=True)
        z_buffer = ray_res.perp_dist
        half_h = self.render_h // 2 + int(camera.bob_offset * (self.render_h / 720.0))

        for it in items:
            sprite_h = min(self.render_h * 2, it.size_px)
            sprite_w = sprite_h
            draw_x0 = it.screen_x - sprite_w // 2
            draw_y0 = half_h - sprite_h // 2

            if draw_x0 + sprite_w <= 0 or draw_x0 >= self.render_w:
                continue

            scaled = pygame.transform.smoothscale(it.surface, (sprite_w, sprite_h))

            # Subtle shading / ghost spectral tint
            if it.is_ghost:
                scaled.set_alpha(190)
            else:
                shade = int(max(45, min(255, 255 * it.light * (1.0 - it.fog * 0.65))))
                scaled.fill((shade, shade, min(255, shade + 12), 255), special_flags=pygame.BLEND_RGBA_MULT)

            # Column-slice occlusion against raycast z-buffer so sprites never bleed through walls
            x_start = max(0, draw_x0)
            x_end = min(self.render_w, draw_x0 + sprite_w)
            visible_cols = z_buffer[x_start:x_end] > it.dist
            if not np.any(visible_cols):
                continue

            # Blit contiguous visible vertical runs for high performance
            col_idx = np.flatnonzero(visible_cols)
            splits = np.where(np.diff(col_idx) != 1)[0] + 1
            for run in np.split(col_idx, splits):
                rx0 = int(x_start + run[0])
                rx1 = int(x_start + run[-1] + 1)
                src_x = rx0 - draw_x0
                src_w = rx1 - rx0
                self._render_surface.blit(
                    scaled,
                    (rx0, draw_y0),
                    area=pygame.Rect(src_x, 0, src_w, sprite_h),
                )

    def _draw_reset_transition(
        self,
        target_surface: pygame.Surface,
        transition: ResetTransitionState,
    ) -> None:
        p = transition.progress
        # Pulse peaking in the middle of the reset transition
        intensity = math.sin(p * math.pi)
        alpha = int(min(235, max(0, intensity * 245)))
        overlay = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        overlay.fill((12, 22, 34, alpha))
        target_surface.blit(overlay, (0, 0))

        # Subtle cool horizontal scanline flash
        if intensity > 0.2:
            bar_y = int(self.screen_height * p)
            pygame.draw.rect(
                target_surface,
                (*config.COLOR_COOL_LIGHT, int(160 * intensity)),
                pygame.Rect(0, max(0, bar_y - 3), self.screen_width, 6),
            )
