# THE LOOP — Reality Reset

A first-person 2.5D psychological mystery puzzle adventure built with Python 3, Pygame, NumPy, Pillow, and SQLite.

> **Complete 5-Chapter Build (Phases 1–10):** Chapters 01–05 (`01 — Awakening` through `05 — The Last Loop`), 15 interconnected rooms, 15 data-driven puzzles across all 6 puzzle types, custom NumPy-accelerated 2.5D raycaster, transient vs. persistent memory rules, Reality Reset transitions, timestamped Ghost replay, dynamic corridor shifts, 3 endings, clue journal, inventory, and atomic SQLite save/load.

## Installation & Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Offline Asset Generation

All wall textures, sprites, and audio WAV files are generated procedurally by `assets/generate_assets.py` (and automatically verified on launch in `main.py`). To regenerate assets manually:

```powershell
python assets/generate_assets.py
```

### Run the Game

```powershell
.\.venv\Scripts\python.exe main.py
```

Optional performance flags:
```powershell
.\.venv\Scripts\python.exe main.py --fps             # Start with FPS overlay enabled (toggle with F3)
.\.venv\Scripts\python.exe main.py --fps --uncapped  # Disable 60 FPS cap to measure raw hardware throughput
```

### Run Automated Tests

```powershell
.\.venv\Scripts\pytest.exe -q
```

## Controls

| Input | Action |
| :--- | :--- |
| `W / S` | Move forward / backward |
| `A / D` | Strafe left / right |
| `Mouse` (or `Left / Right Arrow`) | Look around |
| `E` | Interact / Inspect / Unlock / Place / Attune / Trigger Console |
| `F` | Toggle flashlight |
| `F3` | Toggle FPS / resolution overlay |
| `I` | Open / close Inventory |
| `J` | Open / close Investigation Journal |
| `ESC` | Pause menu / close active overlay |

## Chapters & Progression

- **01 — Awakening** (Reception, Central Hallway, Storage Vault, Observation Chamber): Learn controls, relays, keycard access, Memory Anchor persistence, and Ghost Sync Plate puzzle.
- **02 — The Forgotten** (Offices, Archive, Security): Security badge, Archive Memory Anchor, Ghost Echo Plate, and 8-second Timed Override puzzle.
- **03 — Distortion** (Changing Hallway, Mirror Room, Clock Room): Dynamic wall geometry folds open after inspecting the Distortion Log; place the Mirror Refraction Lens on the Focus Pedestal.
- **04 — The Experiment** (Laboratory, Control Room, Experiment Chamber): 3-stage containment switch sequence, Experiment Memory Anchor, and Ghost Chamber Plate.
- **05 — The Last Loop** (Core Chamber, Final Room): Place the Core Stabilizer and choose among **3 Endings** (`Ending A — Preserve the Continuum`, `Ending B — Shatter the Loop`, `Ending C — Echo Convergence`).

Use **Select Chapter** on the Main Menu to jump into any chapter directly or play straight through from Chapter 01.

## Configuration, Performance & Troubleshooting

- **Development Hardware**: Intel Core i5-1135G7 @ 2.40 GHz, Intel Iris Xe Graphics, 15.7 GB RAM, Windows 11 Pro (Python 3.11.9, Pygame 2.6.1, NumPy 2.4.6).
- **Measured Performance (1280×720)**: Default `RAY_RESOLUTION_SCALE = 0.5` renders 640 internal raycast columns and smooth-scales to 1280×720 (**74.6 FPS** headless benchmark); `Native (1.0x)` runs at **25.1 FPS**. Press `F3` (or launch with `--fps --uncapped`) to display live FPS and log periodic/session averages (`avg`, `min`, `1%low`, `max`) to stdout and `logs/the_loop.log`.
- **Settings**: User settings (`mouse_sensitivity`, `master_volume`, `music_volume`, `sfx_volume`, `effects_enabled`, `render_scale`, `fullscreen`) are saved to `saves/settings.json`.
- **Logs & Save Recovery**: Unexpected errors are logged to `logs/the_loop.log`. Damaged SQLite saves (`saves/the_loop.db`) are automatically backed up to `saves/the_loop.db.corrupt.<timestamp>.bak` and cleanly reinitialized.

## Documentation & Submission Artifacts

- [Architecture, UML Diagram & SQLite Schema](docs/architecture.md)
- [Asset Credits & Licensing](docs/asset_credits.md)
- [Live Demo Script](docs/demo_script.md)
- [Automated Test Report](docs/test_report.txt)
