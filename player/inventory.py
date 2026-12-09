"""Player inventory with transient vs persistent item rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from world.world_state import PersistencePolicy


@dataclass(frozen=True)
class InventoryItem:
    """An item carried by the player."""

    item_id: str
    name: str
    description: str
    persistence: PersistencePolicy = PersistencePolicy.TRANSIENT

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "name": self.name,
            "description": self.description,
            "persistence": self.persistence.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InventoryItem":
        return cls(
            item_id=str(data["item_id"]),
            name=str(data["name"]),
            description=str(data.get("description", "")),
            persistence=PersistencePolicy.from_str(data.get("persistence", "transient")),
        )


class Inventory:
    """Stores player-held items and handles reset persistence."""

    def __init__(self) -> None:
        self._items: dict[str, InventoryItem] = {}
        self.selected_item_id: str | None = None

    def add_item(self, item: InventoryItem) -> None:
        """Add an item and select it if nothing is selected."""
        self._items[item.item_id] = item
        if self.selected_item_id is None:
            self.selected_item_id = item.item_id

    def remove_item(self, item_id: str) -> bool:
        """Remove an item by ID."""
        if item_id not in self._items:
            return False
        del self._items[item_id]
        if self.selected_item_id == item_id:
            self.selected_item_id = next(iter(self._items), None)
        return True

    def has_item(self, item_id: str) -> bool:
        """Check whether player holds item_id."""
        return item_id in self._items

    def item_ids(self) -> set[str]:
        """Return set of held item IDs."""
        return set(self._items.keys())

    def list_items(self) -> list[InventoryItem]:
        """Return ordered list of held InventoryItems."""
        return list(self._items.values())

    def reset_transient_items(self) -> None:
        """Drop transient items on Reality Reset while keeping persistent/progress items."""
        keep = {
            iid: item
            for iid, item in self._items.items()
            if item.persistence != PersistencePolicy.TRANSIENT
        }
        self._items = keep
        if self.selected_item_id not in self._items:
            self.selected_item_id = next(iter(self._items), None)

    def clear(self) -> None:
        """Remove all items."""
        self._items.clear()
        self.selected_item_id = None

    def export_items(self) -> list[dict[str, Any]]:
        """Serialize items for save files."""
        return [item.to_dict() for item in self._items.values()]

    def import_items(self, raw_items: list[dict[str, Any]]) -> None:
        """Restore items from save data."""
        self._items.clear()
        for raw in raw_items:
            item = InventoryItem.from_dict(raw)
            self._items[item.item_id] = item
        self.selected_item_id = next(iter(self._items), None)
