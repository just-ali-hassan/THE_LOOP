"""Persistent user settings and interactive Settings overlay."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

import pygame

import config

logger = logging.getLogger("the_loop.settings")


@dataclass
class GameSettings:
    """User-configurable audio, input, and rendering settings."""

    mouse_sensitivity: float = config.DEFAULT_MOUSE_SENSITIVITY
    master_volume: float = config.DEFAULT_MASTER_VOLUME
    music_volume: float = config.DEFAULT_MUSIC_VOLUME
    sfx_volume: float = config.DEFAULT_SFX_VOLUME
    fullscreen: bool = False
    effects_enabled: bool = True
    render_scale: float = config.RAY_RESOLUTION_SCALE
    fov_deg: float = config.DEFAULT_FOV_DEG

    def save(self, path: Path = config.SETTINGS_FILE) -> None:
        """Persist settings to JSON safely."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as fh:
            json.dump(asdict(self), fh, indent=2)

    @classmethod
    def load(cls, path: Path = config.SETTINGS_FILE) -> "GameSettings":
        """Load settings from JSON or return defaults if missing/corrupt."""
        if not path.exists():
            return cls()
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            defaults = asdict(cls())
            for k in defaults:
                if k in data:
                    defaults[k] = data[k]
            return cls(**defaults)
        except Exception as exc:
            logger.warning("Failed loading settings %s: %s; using defaults.", path, exc)
            return cls()


class SettingsOverlay:
    """Interactive settings panel usable from Main Menu and Pause Menu."""

    def __init__(self, settings: GameSettings) -> None:
        self.settings = settings
        self.selected_index = 0
        self.options = [
            "Mouse Sensitivity",
            "Master Volume",
            "Music Volume",
            "SFX Volume",
            "Visual Effects (Fog/Vignette)",
            "Render Resolution Scale",
            "Fullscreen",
            "Back",
        ]

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Process keyboard/mouse input. Returns 'close' or 'apply' when relevant."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self.settings.save()
                return "close"
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected_index = (self.selected_index - 1) % len(self.options)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected_index = (self.selected_index + 1) % len(self.options)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self._adjust(-1)
                return "apply"
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._adjust(1)
                return "apply"
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.selected_index == len(self.options) - 1:
                    self.settings.save()
                    return "close"
                self._adjust(1)
                return "apply"
        return None

    def _adjust(self, direction: int) -> None:
        idx = self.selected_index
        if idx == 0:
            self.settings.mouse_sensitivity = round(
                max(0.0008, min(0.0060, self.settings.mouse_sensitivity + direction * 0.0004)),
                4,
            )
        elif idx == 1:
            self.settings.master_volume = round(
                max(0.0, min(1.0, self.settings.master_volume + direction * 0.1)), 2
            )
        elif idx == 2:
            self.settings.music_volume = round(
                max(0.0, min(1.0, self.settings.music_volume + direction * 0.1)), 2
            )
        elif idx == 3:
            self.settings.sfx_volume = round(
                max(0.0, min(1.0, self.settings.sfx_volume + direction * 0.1)), 2
            )
        elif idx == 4:
            self.settings.effects_enabled = not self.settings.effects_enabled
        elif idx == 5:
            self.settings.render_scale = 1.0 if self.settings.render_scale < 0.8 else 0.5
        elif idx == 6:
            self.settings.fullscreen = not self.settings.fullscreen

    def _value_text(self, idx: int) -> str:
        if idx == 0:
            return f"{self.settings.mouse_sensitivity * 1000:.1f}"
        if idx == 1:
            return f"{int(self.settings.master_volume * 100)}%"
        if idx == 2:
            return f"{int(self.settings.music_volume * 100)}%"
        if idx == 3:
            return f"{int(self.settings.sfx_volume * 100)}%"
        if idx == 4:
            return "ON" if self.settings.effects_enabled else "OFF"
        if idx == 5:
            return "Native (1.0x)" if self.settings.render_scale >= 0.9 else "Fast (0.5x)"
        if idx == 6:
            return "ON" if self.settings.fullscreen else "OFF"
        return ""

    def render(self, surface: pygame.Surface, title_font: pygame.font.Font, body_font: pygame.font.Font) -> None:
        """Draw settings panel centered on screen."""
        w, h = surface.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((10, 15, 22, 215))
        surface.blit(dim, (0, 0))

        panel = pygame.Rect(w // 2 - 320, h // 2 - 230, 640, 460)
        pygame.draw.rect(surface, config.COLOR_BASE_PANEL, panel, border_radius=8)
        pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, panel, width=2, border_radius=8)

        title = title_font.render("SETTINGS", True, config.COLOR_TEXT)
        surface.blit(title, (panel.x + 32, panel.y + 24))

        hint = body_font.render("Up/Down Select   |   Left/Right Adjust   |   ESC Save & Back", True, config.COLOR_TEXT_MUTED)
        surface.blit(hint, (panel.x + 32, panel.bottom - 38))

        y = panel.y + 84
        for i, label in enumerate(self.options):
            selected = i == self.selected_index
            row_rect = pygame.Rect(panel.x + 28, y - 4, panel.width - 56, 36)
            if selected:
                pygame.draw.rect(surface, (38, 56, 72), row_rect, border_radius=4)
                pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, row_rect, width=1, border_radius=4)

            col = config.COLOR_COOL_LIGHT if selected else config.COLOR_TEXT
            lbl_surf = body_font.render(label, True, col)
            surface.blit(lbl_surf, (row_rect.x + 12, row_rect.y + 7))

            val = self._value_text(i)
            if val:
                val_surf = body_font.render(f"<  {val}  >", True, config.COLOR_TEXT if selected else config.COLOR_TEXT_MUTED)
                surface.blit(val_surf, (row_rect.right - val_surf.get_width() - 14, row_rect.y + 7))
            y += 42
