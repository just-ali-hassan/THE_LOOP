"""Centralized configuration and constants for THE LOOP — Reality Reset."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Final

# Project root resolved from this file's location (independent of CWD)
PROJECT_ROOT: Final[Path] = Path(__file__).resolve().parent

ASSETS_DIR: Final[Path] = PROJECT_ROOT / "assets"
TEXTURES_DIR: Final[Path] = ASSETS_DIR / "textures"
SPRITES_DIR: Final[Path] = ASSETS_DIR / "sprites"
SOUNDS_DIR: Final[Path] = ASSETS_DIR / "sounds"
MUSIC_DIR: Final[Path] = ASSETS_DIR / "music"
FONTS_DIR: Final[Path] = ASSETS_DIR / "fonts"
DATA_DIR: Final[Path] = ASSETS_DIR / "data"

SAVES_DIR: Final[Path] = PROJECT_ROOT / "saves"
LOGS_DIR: Final[Path] = PROJECT_ROOT / "logs"
DEFAULT_DB_PATH: Final[Path] = SAVES_DIR / "the_loop.db"
SETTINGS_FILE: Final[Path] = SAVES_DIR / "settings.json"
LOG_FILE: Final[Path] = LOGS_DIR / "the_loop.log"

# Game metadata
GAME_TITLE: Final[str] = "THE LOOP — Reality Reset"
GAME_SUBTITLE: Final[str] = "Chapter 01: Awakening"
GAME_VERSION: Final[str] = "0.1.0"
SCHEMA_VERSION: Final[int] = 1

# Display & rendering
SCREEN_WIDTH: Final[int] = 1280
SCREEN_HEIGHT: Final[int] = 720
TARGET_FPS: Final[int] = 60
MAX_DELTA_TIME: Final[float] = 0.05  # Clamp dt after stalls
FIXED_TIMESTEP: Final[float] = 1.0 / 60.0

# Raycasting parameters
DEFAULT_FOV_DEG: Final[float] = 66.0
RAY_RESOLUTION_SCALE: Final[float] = 0.5  # 640 internal rays upscaled smoothly or 1.0 for native
MIN_RENDER_WIDTH: Final[int] = 640
MAX_RAY_DISTANCE: Final[float] = 24.0
WALL_TEXTURE_SIZE: Final[int] = 256
SPRITE_TEXTURE_SIZE: Final[int] = 256
FOG_START_DISTANCE: Final[float] = 2.5
FOG_END_DISTANCE: Final[float] = 11.5
AMBIENT_LIGHT_BASE: Final[float] = 0.34
FLASHLIGHT_RANGE: Final[float] = 8.5
FLASHLIGHT_INTENSITY: Final[float] = 0.85
FLASHLIGHT_CONE_COS: Final[float] = 0.88

# Player parameters
PLAYER_MOVE_SPEED: Final[float] = 3.2
PLAYER_STRAFE_SPEED: Final[float] = 2.7
PLAYER_RADIUS: Final[float] = 0.24
DEFAULT_MOUSE_SENSITIVITY: Final[float] = 0.0024
KEY_TURN_SPEED: Final[float] = 2.2  # Radians/sec fallback for arrow keys
INTERACT_DISTANCE: Final[float] = 2.2
INTERACT_COS_THRESHOLD: Final[float] = 0.82

# Ghost recording & replay
GHOST_SAMPLE_INTERVAL: Final[float] = 1.0 / 15.0  # 15 samples per second
GHOST_MAX_RECORDING_SECONDS: Final[float] = 180.0
GHOST_MAX_STORED_RECORDINGS: Final[int] = 10
GHOST_PLATE_TRIGGER_RADIUS: Final[float] = 0.65

# Visual palette (Section 3)
COLOR_BASE_DARK: Final[tuple[int, int, int]] = (16, 24, 32)       # #101820
COLOR_BASE_PANEL: Final[tuple[int, int, int]] = (28, 40, 51)      # #1C2833
COLOR_COOL_LIGHT: Final[tuple[int, int, int]] = (117, 185, 216)   # #75B9D8
COLOR_WARNING: Final[tuple[int, int, int]] = (197, 139, 104)      # #C58B68
COLOR_TEXT: Final[tuple[int, int, int]] = (228, 234, 240)         # #E4EAF0
COLOR_TEXT_MUTED: Final[tuple[int, int, int]] = (145, 163, 178)
COLOR_FOG: Final[tuple[int, int, int]] = (14, 20, 28)
COLOR_CEILING_TOP: Final[tuple[int, int, int]] = (12, 18, 25)
COLOR_CEILING_HORIZON: Final[tuple[int, int, int]] = (22, 31, 42)
COLOR_FLOOR_HORIZON: Final[tuple[int, int, int]] = (18, 25, 34)
COLOR_FLOOR_BOTTOM: Final[tuple[int, int, int]] = (28, 38, 48)
COLOR_SUCCESS: Final[tuple[int, int, int]] = (114, 196, 160)

# Audio defaults
DEFAULT_MASTER_VOLUME: Final[float] = 0.75
DEFAULT_MUSIC_VOLUME: Final[float] = 0.45
DEFAULT_SFX_VOLUME: Final[float] = 0.80

# Reset transition
RESET_TRANSITION_DURATION: Final[float] = 1.35


def configure_logging(log_path: Path = LOG_FILE, level: int = logging.INFO) -> logging.Logger:
    """Configure application logging to file and console."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("the_loop")
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.WARNING)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger
