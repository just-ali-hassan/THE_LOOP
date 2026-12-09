"""Tests for the FPS monitor used by the optional overlay and performance log."""

from __future__ import annotations

import pytest

from engine.fps_monitor import FpsMonitor


def test_fps_stats_average_min_and_one_percent_low():
    mon = FpsMonitor(window_frames=1000, log_interval=999.0)
    for _ in range(99):
        mon.add_frame(1 / 100)  # 100 FPS frames
    mon.add_frame(1 / 20)  # one 20 FPS hitch

    stats = mon.session_stats()
    assert stats.frames == 100
    assert stats.max_fps == pytest.approx(100.0)
    assert stats.min_fps == pytest.approx(20.0)
    assert stats.low_1pct_fps == pytest.approx(20.0)
    assert 90.0 < stats.avg_fps < 100.0


def test_periodic_log_trigger_and_ignores_invalid_frames():
    mon = FpsMonitor(log_interval=1.0)
    assert mon.add_frame(0.0) is False
    assert mon.add_frame(-0.1) is False
    due = [mon.add_frame(0.25) for _ in range(4)]
    assert due == [False, False, False, True]
    assert mon.current_fps == pytest.approx(4.0)


def test_empty_monitor_reports_zero():
    stats = FpsMonitor().session_stats()
    assert stats.frames == 0
    assert stats.avg_fps == 0.0
