# THE LOOP — Reality Reset

A first-person 2.5D psychological mystery puzzle adventure built with Python 3, Pygame, NumPy, Pillow, and SQLite.

> **Current Build:** Phase 1–8 Vertical Slice (**Chapter 01: Awakening** — 4 connected rooms, custom NumPy-accelerated 2.5D raycaster, transient vs. persistent memory rules, Reality Reset transitions, timestamped Ghost replay & sync-plate puzzle, reusable JSON puzzle engine, clue journal, inventory, and atomic SQLite save/load).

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
python main.py
```

### Run Automated Tests

```powershell
pytest -q
```

## Controls

| Input | Action |
| :--- | :--- |
| `W / S` | Move forward / backward |
| `A / D` | Strafe left / right |
| `Mouse` (or `Left / Right Arrow`) | Look around |
| `E` | Interact / Inspect / Unlock / Attune / Trigger Console |
| `F` | Toggle flashlight |
| `I` | Open / close Inventory |
| `J` | Open / close Investigation Journal |
| `ESC` | Pause menu / close active overlay |

## Chapter 01 Walkthrough (Vertical Slice Demo)

1. **Reception (`room_01_reception`)**: Read the **Facility Directive Log** (`E`), inspect/toggle the transient **Desk Circuit Breaker**, pick up the **Storage Keycard**, and open the **Reception Corridor Door**.
2. **Central Hallway (`room_02_hallway`)**: Flip **Relay Alpha** then **Relay Beta** (`switch_sequence` puzzle) to unseal the **Observation Chamber Door**.
3. **Storage Vault (`room_03_storage`)**: Unlock the **Storage Vault Door** with the Keycard (`item_requirement` puzzle). Attune the **Chronos Memory Anchor** (`persistent` memory object). Stand on the **Sync Pressure Plate** for ~3 seconds so your loop recording captures you holding it.
4. **Reality Reset**: Return to the **Reality Reset Console** in the South Hallway and press `E`. Watch the reset transition increment `LOOP 02`. Ordinary fixtures and doors reset, while your attuned **Memory Anchor**, **Journal Clues**, and solved **Relay/Storage** progress survive.
5. **Observation Chamber (`room_04_observation`)**: Enter Observation while your translucent **Ghost Echo** replays Loop 01 onto the Storage Sync Plate (`ghost_triggered_plate` puzzle). Once `Loop >= 2`, the Memory Anchor is attuned, and the Ghost depresses the Sync Plate, activate the **Sector A Exit Conduit** (`multi_loop_condition` puzzle) to complete Chapter 01.

## Configuration & Troubleshooting

- **Settings**: User settings (`mouse_sensitivity`, `master_volume`, `music_volume`, `sfx_volume`, `effects_enabled`, `render_scale`, `fullscreen`) are saved to `saves/settings.json`.
- **Performance**: Default `RAY_RESOLUTION_SCALE = 0.5` renders 640 internal raycast columns and smooth-scales to 1280×720 (~74 FPS measured on Python 3.11 / Windows). In **Settings**, you can switch **Render Resolution Scale** to `Native (1.0x)` (~25 FPS) or toggle **Visual Effects (Fog/Vignette)**.
- **Logs & Save Recovery**: Unexpected errors are logged to `logs/the_loop.log`. Damaged SQLite saves (`saves/the_loop.db`) are automatically backed up to `saves/the_loop.db.corrupt.<timestamp>.bak` and cleanly reinitialized.

## Scope & Deferred Expansion (Post-Vertical Slice)

This build delivers the complete **Phase 1–8 Vertical Slice** for Chapter 01 (Awakening). The following Phase 9–10 expansion items are structured in JSON/architecture for future addition and not yet populated with full content:
- Chapters 02–05 (`02 — The Forgotten`, `03 — Distortion`, `04 — The Experiment`, `05 — The Last Loop`) and multi-ending narrative branches.
- Standalone binary packaging (`PyInstaller`) and formal hardware profiling table.
