"""Narrative, clue registry, and journal state management."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from systems.event_bus import EventBus


@dataclass(frozen=True)
class ClueDef:
    """Immutable clue entry loaded from chapter JSON."""

    clue_id: str
    title: str
    body: str
    room_id: str
    audio_ref: str | None = None
    linked_clues: tuple[str, ...] = ()


@dataclass
class DiscoveredClue:
    """Player's recorded journal entry for a discovered clue."""

    clue: ClueDef
    discovered_at: str
    discovered_loop: int = 1


class NarrativeSystem:
    """Tracks discovered clues, journal entries, and toast notifications."""

    def __init__(self, clue_defs: list[dict[str, Any]], event_bus: EventBus | None = None) -> None:
        self.event_bus = event_bus
        self.registry: dict[str, ClueDef] = {}
        for c in clue_defs:
            cid = c["clue_id"]
            self.registry[cid] = ClueDef(
                clue_id=cid,
                title=c["title"],
                body=c["body"],
                room_id=c["room_id"],
                audio_ref=c.get("audio_ref"),
                linked_clues=tuple(c.get("linked_clues", ())),
            )
        self.discovered: dict[str, DiscoveredClue] = {}
        self.active_toast: str = ""
        self.toast_timer: float = 0.0

    def discover_clue(self, clue_id: str, loop_number: int = 1) -> bool:
        """Record a clue if it exists and was not already discovered.

        Returns True if newly discovered.
        """
        if clue_id not in self.registry:
            return False
        if clue_id in self.discovered:
            return False

        clue = self.registry[clue_id]
        ts = datetime.now(timezone.utc).isoformat()
        self.discovered[clue_id] = DiscoveredClue(
            clue=clue,
            discovered_at=ts,
            discovered_loop=loop_number,
        )
        self.show_toast(f"Journal Updated: {clue.title}", duration=4.0)
        if self.event_bus is not None:
            self.event_bus.emit(
                "clue_discovered",
                clue_id=clue_id,
                title=clue.title,
                audio_ref=clue.audio_ref,
                loop_number=loop_number,
            )
        return True

    def show_toast(self, message: str, duration: float = 3.2) -> None:
        """Display a brief non-blocking HUD notification message."""
        self.active_toast = message
        self.toast_timer = duration

    def update(self, dt: float) -> None:
        """Tick down HUD toast timer."""
        if self.toast_timer > 0.0:
            self.toast_timer = max(0.0, self.toast_timer - dt)
            if self.toast_timer == 0.0:
                self.active_toast = ""

    def list_discovered(self) -> list[DiscoveredClue]:
        """Return discovered clues in discovery order."""
        return list(self.discovered.values())

    def export_clues(self) -> list[dict[str, Any]]:
        """Serialize discovered clues for SQLite storage."""
        return [
            {
                "clue_id": cid,
                "discovered": 1,
                "discovered_at": entry.discovered_at,
            }
            for cid, entry in self.discovered.items()
        ]

    def apply_saved_clues(self, rows: list[dict[str, Any]]) -> None:
        """Restore discovered clues from SQLite rows."""
        self.discovered.clear()
        for row in rows:
            if not row.get("discovered"):
                continue
            cid = row["clue_id"]
            if cid in self.registry:
                self.discovered[cid] = DiscoveredClue(
                    clue=self.registry[cid],
                    discovered_at=str(row.get("discovered_at", "")),
                    discovered_loop=1,
                )
