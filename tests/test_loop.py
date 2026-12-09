"""Tests for LoopManager 6-step reset algorithm and dynamic reality."""

from __future__ import annotations


def test_reset_algorithm_increments_loop_preserves_memory_and_spawns_ghost(chapter1_bundle):
    world = chapter1_bundle["world"]
    ch_cfg = chapter1_bundle["chapter_cfg"]
    obj_mgr = chapter1_bundle["object_manager"]
    room_mgr = chapter1_bundle["room_manager"]
    ghost_sys = chapter1_bundle["ghost_system"]
    puzzle_sys = chapter1_bundle["puzzle_system"]
    narrative_sys = chapter1_bundle["narrative_system"]
    loop_mgr = chapter1_bundle["loop_manager"]

    spawn = (
        float(ch_cfg["spawn"]["x"]),
        float(ch_cfg["spawn"]["y"]),
        float(ch_cfg["spawn"]["angle"]),
    )

    # Simulate Loop 1 actions: read clue, flip transient switch, attune memory anchor, move
    narrative_sys.discover_clue("clue_01_protocol", loop_number=1)
    world.objects["obj_temp_breaker"].current_state["active"] = True
    world.objects["obj_memory_anchor"].current_state["attuned"] = True
    ghost_sys.update_recording(0.2, 4.0, 3.5, 0.5)
    ghost_sys.update_recording(0.2, 5.5, 3.5, 0.0)

    # Trigger Reset 1 -> Loop 2
    nx, ny, na = loop_mgr.trigger_reset(
        world=world,
        player_pose=(10.5, 11.0, 1.5),
        chapter_spawn=spawn,
        solved_puzzles=puzzle_sys.solved_ids,
    )

    assert (nx, ny, na) == spawn
    assert world.loop_number == 2
    assert world.objects["obj_temp_breaker"].current_state["active"] is False
    assert world.objects["obj_memory_anchor"].current_state["attuned"] is True
    assert "clue_01_protocol" in narrative_sys.discovered
    assert ghost_sys.pose.active is True
    assert len(ghost_sys.recordings) == 1

    # Dynamic reality: clock drifts on loop >= 2
    room_mgr.apply_dynamic_reality(world, puzzle_sys.solved_ids)
    assert world.objects["obj_anomaly_clock"].current_state["state"] == "drift"
    assert obj_mgr.get_object(world, "obj_anomaly_clock").active_sprite() == "sprite_clock_drift.png"


def test_repeated_resets_with_active_ghost_remain_stable(chapter1_bundle):
    world = chapter1_bundle["world"]
    ch_cfg = chapter1_bundle["chapter_cfg"]
    ghost_sys = chapter1_bundle["ghost_system"]
    puzzle_sys = chapter1_bundle["puzzle_system"]
    loop_mgr = chapter1_bundle["loop_manager"]

    spawn = (
        float(ch_cfg["spawn"]["x"]),
        float(ch_cfg["spawn"]["y"]),
        float(ch_cfg["spawn"]["angle"]),
    )

    for expected_loop in (2, 3, 4):
        ghost_sys.update_recording(0.15, 3.0, 3.5, 0.2)
        ghost_sys.update_playback(0.1, world)
        loop_mgr.trigger_reset(world, (3.0, 3.5, 0.2), spawn, puzzle_sys.solved_ids)
        assert world.loop_number == expected_loop
        assert ghost_sys.pose.active is True
