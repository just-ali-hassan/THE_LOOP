"""Timestamped ghost recording, shortest-arc interpolation, and opt-in playback."""

from __future__ import annotations

import json
import logging
import math
import uuid
from dataclasses import dataclass, field
from typing import Any

import config
from systems.event_bus import EventBus
from world.world_state import WorldState

logger = logging.getLogger("the_loop.ghost")


def wrap_angle(angle: float) -> float:
    """Wrap an angle in radians to [-pi, pi)."""
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def lerp_angle(a: float, b: float, t: float) -> float:
    """Shortest-arc angular interpolation between angles a and b."""
    diff = wrap_angle(b - a)
    return wrap_angle(a + diff * t)


@dataclass
class GhostSample:
    """Single timestamped sample of player pose and optional interaction events."""

    elapsed_time: float
    x: float
    y: float
    angle: float
    events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "t": round(self.elapsed_time, 4),
            "x": round(self.x, 4),
            "y": round(self.y, 4),
            "a": round(self.angle, 4),
            "events": list(self.events),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GhostSample":
        return cls(
            elapsed_time=float(data["t"]),
            x=float(data["x"]),
            y=float(data["y"]),
            angle=float(data["a"]),
            events=list(data.get("events", [])),
        )


@dataclass
class GhostRecording:
    """Complete timestamped recording of a loop run."""

    recording_id: str
    chapter_id: str
    loop_number: int
    samples: list[GhostSample] = field(default_factory=list)
    duration: float = 0.0

    def to_json(self) -> str:
        """Serialize recording to JSON."""
        return json.dumps(
            {
                "recording_id": self.recording_id,
                "chapter_id": self.chapter_id,
                "loop_number": self.loop_number,
                "duration": round(self.duration, 4),
                "samples": [s.to_dict() for s in self.samples],
            }
        )

    @classmethod
    def from_json(cls, raw: str) -> "GhostRecording":
        """Deserialize recording from JSON."""
        data = json.loads(raw)
        samples = [GhostSample.from_dict(s) for s in data.get("samples", [])]
        return cls(
            recording_id=str(data["recording_id"]),
            chapter_id=str(data["chapter_id"]),
            loop_number=int(data["loop_number"]),
            samples=samples,
            duration=float(data.get("duration", samples[-1].elapsed_time if samples else 0.0)),
        )


@dataclass
class GhostPose:
    """Interpolated runtime state of the replaying ghost."""

    x: float
    y: float
    angle: float
    active: bool = False
    blocked: bool = False
    playback_time: float = 0.0


class GhostSystem:
    """Records player loops at fixed intervals and replays a non-controlling ghost."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        sample_interval: float = config.GHOST_SAMPLE_INTERVAL,
        max_duration: float = config.GHOST_MAX_RECORDING_SECONDS,
        max_recordings: int = config.GHOST_MAX_STORED_RECORDINGS,
        loop_playback: bool = True,
    ) -> None:
        self.event_bus = event_bus
        self.sample_interval = sample_interval
        self.max_duration = max_duration
        self.max_recordings = max_recordings
        self.loop_playback = loop_playback

        self.recordings: list[GhostRecording] = []
        self.active_recording: GhostRecording | None = None

        self._recording_samples: list[GhostSample] = []
        self._pending_events: list[dict[str, Any]] = []
        self._record_elapsed: float = 0.0
        self._since_last_sample: float = 0.0

        self.pose = GhostPose(x=0.0, y=0.0, angle=0.0, active=False)
        self._next_event_idx: int = 0
        self._event_timeline: list[tuple[float, dict[str, Any]]] = []

    def start_recording(self, chapter_id: str, loop_number: int, x: float, y: float, angle: float) -> None:
        """Start a fresh recording for the current loop."""
        self._recording_samples = [
            GhostSample(elapsed_time=0.0, x=x, y=y, angle=wrap_angle(angle), events=[])
        ]
        self._pending_events.clear()
        self._record_elapsed = 0.0
        self._since_last_sample = 0.0
        self._current_chapter_id = chapter_id
        self._current_loop_number = loop_number

    def record_interaction(self, object_id: str, action: str = "interact") -> None:
        """Queue a meaningful interaction event to attach to the next sample."""
        self._pending_events.append({"object_id": object_id, "action": action})

    def update_recording(self, dt: float, x: float, y: float, angle: float) -> None:
        """Advance recording timer and capture a sample when interval elapses."""
        if not self._recording_samples:
            return
        if self._record_elapsed >= self.max_duration:
            return

        self._record_elapsed = min(self.max_duration, self._record_elapsed + dt)
        self._since_last_sample += dt

        if self._since_last_sample >= self.sample_interval or self._pending_events:
            # Clamp to avoid exceeding max_duration
            sample = GhostSample(
                elapsed_time=self._record_elapsed,
                x=x,
                y=y,
                angle=wrap_angle(angle),
                events=list(self._pending_events),
            )
            self._recording_samples.append(sample)
            self._pending_events.clear()
            self._since_last_sample = 0.0

    def finalize_recording(
        self,
        chapter_id: str,
        loop_number: int,
        x: float,
        y: float,
        angle: float,
    ) -> GhostRecording:
        """Finalize and store the current recording, enforcing storage limits."""
        if not self._recording_samples:
            self.start_recording(chapter_id, loop_number, x, y, angle)

        last = self._recording_samples[-1]
        if self._record_elapsed > last.elapsed_time or self._pending_events:
            self._recording_samples.append(
                GhostSample(
                    elapsed_time=self._record_elapsed,
                    x=x,
                    y=y,
                    angle=wrap_angle(angle),
                    events=list(self._pending_events),
                )
            )
            self._pending_events.clear()

        rec = GhostRecording(
            recording_id=f"rec_l{loop_number}_{uuid.uuid4().hex[:8]}",
            chapter_id=chapter_id,
            loop_number=loop_number,
            samples=list(self._recording_samples),
            duration=max(self._record_elapsed, self._recording_samples[-1].elapsed_time),
        )
        self.recordings.append(rec)
        if len(self.recordings) > self.max_recordings:
            self.recordings = self.recordings[-self.max_recordings :]

        if self.event_bus is not None:
            self.event_bus.emit(
                "ghost_recording_saved",
                recording_id=rec.recording_id,
                loop_number=loop_number,
                sample_count=len(rec.samples),
                duration=rec.duration,
            )
        return rec

    def select_recording_for_playback(self, recording: GhostRecording | None) -> None:
        """Activate a previous recording for ghost replay."""
        self.active_recording = recording
        self._event_timeline = []
        self._next_event_idx = 0
        if recording is None or not recording.samples:
            self.pose = GhostPose(x=0.0, y=0.0, angle=0.0, active=False)
            return

        for s in recording.samples:
            for ev in s.events:
                self._event_timeline.append((s.elapsed_time, ev))

        first = recording.samples[0]
        self.pose = GhostPose(
            x=first.x,
            y=first.y,
            angle=first.angle,
            active=True,
            blocked=False,
            playback_time=0.0,
        )

    def sample_at_time(self, recording: GhostRecording, query_time: float) -> tuple[float, float, float]:
        """Compute interpolated (x, y, angle) at a given elapsed timestamp."""
        samples = recording.samples
        if not samples:
            return 0.0, 0.0, 0.0
        if len(samples) == 1 or query_time <= samples[0].elapsed_time:
            s0 = samples[0]
            return s0.x, s0.y, s0.angle
        if query_time >= samples[-1].elapsed_time:
            sl = samples[-1]
            return sl.x, sl.y, sl.angle

        # Binary search for bracket
        lo, hi = 0, len(samples) - 1
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if samples[mid].elapsed_time <= query_time:
                lo = mid
            else:
                hi = mid

        s0, s1 = samples[lo], samples[hi]
        span = s1.elapsed_time - s0.elapsed_time
        if span <= 1e-6:
            return s1.x, s1.y, s1.angle
        alpha = (query_time - s0.elapsed_time) / span
        ix = s0.x + (s1.x - s0.x) * alpha
        iy = s0.y + (s1.y - s0.y) * alpha
        ia = lerp_angle(s0.angle, s1.angle, alpha)
        return ix, iy, ia

    def update_playback(self, dt: float, world: WorldState) -> None:
        """Advance ghost playback, enforce deterministic wall checks, and trigger opt-in plates."""
        if self.active_recording is None or not self.pose.active:
            return
        rec = self.active_recording
        if not rec.samples:
            return

        dur = max(rec.duration, rec.samples[-1].elapsed_time)
        new_time = self.pose.playback_time + dt

        if dur > 1e-4 and new_time > dur:
            if self.loop_playback:
                new_time = new_time % dur
                self._next_event_idx = 0
            else:
                new_time = dur

        self.pose.playback_time = new_time
        nx, ny, na = self.sample_at_time(rec, new_time)

        # Deterministic blocked-path rule:
        # Solid structural walls (tile not in {0, 5, 6}) block ghost motion cleanly.
        # Doors (5, 6) are spectrally traversable so closed transient doors don't softlock puzzles.
        if self._is_solid_masonry(world, nx, ny):
            self.pose.blocked = True
        else:
            self.pose.x = nx
            self.pose.y = ny
            self.pose.angle = na
            self.pose.blocked = False

        # Process opt-in recorded interaction events at or before playback_time
        while (
            self._next_event_idx < len(self._event_timeline)
            and self._event_timeline[self._next_event_idx][0] <= new_time
        ):
            _, ev = self._event_timeline[self._next_event_idx]
            self._next_event_idx += 1
            self._handle_ghost_event(world, ev)

        # Continuous opt-in pressure plate proximity check
        self._update_ghost_plates(world)

    @staticmethod
    def _is_solid_masonry(world: WorldState, x: float, y: float) -> bool:
        gx, gy = int(x), int(y)
        h, w = world.grid.shape
        if gx < 0 or gy < 0 or gx >= w or gy >= h:
            return True
        tile = int(world.grid[gy, gx])
        return tile not in (0, 5, 6)

    def _handle_ghost_event(self, world: WorldState, ev: dict[str, Any]) -> None:
        obj_id = str(ev.get("object_id", ""))
        obj = world.objects.get(obj_id)
        if obj is None:
            logger.debug("Ghost interaction target %r no longer exists; ignoring.", obj_id)
            return
        if not obj.ghost_interactable:
            # Opt-in only: ghost ignores non-opt-in objects
            return
        if obj.object_type == "switch":
            obj.current_state["active"] = True
        elif obj.object_type == "pressure_plate":
            obj.current_state["pressed_by_ghost"] = True

        if self.event_bus is not None:
            self.event_bus.emit("ghost_interaction", object_id=obj_id, action=ev.get("action", "interact"))

    def _update_ghost_plates(self, world: WorldState) -> None:
        for obj in world.objects.values():
            if obj.object_type != "pressure_plate" or not obj.ghost_interactable:
                continue
            dist = math.hypot(self.pose.x - obj.x, self.pose.y - obj.y)
            was_pressed = bool(obj.current_state.get("pressed_by_ghost", False))
            now_pressed = dist <= config.GHOST_PLATE_TRIGGER_RADIUS
            obj.current_state["pressed_by_ghost"] = now_pressed
            if now_pressed and not was_pressed and self.event_bus is not None:
                self.event_bus.emit("ghost_plate_pressed", object_id=obj.object_id)
            elif not now_pressed and was_pressed and self.event_bus is not None:
                self.event_bus.emit("ghost_plate_released", object_id=obj.object_id)

    def clear(self) -> None:
        """Clear all stored recordings and stop playback."""
        self.recordings.clear()
        self.active_recording = None
        self._recording_samples.clear()
        self._pending_events.clear()
        self.pose = GhostPose(x=0.0, y=0.0, angle=0.0, active=False)
