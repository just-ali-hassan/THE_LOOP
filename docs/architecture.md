# Architecture Overview — THE LOOP

## Module Structure

```
THE_LOOP/
├── main.py                  # Minimal entry point, asset check, top-level error boundary
├── config.py                # Centralized constants, palette, paths, logging setup
├── engine/
│   ├── camera.py            # First-person camera plane vectors & view bob
│   ├── collision.py         # Circle-vs-grid sliding collision with corner push-out
│   ├── lighting.py          # Distance attenuation, directional flashlight cone, fog math
│   ├── raycasting.py        # Vectorized NumPy 2.5D DDA raycaster
│   ├── renderer.py          # Wall buffer blit, z-buffered sprites, ghost tint, vignette
│   └── game.py              # State machine (Menu/Playing/Paused/Journal/Inventory/Settings)
├── player/
│   ├── controller.py        # Clamped delta-time movement & mouse look
│   ├── inventory.py         # Transient vs persistent item inventory
│   └── interaction.py       # Ray/range object interactions & puzzle dispatch
├── world/
│   ├── world_state.py       # PersistencePolicy enum, GameObject, RoomDef, WorldState
│   ├── map_loader.py        # JSON loader for chapters, maps, rooms, objects, puzzles
│   ├── room_manager.py      # Room queries & deterministic Dynamic Reality rule engine
│   └── object_manager.py    # Door animation/grid sync, snapshots, LOS targeting
├── systems/
│   ├── event_bus.py         # Pub/sub EventBus preventing circular dependencies
│   ├── memory_system.py     # TRANSIENT vs PERSISTENT vs PROGRESS state enforcement
│   ├── loop_manager.py      # 6-step Reality Reset coordinator & transition state
│   ├── ghost_system.py      # 15 Hz timestamped recording, shortest-arc lerp, opt-in plates
│   ├── puzzle_system.py     # Reusable JSON engine (6 puzzle types)
│   └── narrative_system.py  # Clue registry, discovery timestamps, HUD toast queue
├── interface/
│   ├── hud.py               # Loop counter, room label, chronometer, reticle, prompts
│   ├── journal.py           # Investigation journal & evidence links
│   ├── inventory_ui.py      # Item cards, persistence badges, descriptions
│   ├── settings.py          # Persistent JSON settings & interactive overlay
│   └── menu.py              # Main menu, Pause menu, Credits, Chapter Complete modal
├── database/
│   ├── database.py          # SQLite connection, schema_meta versioning, corrupt backup
│   └── save_manager.py      # Transactional atomic save/load & field validation
├── assets/
│   ├── generate_assets.py   # Offline procedural texture, sprite, and WAV generator
│   └── data/                # chapters.json, rooms.json, objects.json, puzzles.json
└── tests/                   # pytest unit and integration suite
```

## Class & Dependency Flow

```
main.py ──▶ LoopGame (engine/game.py)
              ├── Renderer ──▶ Raycaster (NumPy DDA) + Lighting + Camera
              ├── PlayerController ──▶ collision.resolve_circle_grid_collision
              ├── InteractionSystem ──▶ ObjectManager / PuzzleSystem / NarrativeSystem / GhostSystem
              ├── LoopManager ──▶ MemorySystem + GhostSystem + ObjectManager + RoomManager
              ├── SaveManager ──▶ Database (SQLite WAL/Transactions + Schema Version)
              └── EventBus ◀── (pub/sub notifications across systems & audio/UI)
```

## State Persistence & Database Schema

World state is partitioned into three explicit policies (`PersistencePolicy`):
1. **Transient (`transient`)**: Ordinary switches, standard doors, and standard pickups. Reset to `initial_state` during Step 3 of `LoopManager.trigger_reset()`.
2. **Persistent (`persistent`)**: Tagged memory anchors (`obj_memory_anchor`) and persistent items. Captured in Step 2 and reapplied in Step 4; persisted in the SQLite `memories` table keyed by `(save_id, object_id)`.
3. **Progress (`progress`)**: Discovered clues (`clues`), solved persistent puzzles (`puzzle_progress`), and `progress_flags_json` in `save_games`.

### SQLite Tables (`config.SCHEMA_VERSION = 1`)
- `schema_meta(key, value)`
- `save_games(save_id, save_name, chapter_id, loop_number, player_x, player_y, player_angle, inventory_json, progress_flags_json, updated_at)`
- `memories(save_id, object_id, room_id, serialized_state)`
- `clues(save_id, clue_id, discovered, discovered_at)`
- `puzzle_progress(save_id, puzzle_id, status, completion_loop)`
- `ghost_recordings(save_id, recording_id, chapter_id, loop_number, recording_json, duration)`
