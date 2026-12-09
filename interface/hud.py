"""In-game HUD: loop counter, room title, reticle, prompts, flashlight, diegetic clock."""

from __future__ import annotations

import pygame

import config
from world.world_state import WorldState


class HUD:
    """Renders non-intrusive atmospheric HUD elements over the 2.5D viewport."""

    def render(
        self,
        surface: pygame.Surface,
        font_lg: pygame.font.Font,
        font_md: pygame.font.Font,
        font_sm: pygame.font.Font,
        world: WorldState,
        room_name: str,
        flashlight_on: bool,
        ghost_active: bool,
        target_prompt: str,
        toast_message: str,
    ) -> None:
        w, h = surface.get_size()

        # Top-left status badge (Loop counter & current room)
        badge = pygame.Surface((320, 68), pygame.SRCALPHA)
        badge.fill((*config.COLOR_BASE_DARK, 175))
        surface.blit(badge, (20, 18))
        pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, pygame.Rect(20, 18, 3, 68))

        loop_lbl = font_lg.render(f"LOOP {world.loop_number:02d}", True, config.COLOR_COOL_LIGHT)
        room_lbl = font_md.render(room_name or "Threshold", True, config.COLOR_TEXT)
        surface.blit(loop_lbl, (34, 24))
        surface.blit(room_lbl, (34, 54))

        # Top-right diegetic chronometer, flashlight & ghost indicator
        right_panel = pygame.Surface((270, 86 if ghost_active else 62), pygame.SRCALPHA)
        right_panel.fill((*config.COLOR_BASE_DARK, 175))
        rx = w - 290
        surface.blit(right_panel, (rx, 18))

        clock_str = "08:00" if world.loop_number == 1 else "07:59 [DRIFT]"
        clock_col = config.COLOR_TEXT if world.loop_number == 1 else config.COLOR_WARNING
        clk_surf = font_md.render(f"CHRONO {clock_str}", True, clock_col)
        fl_str = "FLASHLIGHT: ON [F]" if flashlight_on else "FLASHLIGHT: OFF [F]"
        fl_col = config.COLOR_COOL_LIGHT if flashlight_on else config.COLOR_TEXT_MUTED
        fl_surf = font_sm.render(fl_str, True, fl_col)

        surface.blit(clk_surf, (rx + 14, 24))
        surface.blit(fl_surf, (rx + 14, 50))
        if ghost_active:
            gh_surf = font_sm.render("ECHO REPLAY ACTIVE", True, config.COLOR_COOL_LIGHT)
            surface.blit(gh_surf, (rx + 14, 72))

        # Center reticle
        cx, cy = w // 2, h // 2
        ret_col = config.COLOR_COOL_LIGHT if target_prompt else config.COLOR_TEXT
        pygame.draw.circle(surface, ret_col, (cx, cy), 3 if target_prompt else 2)
        if target_prompt:
            pygame.draw.circle(surface, ret_col, (cx, cy), 9, 1)
            prompt_surf = font_md.render(target_prompt, True, config.COLOR_TEXT)
            pw = prompt_surf.get_width() + 24
            px = cx - pw // 2
            py = cy + 22
            pill = pygame.Surface((pw, 32), pygame.SRCALPHA)
            pill.fill((*config.COLOR_BASE_DARK, 200))
            surface.blit(pill, (px, py))
            pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, pygame.Rect(px, py, pw, 32), 1, border_radius=4)
            surface.blit(prompt_surf, (px + 12, py + 5))

        # Toast notification
        if toast_message:
            toast_surf = font_md.render(toast_message, True, config.COLOR_TEXT)
            tw = toast_surf.get_width() + 32
            tx = cx - tw // 2
            ty = h - 98
            tbox = pygame.Surface((tw, 38), pygame.SRCALPHA)
            tbox.fill((*config.COLOR_BASE_PANEL, 230))
            surface.blit(tbox, (tx, ty))
            pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, pygame.Rect(tx, ty, tw, 38), 1, border_radius=4)
            surface.blit(toast_surf, (tx + 16, ty + 8))

        # Bottom minimal key hint
        hint_surf = font_sm.render(
            "WASD Move  |  Mouse Look  |  E Interact  |  J Journal  |  I Inventory  |  F Light  |  F3 FPS  |  ESC Pause",
            True,
            config.COLOR_TEXT_MUTED,
        )
        surface.blit(hint_surf, (20, h - 28))
