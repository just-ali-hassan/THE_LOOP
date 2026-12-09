"""Application entry point for THE LOOP — Reality Reset."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config  # noqa: E402
from assets.generate_assets import generate_all  # noqa: E402
from engine.game import LoopGame  # noqa: E402


def _ensure_offline_assets() -> None:
    """Verify required generated assets exist; regenerate cleanly if missing."""
    required = [
        config.TEXTURES_DIR / "wall_concrete.png",
        config.SPRITES_DIR / "sprite_ghost.png",
        config.SOUNDS_DIR / "sfx_reset.wav",
        config.MUSIC_DIR / "music_ambient_loop.wav",
    ]
    if any(not p.exists() for p in required):
        generate_all()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=config.GAME_TITLE)
    parser.add_argument(
        "--fps",
        action="store_true",
        help="Show the FPS overlay at startup (toggle any time with F3).",
    )
    parser.add_argument(
        "--uncapped",
        action="store_true",
        help="Disable the 60 FPS cap to measure raw renderer throughput.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Launch THE LOOP — Reality Reset."""
    args = _parse_args(argv)
    logger = config.configure_logging()
    try:
        _ensure_offline_assets()
        game = LoopGame(show_fps=args.fps, uncapped=args.uncapped)
        game.run()
        return 0
    except Exception as exc:
        logger.exception("Fatal startup/runtime error: %s", exc)
        print(f"THE LOOP encountered an unexpected error: {exc}", file=sys.stderr)
        print(f"See log for details: {config.LOG_FILE}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
