"""Main menu, Pause menu, Credits screen, and Chapter Complete overlay."""

from __future__ import annotations

import pygame

import config


class MenuScreen:
    """Reusable keyboard/mouse navigable vertical menu."""

    def __init__(self, title: str, subtitle: str, items: list[tuple[str, str]]) -> None:
        self.title = title
        self.subtitle = subtitle
        # List of (action_id, label)
        self.items = items
        self.selected_idx = 0
        self.disabled_actions: set[str] = set()
        self.status_banner: str = ""
        self._item_rects: list[pygame.Rect] = []

    def set_disabled(self, action_id: str, disabled: bool) -> None:
        if disabled:
            self.disabled_actions.add(action_id)
        else:
            self.disabled_actions.discard(action_id)

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """Process navigation and return selected action_id when activated."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._move(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._move(1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                action_id, _ = self.items[self.selected_idx]
                if action_id not in self.disabled_actions:
                    return action_id
        elif event.type == pygame.MOUSEMOTION:
            pos = event.pos
            for idx, rect in enumerate(self._item_rects):
                if rect.collidepoint(pos):
                    self.selected_idx = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            for idx, rect in enumerate(self._item_rects):
                if rect.collidepoint(pos):
                    action_id, _ = self.items[idx]
                    if action_id not in self.disabled_actions:
                        return action_id
        return None

    def _move(self, delta: int) -> None:
        if not self.items:
            return
        for _ in range(len(self.items)):
            self.selected_idx = (self.selected_idx + delta) % len(self.items)
            if self.items[self.selected_idx][0] not in self.disabled_actions:
                break

    def render(
        self,
        surface: pygame.Surface,
        title_font: pygame.font.Font,
        font_lg: pygame.font.Font,
        font_md: pygame.font.Font,
        font_sm: pygame.font.Font,
        transparent_bg: bool = False,
    ) -> None:
        w, h = surface.get_size()
        if transparent_bg:
            dim = pygame.Surface((w, h), pygame.SRCALPHA)
            dim.fill((10, 15, 22, 200))
            surface.blit(dim, (0, 0))
        else:
            surface.fill(config.COLOR_BASE_DARK)
            # Subtle geometric background ring motif
            pygame.draw.circle(surface, (24, 36, 48), (w // 2, h // 2), 260, 2)
            pygame.draw.circle(surface, (30, 48, 64), (w // 2, h // 2), 190, 1)

        title_surf = title_font.render(self.title, True, config.COLOR_TEXT)
        sub_surf = font_md.render(self.subtitle, True, config.COLOR_COOL_LIGHT)
        surface.blit(title_surf, (w // 2 - title_surf.get_width() // 2, 92))
        surface.blit(sub_surf, (w // 2 - sub_surf.get_width() // 2, 146))

        if self.status_banner:
            ban = font_sm.render(self.status_banner, True, config.COLOR_WARNING)
            surface.blit(ban, (w // 2 - ban.get_width() // 2, 184))

        self._item_rects.clear()
        y = 240
        btn_w = 340
        btn_h = 48
        bx = w // 2 - btn_w // 2
        for idx, (action_id, label) in enumerate(self.items):
            rect = pygame.Rect(bx, y, btn_w, btn_h)
            self._item_rects.append(rect)
            disabled = action_id in self.disabled_actions
            selected = idx == self.selected_idx and not disabled

            bg = (36, 54, 70) if selected else config.COLOR_BASE_PANEL
            border = config.COLOR_COOL_LIGHT if selected else (48, 64, 80)
            pygame.draw.rect(surface, bg, rect, border_radius=6)
            pygame.draw.rect(surface, border, rect, 2 if selected else 1, border_radius=6)

            txt_col = config.COLOR_TEXT_MUTED if disabled else (config.COLOR_COOL_LIGHT if selected else config.COLOR_TEXT)
            lbl_surf = font_lg.render(label, True, txt_col)
            surface.blit(lbl_surf, (rect.centerx - lbl_surf.get_width() // 2, rect.centery - lbl_surf.get_height() // 2))
            y += 60


class InfoOverlay:
    """Clean modal screen for Credits or Chapter Complete summary."""

    def __init__(self, title: str, lines: list[str], footer: str = "Press ENTER or ESC to return") -> None:
        self.title = title
        self.lines = lines
        self.footer = footer

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key in (
            pygame.K_ESCAPE,
            pygame.K_RETURN,
            pygame.K_SPACE,
        ):
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return True
        return False

    def render(
        self,
        surface: pygame.Surface,
        title_font: pygame.font.Font,
        font_md: pygame.font.Font,
        font_sm: pygame.font.Font,
    ) -> None:
        w, h = surface.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((10, 15, 22, 225))
        surface.blit(dim, (0, 0))

        panel = pygame.Rect(w // 2 - 360, h // 2 - 200, 720, 400)
        pygame.draw.rect(surface, config.COLOR_BASE_PANEL, panel, border_radius=8)
        pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, panel, 2, border_radius=8)

        t_surf = title_font.render(self.title, True, config.COLOR_COOL_LIGHT)
        surface.blit(t_surf, (panel.x + 32, panel.y + 28))

        y = panel.y + 92
        for line in self.lines:
            l_surf = font_md.render(line, True, config.COLOR_TEXT)
            surface.blit(l_surf, (panel.x + 32, y))
            y += 34

        f_surf = font_sm.render(self.footer, True, config.COLOR_TEXT_MUTED)
        surface.blit(f_surf, (panel.x + 32, panel.bottom - 38))
