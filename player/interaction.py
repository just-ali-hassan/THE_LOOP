"""Ray-based object inspection, collection, door handling, and puzzle triggers."""

from __future__ import annotations

import math
from dataclasses import dataclass

import config
from player.inventory import Inventory, InventoryItem
from systems.event_bus import EventBus
from systems.ghost_system import GhostSystem
from systems.narrative_system import NarrativeSystem
from systems.puzzle_system import PuzzleStatus, PuzzleSystem
from world.object_manager import ObjectManager
from world.world_state import GameObject, WorldState


@dataclass
class InteractionResult:
    """Outcome of an interaction attempt."""

    acted: bool
    message: str = ""
    sound: str | None = None
    trigger_reset: bool = False
    chapter_completed: bool = False
    ending_id: str | None = None
    ending_title: str = ""
    ending_text: str = ""


class InteractionSystem:
    """Resolves player interactions with targeted world objects."""

    def __init__(
        self,
        object_manager: ObjectManager,
        puzzle_system: PuzzleSystem,
        narrative_system: NarrativeSystem,
        ghost_system: GhostSystem,
        event_bus: EventBus | None = None,
    ) -> None:
        self.object_manager = object_manager
        self.puzzle_system = puzzle_system
        self.narrative_system = narrative_system
        self.ghost_system = ghost_system
        self.event_bus = event_bus

    def get_prompt_for_target(self, target: GameObject | None) -> str:
        """Build a concise HUD context prompt for the currently aimed object."""
        if target is None:
            return ""
        otype = target.object_type
        if otype == "door":
            if target.current_state.get("locked", False):
                return f"[E] Unlock / Inspect {target.display_name}"
            action = "Close" if target.current_state.get("open", False) else "Open"
            return f"[E] {action} {target.display_name}"
        if otype == "pickup":
            return f"[E] Pick up {target.display_name}"
        if otype == "note":
            return f"[E] Read {target.display_name}"
        if otype == "switch":
            state_lbl = "ON" if target.current_state.get("active", False) else "OFF"
            return f"[E] Toggle {target.display_name} ({state_lbl})"
        if otype == "memory_anchor":
            if target.current_state.get("attuned", False):
                return f"[E] Inspect {target.display_name} (Attuned)"
            return f"[E] Attune {target.display_name}"
        if otype == "reset_console":
            return f"[E] Trigger Reality Reset ({target.display_name})"
        if otype == "exit_conduit":
            return f"[E] Activate {target.display_name}"
        if otype == "placement_pedestal":
            if target.current_state.get("placed_item_id"):
                return f"[E] Inspect {target.display_name} (Placed)"
            return f"[E] Place Item on {target.display_name}"
        if otype == "ending_console":
            return f"[E] {target.display_name}"
        return f"[E] Inspect {target.display_name}"

    def update_player_plates(self, world: WorldState, px: float, py: float) -> None:
        """Update pressure plates when the player stands directly on them."""
        for obj in world.objects.values():
            if obj.object_type != "pressure_plate":
                continue
            dist = math.hypot(px - obj.x, py - obj.y)
            obj.current_state["pressed"] = dist <= config.GHOST_PLATE_TRIGGER_RADIUS

    def interact(
        self,
        target: GameObject | None,
        world: WorldState,
        inventory: Inventory,
    ) -> InteractionResult:
        """Execute interaction with target object."""
        if target is None:
            return InteractionResult(acted=False)

        self.ghost_system.record_interaction(target.object_id, "interact")
        otype = target.object_type

        if otype == "door":
            return self._interact_door(target, world, inventory)
        if otype == "note":
            return self._interact_note(target, world)
        if otype == "pickup":
            return self._interact_pickup(target, inventory)
        if otype == "switch":
            return self._interact_switch(target, world)
        if otype == "memory_anchor":
            return self._interact_memory_anchor(target, world)
        if otype == "reset_console":
            target.current_state["discovered"] = True
            return InteractionResult(
                acted=True,
                message="Initiating Reality Reset...",
                sound="sfx_reset.wav",
                trigger_reset=True,
            )
        if otype == "exit_conduit":
            return self._interact_exit_conduit(target, world)
        if otype == "placement_pedestal":
            return self._interact_placement_pedestal(target, world, inventory)
        if otype == "ending_console":
            return self._interact_ending_console(target, world)
        if otype == "pressure_plate":
            return InteractionResult(
                acted=True,
                message=target.inspect_text,
                sound="sfx_interact.wav",
            )
        return InteractionResult(acted=True, message=target.inspect_text, sound="sfx_interact.wav")

    def _interact_door(
        self,
        door: GameObject,
        world: WorldState,
        inventory: Inventory,
    ) -> InteractionResult:
        if door.current_state.get("locked", False):
            puzzle_id = door.extra.get("unlock_puzzle_id")
            req_item = door.extra.get("required_item_id")
            if puzzle_id and req_item:
                status = self.puzzle_system.check_item_requirement(
                    puzzle_id, inventory.item_ids(), world
                )
                if status == PuzzleStatus.SOLVED:
                    door.current_state["locked"] = False
                    door.current_state["open"] = True
                    return InteractionResult(
                        acted=True,
                        message=f"Unlocked {door.display_name} with Keycard.",
                        sound="sfx_door_open.wav",
                    )
            return InteractionResult(
                acted=True,
                message=door.inspect_text,
                sound="sfx_door_locked.wav",
            )

        new_open = not bool(door.current_state.get("open", False))
        door.current_state["open"] = new_open
        verb = "Opened" if new_open else "Closed"
        return InteractionResult(
            acted=True,
            message=f"{verb} {door.display_name}.",
            sound="sfx_door_open.wav",
        )

    def _interact_note(self, note: GameObject, world: WorldState) -> InteractionResult:
        note.current_state["read"] = True
        clue_id = note.extra.get("clue_id")
        if clue_id:
            newly = self.narrative_system.discover_clue(clue_id, world.loop_number)
            if newly:
                return InteractionResult(
                    acted=True,
                    message=f"Clue Recorded: {note.display_name} (Press J for Journal)",
                    sound="sfx_clue.wav",
                )
        return InteractionResult(acted=True, message=note.inspect_text, sound="sfx_interact.wav")

    def _interact_pickup(self, pickup: GameObject, inventory: Inventory) -> InteractionResult:
        if pickup.current_state.get("collected", False):
            return InteractionResult(acted=False)
        pickup.current_state["collected"] = True
        item_id = str(pickup.extra.get("item_id", pickup.object_id))
        desc = str(pickup.extra.get("item_description", pickup.inspect_text))
        inventory.add_item(
            InventoryItem(
                item_id=item_id,
                name=pickup.display_name,
                description=desc,
                persistence=pickup.persistence,
            )
        )
        return InteractionResult(
            acted=True,
            message=f"Collected: {pickup.display_name}",
            sound="sfx_clue.wav",
        )

    def _interact_switch(self, sw: GameObject, world: WorldState) -> InteractionResult:
        new_active = not bool(sw.current_state.get("active", False))
        sw.current_state["active"] = new_active
        solved = self.puzzle_system.notify_switch_activated(sw.object_id, world)
        for pid in solved:
            p = self.puzzle_system.puzzles[pid]
            unlock_clue = p.config.get("unlock_clue_id")
            if unlock_clue:
                self.narrative_system.discover_clue(unlock_clue, world.loop_number)
            return InteractionResult(
                acted=True,
                message=f"Puzzle Solved: {p.title}!",
                sound="sfx_puzzle_solved.wav",
            )
        lbl = "ON" if new_active else "OFF"
        return InteractionResult(
            acted=True,
            message=f"{sw.display_name} switched {lbl}.",
            sound="sfx_interact.wav",
        )

    def _interact_memory_anchor(self, anchor: GameObject, world: WorldState) -> InteractionResult:
        was_attuned = bool(anchor.current_state.get("attuned", False))
        anchor.current_state["attuned"] = True
        clue_id = anchor.extra.get("clue_id")
        if clue_id:
            self.narrative_system.discover_clue(clue_id, world.loop_number)
        if not was_attuned:
            return InteractionResult(
                acted=True,
                message=f"{anchor.display_name} ATTUNED — bound to persistent memory.",
                sound="sfx_memory.wav",
            )
        return InteractionResult(
            acted=True,
            message=f"{anchor.display_name} is already attuned across resets.",
            sound="sfx_interact.wav",
        )

    def _interact_placement_pedestal(
        self,
        pedestal: GameObject,
        world: WorldState,
        inventory: Inventory,
    ) -> InteractionResult:
        if pedestal.current_state.get("placed_item_id"):
            return InteractionResult(
                acted=True,
                message=f"{pedestal.display_name} holds the required artifact.",
                sound="sfx_interact.wav",
            )
        req_item = str(pedestal.extra.get("required_item_id", ""))
        if req_item and inventory.has_item(req_item):
            pedestal.current_state["placed_item_id"] = req_item
            inventory.remove_item(req_item)
            self.puzzle_system.evaluate_all(world, inventory.item_ids())
            return InteractionResult(
                acted=True,
                message=f"Placed artifact onto {pedestal.display_name}.",
                sound="sfx_memory.wav",
            )
        return InteractionResult(
            acted=True,
            message=pedestal.inspect_text,
            sound="sfx_door_locked.wav",
        )

    def _interact_ending_console(
        self,
        console: GameObject,
        world: WorldState,
    ) -> InteractionResult:
        self.puzzle_system.evaluate_all(world)
        req_puzzle = console.extra.get("required_puzzle_id")
        if req_puzzle:
            pstate = self.puzzle_system.puzzles.get(str(req_puzzle))
            if pstate is None or pstate.status != PuzzleStatus.SOLVED:
                return InteractionResult(
                    acted=True,
                    message=console.inspect_text,
                    sound="sfx_door_locked.wav",
                )
        min_loop = int(console.extra.get("min_loop", 1))
        if world.loop_number < min_loop:
            return InteractionResult(
                acted=True,
                message=f"{console.display_name} requires Loop >= {min_loop}.",
                sound="sfx_door_locked.wav",
            )
        ending_id = str(console.extra.get("ending_id", "preserve"))
        ending_title = str(console.extra.get("ending_title", console.display_name))
        ending_text = str(console.extra.get("ending_text", console.inspect_text))
        world.progress_flags["ending_id"] = ending_id
        world.chapter_completed = True
        if self.event_bus is not None:
            self.event_bus.emit(
                "ending_reached",
                ending_id=ending_id,
                ending_title=ending_title,
                ending_text=ending_text,
                loop=world.loop_number,
            )
        return InteractionResult(
            acted=True,
            message=f"{ending_title} triggered!",
            sound="sfx_puzzle_solved.wav",
            chapter_completed=True,
            ending_id=ending_id,
            ending_title=ending_title,
            ending_text=ending_text,
        )

    def _interact_exit_conduit(self, conduit: GameObject, world: WorldState) -> InteractionResult:
        puzzle_id = str(conduit.extra.get("puzzle_id", "puz_awakening_exit"))
        self.puzzle_system.evaluate_all(world)
        pstate = self.puzzle_system.puzzles.get(puzzle_id)
        if pstate is not None and pstate.status == PuzzleStatus.SOLVED:
            conduit.current_state["stabilized"] = True
            world.chapter_completed = True
            if self.event_bus is not None:
                self.event_bus.emit("chapter_completed", chapter_id=world.chapter_id, loop=world.loop_number)
            return InteractionResult(
                acted=True,
                message=f"{conduit.display_name} stabilized! Chapter Complete.",
                sound="sfx_puzzle_solved.wav",
                chapter_completed=True,
            )

        missing: list[str] = []
        if pstate is not None:
            cond = pstate.config.get("conditions", {})
            min_loop = int(cond.get("min_loop", 1))
            if world.loop_number < min_loop:
                missing.append(f"Loop >= {min_loop}")
            req_obj = cond.get("required_object_state")
            if req_obj:
                obj = world.objects.get(req_obj["object_id"])
                if obj is None or obj.current_state.get(req_obj["key"]) != req_obj["value"]:
                    missing.append(obj.display_name if obj else req_obj["object_id"])
            for rpid in cond.get("required_puzzles_solved", []):
                rp = self.puzzle_system.puzzles.get(rpid)
                if rp is None or rp.status != PuzzleStatus.SOLVED:
                    missing.append(rp.title if rp else rpid)
        return InteractionResult(
            acted=True,
            message="Exit Conduit Unstable — Missing: " + (", ".join(missing) or conduit.inspect_text),
            sound="sfx_door_locked.wav",
        )
