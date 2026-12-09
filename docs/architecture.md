# Architecture Overview — THE LOOP

## Module Structure

```
THE_LOOP/
├── main.py                  # Minimal entry point, CLI flags (--fps, --uncapped), error boundary
├── config.py                # Centralized constants, palette, paths, logging setup
├── engine/
│   ├── camera.py            # First-person camera plane vectors & view bob
│   ├── collision.py         # Circle-vs-grid sliding collision with corner push-out
│   ├── fps_monitor.py       # Rolling-window & session frame-time/FPS monitor
│   ├── lighting.py          # Distance attenuation, directional flashlight cone, fog math
│   ├── raycasting.py        # Vectorized NumPy 2.5D DDA raycaster
│   ├── renderer.py          # Wall buffer blit, z-buffered sprites, ghost tint, vignette
│   └── game.py              # State machine (Menus, Chapter Select, Playing, Overlays)
├── player/
│   ├── controller.py        # Clamped delta-time movement & mouse look
│   ├── inventory.py         # Transient vs persistent item inventory
│   └── interaction.py         # Ray/range interactions, pedestals, conduits, endings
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
│   └── menu.py              # Main menu, Chapter Select, Pause, Credits, Endings modal
├── database/
│   ├── database.py          # SQLite connection, schema_meta versioning, corrupt backup
│   └── save_manager.py      # Transactional atomic save/load & field validation
├── assets/
│   ├── generate_assets.py   # Offline procedural texture, sprite, and WAV generator
│   └── data/                # chapters.json, rooms.json, objects.json, puzzles.json
└── tests/                   # pytest unit and integration suite
```

## UML Class & System Diagram

```mermaid
classDiagram
    class LoopGame {
        +GameMode mode
        +bool show_fps
        +int fps_cap
        +start_new_game(chapter_id)
        +load_saved_game(save_id)
        +save_current_game(save_id)
        +trigger_reality_reset()
        +run()
    }

    class Renderer {
        +int render_w
        +int render_h
        +bool effects_enabled
        +load_textures(texture_map)
        +render_scene(target, camera, world, ...)
    }

    class Raycaster {
        +int num_rays
        +cast_rays(camera, grid) RaycastResult
    }

    class Camera {
        +float x
        +float y
        +float angle
        +float fov_deg
        +sync_from_player(...)
    }

    class FpsMonitor {
        +float current_fps
        +add_frame(frame_seconds) bool
        +window_stats() FpsStats
        +session_stats() FpsStats
    }

    class PlayerController {
        +float x
        +float y
        +float angle
        +bool flashlight_on
        +update(dt, fwd, strafe, turn, world) bool
    }

    class InteractionSystem {
        +get_prompt_for_target(target) str
        +interact(target, world, inventory) InteractionResult
    }

    class Inventory {
        +add_item(item)
        +remove_item(item_id) bool
        +reset_transient_items()
    }

    class WorldState {
        +str chapter_id
        +int loop_number
        +ndarray grid
        +dict rooms
        +dict objects
        +dict progress_flags
    }

    class ObjectManager {
        +reset_transient_objects(world)
        +export_persistent_states(world) dict
        +update_doors(world, dt)
        +find_target_object(world, px, py, angle) GameObject
    }

    class RoomManager {
        +get_room_at(world, x, y) RoomDef
        +apply_dynamic_reality(world, solved_puzzles) list
    }

    class LoopManager {
        +ResetTransitionState transition
        +trigger_reset(world, player_pose, spawn, solved) tuple
        +update_transition(dt)
    }

    class MemorySystem {
        +capture_persistent_snapshot(world, obj_mgr) MemorySnapshot
        +restore_transient_baseline(world, obj_mgr)
        +apply_persistent_snapshot(world, obj_mgr, snapshot)
    }

    class GhostSystem {
        +list recordings
        +GhostPose pose
        +start_recording(chapter_id, loop, x, y, angle)
        +update_recording(dt, x, y, angle)
        +finalize_recording(...) GhostRecording
        +update_playback(dt, world)
    }

    class PuzzleSystem {
        +dict puzzles
        +notify_switch_activated(switch_id, world) list
        +check_item_requirement(puzzle_id, items, world) PuzzleStatus
        +evaluate_all(world, items, dt) dict
    }

    class NarrativeSystem {
        +dict registry
        +dict discovered
        +discover_clue(clue_id, loop_number) bool
    }

    class SaveManager {
        +save_game(...)
        +load_game(save_id) LoadedSaveData
        +list_saves() list
    }

    class Database {
        +Path db_path
        +initialize() bool
        +session(immediate) Connection
        +backup_corrupt_db() Path
    }

    class EventBus {
        +subscribe(event_name, handler)
        +emit(event_name, payload) GameEvent
    }

    LoopGame --> Renderer
    LoopGame --> Camera
    LoopGame --> FpsMonitor
    LoopGame --> PlayerController
    LoopGame --> InteractionSystem
    LoopGame --> Inventory
    LoopGame --> WorldState
    LoopGame --> LoopManager
    LoopGame --> PuzzleSystem
    LoopGame --> NarrativeSystem
    LoopGame --> SaveManager
    LoopGame --> EventBus

    Renderer --> Raycaster
    Renderer --> Camera
    LoopManager --> MemorySystem
    LoopManager --> GhostSystem
    LoopManager --> ObjectManager
    LoopManager --> RoomManager
    InteractionSystem --> ObjectManager
    InteractionSystem --> PuzzleSystem
    InteractionSystem --> NarrativeSystem
    InteractionSystem --> GhostSystem
    SaveManager --> Database
    MemorySystem ..> EventBus
    GhostSystem ..> EventBus
    PuzzleSystem ..> EventBus
    NarrativeSystem ..> EventBus
```

## Chapter & Puzzle Progression (5 Chapters, 15 Rooms, 15 Puzzles)

| Chapter | Rooms | Key Mechanics & Puzzle Types |
| :--- | :--- | :--- |
| `01 — Awakening` | Reception, Central Hallway, Storage Vault, Observation Chamber (4) | `switch_sequence`, `item_requirement`, `ghost_triggered_plate`, `multi_loop_condition`, clock drift |
| `02 — The Forgotten` | Offices, Archive, Security (3) | `item_requirement`, `ghost_triggered_plate`, `timed_event`, `multi_loop_condition` |
| `03 — Distortion` | Changing Hallway, Mirror Room, Clock Room (3) | Dynamic grid corridor shift (`set_tiles`), `object_placement`, `multi_loop_condition` |
| `04 — The Experiment` | Laboratory, Control Room, Experiment Chamber (3) | 3-step `switch_sequence`, `ghost_triggered_plate`, `multi_loop_condition` |
| `05 — The Last Loop` | Core Chamber, Final Room (2) | `object_placement`, `ghost_triggered_plate`, 3 playable endings (`preserve`, `break`, `convergence`) |

## State Persistence & SQLite Database Schema

### Three-Tier State Persistence Policy (`PersistencePolicy`)

Every interactable object is keyed by a stable unique `object_id` (never by display name) and carries an explicit `PersistencePolicy`:

1. **Transient (`transient`)**: Ordinary switches (`obj_temp_breaker`), unlocked/closed door states (`door_rec_hall`), and standard tools (`item_storage_keycard`). Restored to `initial_state` from the chapter baseline during Step 3 of `LoopManager.trigger_reset()`.
2. **Persistent (`persistent`)**: Tagged memory anchors (`obj_memory_anchor`, `obj_ch02_archive_anchor`, `obj_ch04_exp_anchor`) and persistent items (`item_mirror_lens`, `item_core_stabilizer`). Captured before reset (Step 2), reapplied after baseline restoration (Step 4), and stored in the SQLite `memories` table.
3. **Progress (`progress`)**: Discovered clues (`clues`), solved persistent puzzles (`puzzle_progress`), and chapter/narrative flags (`progress_flags_json` in `save_games`). Preserved across both Reality Resets and application restarts.

### 6-Step Reality Reset Algorithm (`LoopManager.trigger_reset`)

1. Finalize and archive the current loop's timestamped ghost recording (`GhostSystem.finalize_recording`).
2. Capture all `PERSISTENT` / `PROGRESS` object states and `progress_flags` (`MemorySystem.capture_persistent_snapshot`).
3. Restore the chapter's baseline grid and reset all `TRANSIENT` objects and transient inventory items (`restore_transient_baseline`).
4. Reapply the preserved persistent object states and progress flags (`apply_persistent_snapshot`).
5. Increment `world.loop_number`, select the archived recording for ghost replay, and re-evaluate deterministic Dynamic Reality rules.
6. Play the reset transition overlay/audio and reposition the player at chapter spawn.

### SQLite Entity-Relationship Schema (`config.SCHEMA_VERSION = 1`)

```mermaid
erDiagram
    schema_meta {
        TEXT key PK
        TEXT value
    }
    save_games {
        INTEGER save_id PK
        TEXT save_name
        TEXT chapter_id
        INTEGER loop_number
        REAL player_x
        REAL player_y
        REAL player_angle
        TEXT inventory_json
        TEXT progress_flags_json
        TEXT updated_at
    }
    memories {
        INTEGER save_id PK, FK
        TEXT object_id PK
        TEXT room_id
        TEXT serialized_state
    }
    clues {
        INTEGER save_id PK, FK
        TEXT clue_id PK
        INTEGER discovered
        TEXT discovered_at
    }
    puzzle_progress {
        INTEGER save_id PK, FK
        TEXT puzzle_id PK
        TEXT status
        INTEGER completion_loop
    }
    ghost_recordings {
        INTEGER save_id PK, FK
        TEXT recording_id PK
        TEXT chapter_id
        INTEGER loop_number
        TEXT recording_json
        REAL duration
    }

    save_games ||--o{ memories : "ON DELETE CASCADE"
    save_games ||--o{ clues : "ON DELETE CASCADE"
    save_games ||--o{ puzzle_progress : "ON DELETE CASCADE"
    save_games ||--o{ ghost_recordings : "ON DELETE CASCADE"
```

### Atomicity, Versioning & Corruption Recovery

- **Atomic Writes**: `SaveManager.save_game()` wraps all upserts and child-table replacements inside a single `BEGIN IMMEDIATE` SQLite transaction (`Database.session(immediate=True)`), committing only if every table succeeds and rolling back otherwise.
- **Schema Versioning**: `schema_meta` stores `schema_version = 1`. Databases created by an incompatible newer version raise `DatabaseError` during validation rather than silently corrupting state.
- **Corruption Recovery**: `Database.initialize()` runs `PRAGMA quick_check` and `SaveManager.load_game()` validates numeric coordinates, loop bounds, and JSON payloads. If a save database is damaged or incompatible, it is backed up to `saves/the_loop.db.corrupt.<UTC_TIMESTAMP>.bak`, cleanly reinitialized, and surfaced as a banner on the Main Menu instead of crashing.
