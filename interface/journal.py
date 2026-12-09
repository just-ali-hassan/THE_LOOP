"""Clue Journal UI overlay showing discovered clues, evidence links, and puzzle status."""

from __future__ import annotations

import pygame

import config
from systems.narrative_system import NarrativeSystem
from systems.puzzle_system import PuzzleStatus, PuzzleSystem


def _wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


class JournalUI:
    """Pauses gameplay and renders discovered clues and puzzle progress at 1280x720."""

    def __init__(self) -> None:
        self.selected_idx = 0

    def handle_event(self, event: pygame.event.Event, clue_count: int) -> bool:
        """Handle navigation; returns True if the Journal should close."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_j, pygame.K_ESCAPE):
                return True
            if clue_count > 0:
                if event.key in (pygame.K_UP, pygame.K_w):
                    self.selected_idx = (self.selected_idx - 1) % clue_count
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self.selected_idx = (self.selected_idx + 1) % clue_count
        return False

    def render(
        self,
        surface: pygame.Surface,
        title_font: pygame.font.Font,
        font_md: pygame.font.Font,
        font_sm: pygame.font.Font,
        narrative: NarrativeSystem,
        puzzle_system: PuzzleSystem,
    ) -> None:
        w, h = surface.get_size()
        dim = pygame.Surface((w, h), pygame.SRCALPHA)
        dim.fill((10, 15, 22, 220))
        surface.blit(dim, (0, 0))

        panel = pygame.Rect(70, 52, w - 140, h - 104)
        pygame.draw.rect(surface, config.COLOR_BASE_PANEL, panel, border_radius=8)
        pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, panel, 2, border_radius=8)

        clues = narrative.list_discovered()
        total_clues = len(narrative.registry)
        header = title_font.render(f"INVESTIGATION JOURNAL  ({len(clues)}/{total_clues} Clues)", True, config.COLOR_TEXT)
        surface.blit(header, (panel.x + 28, panel.y + 20))

        # Left column: clue list
        list_rect = pygame.Rect(panel.x + 28, panel.y + 72, 360, panel.height - 170)
        pygame.draw.rect(surface, config.COLOR_BASE_DARK, list_rect, border_radius=6)

        if not clues:
            empty = font_md.render("No clues recorded yet. Inspect logs with [E].", True, config.COLOR_TEXT_MUTED)
            surface.blit(empty, (list_rect.x + 16, list_rect.y + 24))
        else:
            self.selected_idx = max(0, min(self.selected_idx, len(clues) - 1))
            y = list_rect.y + 12
            for idx, entry in enumerate(clues):
                is_sel = idx == self.selected_idx
                row = pygame.Rect(list_rect.x + 10, y, list_rect.width - 20, 46)
                if is_sel:
                    pygame.draw.rect(surface, (42, 62, 82), row, border_radius=4)
                    pygame.draw.rect(surface, config.COLOR_COOL_LIGHT, row, 1, border_radius=4)
                col = config.COLOR_COOL_LIGHT if is_sel else config.COLOR_TEXT
                surface.blit(font_md.render(entry.clue.title, True, col), (row.x + 10, row.y + 6))
                surface.blit(
                    font_sm.render(f"Loop {entry.discovered_loop:02d} • {entry.clue.room_id}", True, config.COLOR_TEXT_MUTED),
                    (row.x + 10, row.y + 26),
                )
                y += 54

        # Right column: clue details + linked evidence
        detail_rect = pygame.Rect(list_rect.right + 24, list_rect.y, panel.right - list_rect.right - 52, list_rect.height)
        pygame.draw.rect(surface, config.COLOR_BASE_DARK, detail_rect, border_radius=6)

        if clues:
            sel = clues[self.selected_idx].clue
            surface.blit(title_font.render(sel.title, True, config.COLOR_COOL_LIGHT), (detail_rect.x + 22, detail_rect.y + 18))
            y = detail_rect.y + 64
            for line in _wrap_text(sel.body, font_md, detail_rect.width - 44):
                surface.blit(font_md.render(line, True, config.COLOR_TEXT), (detail_rect.x + 22, y))
                y += 28

            if sel.linked_clues:
                y += 20
                surface.blit(font_sm.render("EVIDENCE CONNECTIONS:", True, config.COLOR_WARNING), (detail_rect.x + 22, y))
                y += 24
                for lid in sel.linked_clues:
                    if lid in narrative.discovered:
                        lbl = f"• {narrative.discovered[lid].clue.title} (Discovered)"
                        lcol = config.COLOR_SUCCESS
                    else:
                        lbl = "• [Unverified Link — Explore further]"
                        lcol = config.COLOR_TEXT_MUTED
                    surface.blit(font_sm.render(lbl, True, lcol), (detail_rect.x + 30, y))
                    y += 22

        # Bottom puzzle status strip
        puz_y = list_rect.bottom + 14
        surface.blit(font_sm.render("ACTIVE OBJECTIVES:", True, config.COLOR_COOL_LIGHT), (panel.x + 28, puz_y))
        px = panel.x + 28
        puz_y += 22
        for p in puzzle_system.puzzles.values():
            mark = "[SOLVED]" if p.status == PuzzleStatus.SOLVED else "[OPEN]"
            pcol = config.COLOR_SUCCESS if p.status == PuzzleStatus.SOLVED else config.COLOR_TEXT_MUTED
            txt = f"{mark} {p.title}"
            surf = font_sm.render(txt, True, pcol)
            if px + surf.get_width() > panel.right - 28:
                px = panel.x + 28
                puz_y += 22
            surface.blit(surf, (px, puz_y))
            px += surf.get_width() + 26

        footer = font_sm.render("Up/Down Browse Clues   |   Press J or ESC to Close", True, config.COLOR_TEXT_MUTED)
        surface.blit(footer, (panel.x + 28, panel.bottom - 30))
