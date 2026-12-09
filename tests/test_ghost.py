"""Tests for timestamped ghost recording, angle-aware interpolation, and opt-in plates."""

from __future__ import annotations

import math

import pytest

from systems.ghost_system import GhostRecording, GhostSample, GhostSystem, lerp_angle


def test_shortest_arc_angle_interpolation():
    # Crossing +/- pi boundary should interpolate through pi (~3.14159), not 0
    mid = lerp_angle(3.0, -3.0, 0.5)
    assert math.isclose(abs(mid), math.pi, abs_tol=1e-4)

    # Crossing 0 / 2pi seam clockwise and counter-clockwise must take short arc
    cw = lerp_angle(6.20, 0.10, 0.5) % math.tau
    assert cw < 0.20 or cw > 6.10
    ccw = lerp_angle(0.10, 6.20, 0.5) % math.tau
    assert ccw < 0.20 or ccw > 6.10


def test_controlled_sampling_rate_and_caps():
    ghost = GhostSystem(sample_interval=0.1, max_duration=1.0, max_recordings=2)
    ghost.start_recording("ch_01_awakening", 1, 2.5, 3.5, 0.0)

    # 10 tiny steps of 0.02s = 0.20s -> should only emit ~2 interval samples + initial = 3
    for i in range(10):
        ghost.update_recording(0.02, 2.5 + i * 0.1, 3.5, 0.0)
    rec1 = ghost.finalize_recording("ch_01_awakening", 1, 3.5, 3.5, 0.0)
    assert len(rec1.samples) <= 5

    # Max stored recordings cap
    for loop_idx in (2, 3):
        ghost.start_recording("ch_01_awakening", loop_idx, 2.5, 3.5, 0.0)
        ghost.update_recording(0.5, 3.0, 3.5, 0.0)
        ghost.finalize_recording("ch_01_awakening", loop_idx, 3.0, 3.5, 0.0)
    assert len(ghost.recordings) == 2
    assert [r.loop_number for r in ghost.recordings] == [2, 3]


def test_ghost_json_round_trip_and_interpolation():
    rec = GhostRecording(
        recording_id="rec_test",
        chapter_id="ch_01_awakening",
        loop_number=1,
        duration=2.0,
        samples=[
            GhostSample(0.0, 2.0, 3.0, 0.0),
            GhostSample(2.0, 6.0, 5.0, 1.0),
        ],
    )
    restored = GhostRecording.from_json(rec.to_json())
    ghost = GhostSystem()
    x, y, a = ghost.sample_at_time(restored, 1.0)
    assert x == pytest.approx(4.0, abs=1e-3)
    assert y == pytest.approx(4.0, abs=1e-3)
    assert a == pytest.approx(0.5, abs=1e-3)


def test_ghost_opt_in_plate_and_blocked_or_missing_targets(chapter1_bundle):
    world = chapter1_bundle["world"]
    ghost = chapter1_bundle["ghost_system"]
    plate = world.objects["plate_ghost_sync"]
    breaker = world.objects["obj_temp_breaker"]

    # Recording includes an interaction with a non-opt-in breaker AND missing object AND moving onto plate
    rec = GhostRecording(
        recording_id="rec_plate",
        chapter_id="ch_01_awakening",
        loop_number=1,
        duration=2.0,
        samples=[
            GhostSample(0.0, 2.5, 9.5, 0.0, events=[{"object_id": "obj_temp_breaker", "action": "interact"}]),
            GhostSample(0.5, 2.5, 10.7, 0.0, events=[{"object_id": "nonexistent_obj", "action": "interact"}]),
            GhostSample(0.9, 2.5, 10.7, 0.0),
            GhostSample(1.5, 0.5, 0.5, 0.0),  # Inside solid wall cell (0,0) -> should deterministically block
            GhostSample(2.0, 4.5, 10.7, 0.0),
        ],
    )
    ghost.select_recording_for_playback(rec)

    # At t=0.6s, ghost is on plate_ghost_sync (2.5, 10.7); breaker must stay False (opt-in only)
    ghost.update_playback(0.6, world)
    assert breaker.current_state["active"] is False
    assert plate.current_state["pressed_by_ghost"] is True

    # At t=1.5s, sample is inside solid wall (0, 0); ghost blocks cleanly without jumping into wall
    ghost.update_playback(0.9, world)
    assert ghost.pose.blocked is True
    assert ghost.pose.x > 1.0

    # At t=2.0s, ghost moves off plate to (4.5, 10.7) -> plate releases
    ghost.update_playback(0.5, world)
    assert ghost.pose.blocked is False
    assert plate.current_state["pressed_by_ghost"] is False
