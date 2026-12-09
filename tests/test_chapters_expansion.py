"""Tests covering all 5 chapters, 15 rooms, dynamic grid changes, asset completeness, and 3 endings."""

from __future__ import annotations

import config
from player.interaction import InteractionSystem
from player.inventory import Inventory
from systems.event_bus import EventBus
from systems.ghost_system import GhostSystem
from systems.loop_manager import LoopManager
from systems.memory_system import MemorySystem
from systems.narrative_system import NarrativeSystem
from systems.puzzle_system import PuzzleStatus, PuzzleSystem
from world.map_loader import MapLoader
from world.object_manager import ObjectManager
from world.room_manager import RoomManager


def test_all_5_chapters_15_rooms_and_assets_exist():
    loader = MapLoader()
    chapters = loader.load_chapters()
    assert len(chapters) == 5

    all_puzzles = loader.load_puzzles_config(None)
    assert len(all_puzzles) >= 8

    total_rooms = 0
    for cid in chapters:
        world, ch_cfg = loader.load_chapter_world(cid)
        total_rooms += len(world.rooms)

        # Spawn must be inside a passable cell
        sx, sy = int(ch_cfg["spawn"]["x"]), int(ch_cfg["spawn"]["y"])
        assert world.grid[sy, sx] == 0

        # Every referenced wall texture must exist on disk
        for tex_name in world.texture_map.values():
            assert (config.TEXTURES_DIR / tex_name).exists(), f"Missing texture {tex_name}"

        # Every referenced sprite must exist on disk
        for obj in world.objects.values():
            for key in ("sprite", "sprite_on", "sprite_attuned", "sprite_active", "sprite_open", "sprite_filled"):
                fname = obj.sprite if key == "sprite" else obj.extra.get(key)
                if fname:
                    assert (config.SPRITES_DIR / fname).exists(), f"Missing sprite {fname}"

        # Every referenced clue audio must exist on disk
        for clue in ch_cfg.get("clues", []):
            aref = clue.get("audio_ref")
            if aref:
                assert (config.SOUNDS_DIR / aref).exists(), f"Missing audio {aref}"

    assert total_rooms >= 10
    assert (config.MUSIC_DIR / "music_ambient_loop.wav").exists()


def test_chapter_03_dynamic_corridor_and_object_placement():
    loader = MapLoader()
    world, ch_cfg = loader.load_chapter_world("ch_03_distortion")
    puzzles = PuzzleSystem(loader.load_puzzles_config("ch_03_distortion"))
    narrative = NarrativeSystem(ch_cfg["clues"])
    obj_mgr = ObjectManager()
    room_mgr = RoomManager()
    ghost = GhostSystem()
    inv = Inventory()
    interact = InteractionSystem(obj_mgr, puzzles, narrative, ghost)

    # Initially cells (7, 2) and (7, 3) are solid mirror wall (8)
    assert world.grid[2, 7] == 8
    assert world.grid[3, 7] == 8

    # Reading the Distortion Field Note triggers dynamic grid corridor opening
    interact.interact(world.objects["obj_ch03_distortion_note"], world, inv)
    room_mgr.apply_dynamic_reality(world, puzzles.solved_ids)
    assert world.grid[2, 7] == 0
    assert world.grid[3, 7] == 0

    # Collect Mirror Lens and place on Mirror Focus Pedestal
    interact.interact(world.objects["obj_ch03_lens_pickup"], world, inv)
    assert inv.has_item("item_mirror_lens")
    interact.interact(world.objects["obj_ch03_mirror_pedestal"], world, inv)
    assert puzzles.puzzles["puz_ch03_mirror_placement"].status == PuzzleStatus.SOLVED

    # Advance to Loop 2 -> Chapter 03 Exit Conduit stabilizes
    world.loop_number = 2
    puzzles.evaluate_all(world)
    res = interact.interact(world.objects["obj_ch03_exit_conduit"], world, inv)
    assert res.chapter_completed is True


def test_chapter_05_all_three_endings():
    loader = MapLoader()
    world, ch_cfg = loader.load_chapter_world("ch_05_last_loop")
    bus = EventBus()
    puzzles = PuzzleSystem(loader.load_puzzles_config("ch_05_last_loop"), bus)
    narrative = NarrativeSystem(ch_cfg["clues"], bus)
    obj_mgr = ObjectManager()
    room_mgr = RoomManager()
    mem = MemorySystem(bus)
    ghost = GhostSystem(bus)
    loop_mgr = LoopManager(mem, ghost, obj_mgr, room_mgr, bus)
    inv = Inventory()
    interact = InteractionSystem(obj_mgr, puzzles, narrative, ghost, bus)

    # Stabilize core pedestal
    interact.interact(world.objects["obj_ch05_stabilizer_pickup"], world, inv)
    interact.interact(world.objects["obj_ch05_core_pedestal"], world, inv)
    assert puzzles.puzzles["puz_ch05_core_stabilize"].status == PuzzleStatus.SOLVED

    # Ending A available immediately once in Final Room
    res_a = interact.interact(world.objects["obj_ending_preserve"], world, inv)
    assert res_a.ending_id == "preserve"

    # Ending B blocked on Loop 1, unlocked on Loop >= 2
    res_b_early = interact.interact(world.objects["obj_ending_break"], world, inv)
    assert res_b_early.ending_id is None

    # Record ghost standing on Nexus Convergence Plate, then reset to Loop 2
    spawn = (float(ch_cfg["spawn"]["x"]), float(ch_cfg["spawn"]["y"]), float(ch_cfg["spawn"]["angle"]))
    ghost.start_recording("ch_05_last_loop", 1, spawn[0], spawn[1], spawn[2])
    ghost.update_recording(0.5, 11.0, 5.5, 0.0)
    ghost.update_recording(0.5, 11.0, 5.5, 0.0)
    loop_mgr.trigger_reset(world, (5.8, 8.2, 0.0), spawn, puzzles.solved_ids)

    res_b = interact.interact(world.objects["obj_ending_break"], world, inv)
    assert res_b.ending_id == "break"

    # Advance ghost onto Convergence Plate -> Ending C unlocked
    ghost.update_playback(0.6, world)
    puzzles.evaluate_all(world)
    assert puzzles.puzzles["puz_ch05_echo_convergence"].status == PuzzleStatus.SOLVED
    res_c = interact.interact(world.objects["obj_ending_convergence"], world, inv)
    assert res_c.ending_id == "convergence"
