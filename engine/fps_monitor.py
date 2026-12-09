"""Frame-time sampling for the optional FPS overlay and performance logging."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class FpsStats:
    """Summary of sampled frame times."""

    frames: int
    avg_fps: float
    min_fps: float
    max_fps: float
    low_1pct_fps: float
    avg_frame_ms: float


class FpsMonitor:
    """Tracks frame times over a rolling window plus whole-session totals.

    Uses raw (unclamped) frame durations so reported FPS reflects real hardware.
    """

    def __init__(self, window_frames: int = 120, log_interval: float = 10.0) -> None:
        self.window: deque[float] = deque(maxlen=window_frames)
        self.session_times: list[float] = []
        self.log_interval = log_interval
        self._since_log = 0.0

    def add_frame(self, frame_seconds: float) -> bool:
        """Record one frame. Returns True when a periodic log is due."""
        if frame_seconds <= 0.0:
            return False
        self.window.append(frame_seconds)
        self.session_times.append(frame_seconds)
        self._since_log += frame_seconds
        if self._since_log >= self.log_interval:
            self._since_log = 0.0
            return True
        return False

    @property
    def current_fps(self) -> float:
        """Average FPS over the rolling window."""
        if not self.window:
            return 0.0
        return len(self.window) / sum(self.window)

    def window_stats(self) -> FpsStats:
        return self._stats(list(self.window))

    def session_stats(self) -> FpsStats:
        return self._stats(self.session_times)

    def reset_session(self) -> None:
        self.session_times.clear()
        self.window.clear()
        self._since_log = 0.0

    @staticmethod
    def _stats(times: list[float]) -> FpsStats:
        if not times:
            return FpsStats(0, 0.0, 0.0, 0.0, 0.0, 0.0)
        total = sum(times)
        ordered = sorted(times, reverse=True)  # slowest frames first
        worst_n = max(1, len(ordered) // 100)
        worst_avg = sum(ordered[:worst_n]) / worst_n
        return FpsStats(
            frames=len(times),
            avg_fps=len(times) / total,
            min_fps=1.0 / max(times),
            max_fps=1.0 / min(times),
            low_1pct_fps=1.0 / worst_avg,
            avg_frame_ms=total / len(times) * 1000.0,
        )

    @staticmethod
    def format(stats: FpsStats, label: str = "") -> str:
        prefix = f"{label} " if label else ""
        return (
            f"{prefix}frames={stats.frames} avg={stats.avg_fps:.1f} FPS "
            f"({stats.avg_frame_ms:.2f} ms) min={stats.min_fps:.1f} "
            f"1%low={stats.low_1pct_fps:.1f} max={stats.max_fps:.1f}"
        )
