"""Inventory UI overlay displaying items, persistence tags, and descriptions."""

from __future__ import annotations

import pygame

import config
from player.inventory import Inventory
from world.world_state import PersistencePolicy


class InventoryUI:
    """Renders the player's inventory in a clean, readable 1280x720 overlay."""

    def __init__(self) -> None:
        self.selected_idx = 0

    def handle_event(self, event: pygame.event.Event, inventory: Inventory) -> bool:
        """Handle navigation; returns True when Inventory should close."""
        items = inventory.list_items()
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_i, pygame.K_ESCAPE):
                return True
            if items:
                if event.key in (pygame.K_UP, pygame.K_w):
                    self.selected_idx = (self.selected_idx - 1) % len(items)
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.selected_idx = (self.selected_idx + 1) % len(items)
                inventory.selected_item_id = items[self.selected_idx].item_id
        return False

    def render(
        self,
        surface: pygame.Surface,
        title_font: pygame.font.Font,
        font_md: pygame.font.Font,
        font_sm: pygame.font.Font,
        inventory: Inventory,
    ) -> None:
        w, h = surface.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((10, 15, 22, 215))
        surface.blit(dim, (0, 0))

        panel = pygame.Rect(w // 2 - 360, h // 2 - 220, 720, 440)
        pygame.draw.rect(surface, config.COLOR_BASE_PANEL, panel, border_radius=8)
        pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, panel, 2, border_radius=8)

        surface.blit(title_font.render("INVENTORY", True, config.COLOR_TEXT), (panel.x + 28, panel.y + 20))

        items = inventory.list_items()
        if not items:
            empty = font_md.render("Inventory empty. Collect items in the facility with [E].", True, config.COLOR_TEXT_MUTED)
            surface.blit(empty, (panel.x + 28, panel.y + 92))
        else:
            self.selected_idx = max(0, min(self.selected_idx, len(items) - 1))
            y = panel.y + 76
            for idx, item in enumerate(items):
                sel = idx == self.selected_idx
                row = pygame.Rect(panel.x + 28, y, panel.width - 56, 72)
                pygame.draw.rect(surface, (36, 52, 68) if sel else config.COLOR_BASE_DARK, row, border_radius=6)
                if sel:
                    pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, row, 1, border_radius=6)

                # Crisp vector item badge icon
                icon_rect = pygame.Rect(row.x + 14, row.y + 14, 44, 44)
                pygame.draw.rect(surface, (20, 30, 40), icon_rect, border_radius=6)
                pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, icon_rect, 2, border_radius=6)
                pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, pygame.Rect(icon_rect.x + 8, icon_rect.y + 12, 28, 8))

                tag = "PERSISTENT" if item.persistence != PersistencePolicy.TRANSIENT else "TRANSIENT"
                tag_col = config.COLOR_COOL_LIGHT if tag == "PERSISTENT" else config.COLOR_WARNING
                surface.blit(font_md.render(item.name, True, config.COLOR_TEXT), (row.x + 74, row.y + 12))
                surface.blit(font_sm.render(f"[{tag}]  {item.description}", True, tag_col), (row.x + 74, row.y + 40))
                y += 84

        footer = font_sm.render("Up/Down Select   |   Items auto-apply when interacting   |   I or ESC Close", True, config.COLOR_TEXT_MUTED)
        surface.blit(footer, (panel.x + 28, panel.bottom - 32))
