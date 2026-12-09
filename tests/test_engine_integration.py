"""Integration tests for raycasting, collision, and full Chapter 01 playthrough logic."""

from __future__ import annotations

import numpy as np

from engine.camera import Camera
from engine.collision import resolve_circle_grid_collision
from engine.raycasting import Raycaster
from player.interaction import InteractionSystem
from player.inventory import Inventory
from systems.puzzle_system import PuzzleStatus


def test_raycaster_casts_valid_depths_and_uvs(chapter1_bundle):
    world = chapter1_bundle["world"]
    cam = Camera(x=2.5, y=3.5, angle=0.0)
    rc = Raycaster(num_rays=320)
    res = rc.cast_rays(cam, world.grid)

    assert res.perp_dist.shape == (320,)
    assert np.all(np.isfinite(res.perp_dist))
    assert np.all(res.perp_dist > 0.0)
    assert np.all((res.tex_u >= 0.0) & (res.tex_u < 1.0))
    # Center ray looking East from x=2.5, y=3.5 hits door at x=6 -> distance ~3.5
    center_dist = float(res.perp_dist[160])
    assert 3.3 <= center_dist <= 3.7
    assert int(res.wall_id[160]) == 5


def test_collision_prevents_wall_penetration_and_corner_snag(chapter1_bundle):
    world = chapter1_bundle["world"]
    # Try moving straight north through Reception wall (y=1 is solid)
    nx, ny = resolve_circle_grid_collision(world.grid, 2.5, 2.3, 2.5, 0.5, 0.24)
    assert ny >= 2.24 - 1e-4

    # Try diagonal move into corner at (1, 2) -> slides along wall without entering solid cell
    cx, cy = resolve_circle_grid_collision(world.grid, 1.3, 2.3, 0.8, 1.8, 0.24)
    assert cx >= 1.24 - 1e-4
    assert cy >= 2.24 - 1e-4


def test_full_chapter_01_vertical_slice_playthrough(chapter1_bundle):
    """Verify full Chapter 01 loop: clues, keycard, relays, anchor, plate, reset, ghost, exit."""
    world = chapter1_bundle["world"]
    ch_cfg = chapter1_bundle["chapter_cfg"]
    obj_mgr = chapter1_bundle["object_manager"]
    room_mgr = chapter1_bundle["room_manager"]
    ghost_sys = chapter1_bundle["ghost_system"]
    puzzle_sys = chapter1_bundle["puzzle_system"]
    narrative_sys = chapter1_bundle["narrative_system"]
    loop_mgr = chapter1_bundle["loop_manager"]

    inv = Inventory()
    interact_sys = InteractionSystem(obj_mgr, puzzle_sys, narrative_sys, ghost_sys)
    spawn = (
        float(ch_cfg["spawn"]["x"]),
        float(ch_cfg["spawn"]["y"]),
        float(ch_cfg["spawn"]["angle"]),
    )

    # Loop 1: Read note, collect keycard, open door, solve relays, unlock storage, attune anchor
    assert interact_sys.interact(world.objects["obj_welcome_note"], world, inv).acted
    assert "clue_01_protocol" in narrative_sys.discovered

    assert interact_sys.interact(world.objects["obj_storage_keycard"], world, inv).acted
    assert inv.has_item("item_storage_keycard")

    assert interact_sys.interact(world.objects["door_rec_hall"], world, inv).acted
    assert world.objects["door_rec_hall"].current_state["open"] is True

    interact_sys.interact(world.objects["sw_relay_alpha"], world, inv)
    interact_sys.interact(world.objects["sw_relay_beta"], world, inv)
    assert puzzle_sys.puzzles["puz_relay_sequence"].status == PuzzleStatus.SOLVED

    interact_sys.interact(world.objects["door_hall_storage"], world, inv)
    assert world.objects["door_hall_storage"].current_state["locked"] is False

    interact_sys.interact(world.objects["obj_memory_anchor"], world, inv)
    assert world.objects["obj_memory_anchor"].current_state["attuned"] is True

    # Walk onto Sync Plate during Loop 1 recording so Ghost repeats it in Loop 2
    ghost_sys.update_recording(0.5, 2.5, 10.7, 0.0)
    ghost_sys.update_recording(0.5, 2.5, 10.7, 0.0)

    # Trigger Reset via Reset Console
    res_console = interact_sys.interact(world.objects["obj_reset_console"], world, inv)
    assert res_console.trigger_reset is True
    inv.reset_transient_items()
    puzzle_sys.reset_non_persistent_puzzles()
    loop_mgr.trigger_reset(world, (10.5, 11.2, 0.0), spawn, puzzle_sys.solved_ids)

    assert world.loop_number == 2
    assert not inv.has_item("item_storage_keycard")  # Transient item reset
    assert world.objects["obj_memory_anchor"].current_state["attuned"] is True  # Persistent kept
    assert world.objects["door_hall_obs"].current_state["locked"] is False  # Dynamic reality kept

    # Loop 2: Advance Ghost onto Sync Plate -> unlocks Exit Conduit in Observation Chamber
    ghost_sys.update_playback(0.6, world)
    puzzle_sys.evaluate_all(world)
    assert puzzle_sys.puzzles["puz_ghost_gate"].status == PuzzleStatus.SOLVED
    assert puzzle_sys.puzzles["puz_awakening_exit"].status == PuzzleStatus.SOLVED

    exit_res = interact_sys.interact(world.objects["obj_exit_conduit"], world, inv)
    assert exit_res.chapter_completed is True
    assert world.chapter_completed is True


def test_door_animation_opens_grid_passability(chapter1_bundle):
    world = chapter1_bundle["world"]
    obj_mgr = chapter1_bundle["object_manager"]
    door = world.objects["door_rec_hall"]
    gx, gy = int(door.extra["grid_x"]), int(door.extra["grid_y"])

    assert world.grid[gy, gx] == 5
    door.current_state["open"] = True
    for _ in range(20):
        obj_mgr.update_doors(world, 0.05)
    assert door.current_state["open_progress"] == 1.0
    assert world.grid[gy, gx] == 0


def test_headless_game_render_and_save_cycle(tmp_path, monkeypatch):
    """Smoke test LoopGame initialization, asset generation, 2.5D render, and save/load."""
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")

    from assets.generate_assets import generate_all
    from engine.game import GameMode, LoopGame

    generate_all()
    db_file = tmp_path / "smoke.db"
    game = LoopGame(db_path=db_file, headless=True)
    try:
        game.start_new_game("ch_01_awakening")
        assert game.mode == GameMode.PLAYING
        game._update_simulation(1.0 / 60.0)
        game._render()

        assert game.save_current_game(1) is True
        game.trigger_reality_reset()
        assert game.world.loop_number == 2
        assert game.ghost_system.pose.active is True

        assert game.load_saved_game(1) is True
        assert game.world.loop_number == 1
    finally:
        import pygame
        pygame.quit()



def test_headless_game_render_save_load_cycle(tmp_path, monkeypatch):
    """Verify full LoopGame initialization, 2.5D rendering, HUD, and SQLite save/load."""
    import pygame

    from assets.generate_assets import generate_all
    from engine.game import GameMode, LoopGame

    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    generate_all()

    game = LoopGame(db_path=tmp_path / "game.db", headless=True)
    try:
        assert game.mode == GameMode.MAIN_MENU
        game.start_new_game("ch_01_awakening")
        assert game.mode == GameMode.PLAYING

        game._update_simulation(0.016)
        game._render()
        assert game.screen.get_size() == (1280, 720)

        assert game.save_current_game(1) is True
        game.start_new_game("ch_01_awakening")
        assert game.load_saved_game(1) is True
        assert game.world is not None
        assert game.world.chapter_id == "ch_01_awakening"
    finally:
        pygame.quit()

