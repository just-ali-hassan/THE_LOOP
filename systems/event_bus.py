"""Central publish-subscribe event bus to decouple engine, systems, and UI."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class GameEvent:
    """Immutable event payload passed through the EventBus."""

    name: str
    payload: dict[str, Any] = field(default_factory=dict)


EventHandler = Callable[[GameEvent], None]


class EventBus:
    """Synchronous event queue/bus preventing circular imports between subsystems."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[EventHandler]] = defaultdict(list)
        self._history: list[GameEvent] = []

    def subscribe(self, event_name: str, handler: EventHandler) -> None:
        """Register a callback for a named event."""
        if handler not in self._subscribers[event_name]:
            self._subscribers[event_name].append(handler)

    def unsubscribe(self, event_name: str, handler: EventHandler) -> None:
        """Remove a previously registered callback."""
        if handler in self._subscribers[event_name]:
            self._subscribers[event_name].remove(handler)

    def emit(self, event_name: str, **payload: Any) -> GameEvent:
        """Publish an event immediately to all matching subscribers and wildcard listeners."""
        event = GameEvent(name=event_name, payload=dict(payload))
        self._history.append(event)
        if len(self._history) > 256:
            self._history = self._history[-128:]

        for handler in list(self._subscribers.get(event_name, ())):
            handler(event)
        for handler in list(self._subscribers.get("*", ())):
            handler(event)
        return event

    @property
    def recent_events(self) -> list[GameEvent]:
        """Return recent emitted events for diagnostics or testing."""
        return list(self._history)

    def clear(self) -> None:
        """Clear subscribers and history."""
        self._subscribers.clear()
        self._history.clear()
