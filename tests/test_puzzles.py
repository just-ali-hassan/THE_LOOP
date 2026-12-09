"""Tests for all 6 reusable JSON puzzle types."""

from __future__ import annotations

from systems.puzzle_system import PuzzleStatus, PuzzleSystem


def test_switch_sequence_puzzle(chapter1_bundle):
    world = chapter1_bundle["world"]
    puzzle_sys: PuzzleSystem = chapter1_bundle["puzzle_system"]

    # Wrong order first (beta before alpha) does not solve
    puzzle_sys.notify_switch_activated("sw_relay_beta", world)
    assert puzzle_sys.puzzles["puz_relay_sequence"].status == PuzzleStatus.UNSOLVED

    # Correct order (alpha -> beta) solves and sets progress flag
    solved = puzzle_sys.notify_switch_activated("sw_relay_alpha", world)
    assert solved == []
    solved = puzzle_sys.notify_switch_activated("sw_relay_beta", world)
    assert solved == ["puz_relay_sequence"]
    assert world.progress_flags["relay_powered"] is True


def test_item_requirement_puzzle(chapter1_bundle):
    world = chapter1_bundle["world"]
    puzzle_sys: PuzzleSystem = chapter1_bundle["puzzle_system"]

    assert puzzle_sys.check_item_requirement("puz_storage_unlock", set(), world) == PuzzleStatus.UNSOLVED
    status = puzzle_sys.check_item_requirement(
        "puz_storage_unlock", {"item_storage_keycard"}, world
    )
    assert status == PuzzleStatus.SOLVED
    assert world.progress_flags["storage_unlocked"] is True


def test_ghost_triggered_plate_and_multi_loop_condition(chapter1_bundle):
    world = chapter1_bundle["world"]
    puzzle_sys: PuzzleSystem = chapter1_bundle["puzzle_system"]
    plate = world.objects["plate_ghost_sync"]
    anchor = world.objects["obj_memory_anchor"]

    # Player alone on plate does NOT solve ghost_triggered_plate
    plate.current_state["pressed"] = True
    puzzle_sys.evaluate_all(world)
    assert puzzle_sys.puzzles["puz_ghost_gate"].status == PuzzleStatus.UNSOLVED

    # Ghost on plate solves puz_ghost_gate, but Loop 1 still blocks multi_loop_condition
    plate.current_state["pressed_by_ghost"] = True
    anchor.current_state["attuned"] = True
    puzzle_sys.evaluate_all(world)
    assert puzzle_sys.puzzles["puz_ghost_gate"].status == PuzzleStatus.SOLVED
    assert puzzle_sys.puzzles["puz_awakening_exit"].status == PuzzleStatus.UNSOLVED

    # On Loop 2 with anchor attuned and ghost plate active -> multi_loop_condition solves!
    world.loop_number = 2
    puzzle_sys.evaluate_all(world)
    assert puzzle_sys.puzzles["puz_awakening_exit"].status == PuzzleStatus.SOLVED


def test_object_placement_and_timed_event_puzzles(chapter1_bundle):
    world = chapter1_bundle["world"]
    extra_defs = [
        {
            "puzzle_id": "puz_place_test",
            "title": "Pedestal Placement",
            "puzzle_type": "object_placement",
            "target_object_id": "obj_memory_anchor",
            "placed_item_id": "item_prism",
            "unlock_flag": "prism_placed",
        },
        {
            "puzzle_id": "puz_timed_test",
            "title": "Timed Conduit",
            "puzzle_type": "timed_event",
            "trigger_object_id": "sw_relay_alpha",
            "goal_object_id": "sw_relay_beta",
            "goal_state_key": "active",
            "goal_state_value": True,
            "time_limit": 2.0,
            "unlock_flag": "timed_ok",
        },
    ]
    ps = PuzzleSystem(extra_defs)

    # Object placement
    ps.evaluate_all(world)
    assert ps.puzzles["puz_place_test"].status == PuzzleStatus.UNSOLVED
    world.objects["obj_memory_anchor"].current_state["placed_item_id"] = "item_prism"
    ps.evaluate_all(world)
    assert ps.puzzles["puz_place_test"].status == PuzzleStatus.SOLVED

    # Timed event expires if timeout exceeded, succeeds within limit
    ps.notify_switch_activated("sw_relay_alpha", world)
    ps.evaluate_all(world, dt=2.5)  # Expired!
    world.objects["sw_relay_beta"].current_state["active"] = True
    ps.evaluate_all(world, dt=0.1)
    assert ps.puzzles["puz_timed_test"].status == PuzzleStatus.UNSOLVED

    world.objects["sw_relay_beta"].current_state["active"] = False
    ps.notify_switch_activated("sw_relay_alpha", world)
    world.objects["sw_relay_beta"].current_state["active"] = True
    ps.evaluate_all(world, dt=0.5)
    assert ps.puzzles["puz_timed_test"].status == PuzzleStatus.SOLVED
