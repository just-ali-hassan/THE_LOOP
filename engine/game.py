"""Main game coordinator managing state machine, simulation loop, audio, and UI."""

from __future__ import annotations

import logging
from enum import Enum, auto
from pathlib import Path
from typing import Any

import pygame

import config
from database.database import Database
from database.save_manager import LoadedSaveData, SaveManager
from engine.camera import Camera
from engine.fps_monitor import FpsMonitor
from engine.renderer import Renderer
from interface.hud import HUD
from interface.inventory_ui import InventoryUI
from interface.journal import JournalUI
from interface.menu import InfoOverlay, MenuScreen
from interface.settings import GameSettings, SettingsOverlay
from player.controller import PlayerController
from player.interaction import InteractionSystem
from player.inventory import Inventory
from systems.event_bus import EventBus
from systems.ghost_system import GhostSystem
from systems.loop_manager import LoopManager
from systems.memory_system import MemorySystem
from systems.narrative_system import NarrativeSystem
from systems.puzzle_system import PuzzleSystem
from world.map_loader import MapLoader
from world.object_manager import ObjectManager
from world.room_manager import RoomManager
from world.world_state import WorldState

logger = logging.getLogger("the_loop.game")


class GameMode(Enum):
    """Top-level UI and simulation modes."""

    MAIN_MENU = auto()
    CHAPTER_SELECT = auto()
    PLAYING = auto()
    PAUSED = auto()
    JOURNAL = auto()
    INVENTORY = auto()
    SETTINGS = auto()
    CREDITS = auto()
    CHAPTER_COMPLETE = auto()


class AudioManager:
    """Graceful offline SFX and ambient loop player."""

    def __init__(self, settings: GameSettings) -> None:
        self.settings = settings
        self.enabled = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
        except Exception as exc:
            logger.warning("Audio mixer unavailable (%s); continuing silently.", exc)

    def start_ambient(self) -> None:
        if not self.enabled:
            return
        music_path = config.MUSIC_DIR / "music_ambient_loop.wav"
        if not music_path.exists():
            return
        try:
            pygame.mixer.music.load(str(music_path))
            self.apply_volumes()
            pygame.mixer.music.play(loops=-1)
        except Exception as exc:
            logger.warning("Failed starting ambient loop: %s", exc)

    def apply_volumes(self) -> None:
        if not self.enabled:
            return
        m_vol = self.settings.master_volume * self.settings.music_volume
        s_vol = self.settings.master_volume * self.settings.sfx_volume
        try:
            pygame.mixer.music.set_volume(m_vol)
            for snd in self._sounds.values():
                snd.set_volume(s_vol)
        except Exception:
            pass

    def play_sfx(self, filename: str | None) -> None:
        if not self.enabled or not filename:
            return
        if filename not in self._sounds:
            path = config.SOUNDS_DIR / filename
            if not path.exists():
                return
            try:
                self._sounds[filename] = pygame.mixer.Sound(str(path))
            except Exception as exc:
                logger.warning("Failed loading SFX %s: %s", path, exc)
                return
        snd = self._sounds[filename]
        snd.set_volume(self.settings.master_volume * self.settings.sfx_volume)
        snd.play()


class LoopGame:
    """Top-level desktop application encapsulating all subsystems."""

    def __init__(
        self,
        db_path: Path | None = None,
        headless: bool = False,
        show_fps: bool = False,
        uncapped: bool = False,
    ) -> None:
        self.logger = config.configure_logging()
        self.settings = GameSettings.load()
        self.headless = headless
        self.show_fps = show_fps
        self.fps_cap = 0 if uncapped else config.TARGET_FPS
        self.fps_monitor = FpsMonitor()

        pygame.init()
        flags = pygame.RESIZABLE
        if self.settings.fullscreen and not headless:
            flags |= pygame.FULLSCREEN
        if headless:
            flags = pygame.HIDDEN

        self.screen = pygame.display.set_mode(
            (config.SCREEN_WIDTH, config.SCREEN_HEIGHT), flags
        )
        pygame.display.set_caption(config.GAME_TITLE)
        self.clock = pygame.time.Clock()
        self.running = True

        # Fonts (built-in Pygame default font for 100% offline portability)
        self.font_title = pygame.font.Font(None, 44)
        self.font_lg = pygame.font.Font(None, 30)
        self.font_md = pygame.font.Font(None, 23)
        self.font_sm = pygame.font.Font(None, 18)

        # Persistence & data loading
        self.db = Database(db_path)
        self.save_manager = SaveManager(self.db)
        self.map_loader = MapLoader()
        self.audio = AudioManager(self.settings)

        # Renderer & UI
        self.renderer = Renderer(
            config.SCREEN_WIDTH, config.SCREEN_HEIGHT, self.settings.render_scale
        )
        self.renderer.effects_enabled = self.settings.effects_enabled
        self.hud = HUD()
        self.journal_ui = JournalUI()
        self.inventory_ui = InventoryUI()
        self.settings_overlay = SettingsOverlay(self.settings)

        self.main_menu = MenuScreen(
            "THE LOOP",
            "REALITY RESET  •  PSYCHOLOGICAL MYSTERY",
            [
                ("new_game", "New Game"),
                ("continue", "Continue"),
                ("chapter_select", "Select Chapter"),
                ("settings", "Settings"),
                ("credits", "Credits"),
                ("quit", "Quit"),
            ],
        )
        chapters_dict = self.map_loader.load_chapters()
        chapter_items = [(cid, ch["title"]) for cid, ch in chapters_dict.items()]
        chapter_items.append(("back", "Back"))
        self.chapter_menu = MenuScreen(
            "SELECT CHAPTER",
            "The Continuum Facility Sectors",
            chapter_items,
        )
        self.pause_menu = MenuScreen(
            "PAUSED",
            "Simulation Halted",
            [
                ("resume", "Resume"),
                ("save", "Save Progress"),
                ("load", "Load Last Save"),
                ("reset_loop", "Trigger Reality Reset"),
                ("settings", "Settings"),
                ("main_menu", "Return to Main Menu"),
                ("quit", "Quit"),
            ],
        )
        self.credits_overlay = InfoOverlay(
            "CREDITS & ARCHITECTURE",
            [
                "THE LOOP — Reality Reset (Vertical Slice: Chapter 01)",
                "Engine: Custom Python 3 + NumPy 2.5D DDA Raycaster + Pygame",
                "Assets: 100% Procedural Offline Textures, Sprites, and Audio",
                "Persistence: Atomic SQLite Saves with Schema Versioning & Recovery",
                "Controls: WASD Move | Mouse Look | E Interact | J Journal | I Inventory | F Light",
            ],
        )
        self.complete_overlay: InfoOverlay | None = None

        # Active session subsystems (initialized on new_game / load)
        self.event_bus = EventBus()
        self.object_manager = ObjectManager()
        self.room_manager = RoomManager()
        self.memory_system = MemorySystem(self.event_bus)
        self.ghost_system = GhostSystem(self.event_bus)
        self.loop_manager = LoopManager(
            self.memory_system,
            self.ghost_system,
            self.object_manager,
            self.room_manager,
            self.event_bus,
        )

        self.world: WorldState | None = None
        self.chapter_cfg: dict[str, Any] = {}
        self.puzzle_system: PuzzleSystem | None = None
        self.narrative_system: NarrativeSystem | None = None
        self.player = PlayerController()
        self.camera = Camera()
        self.inventory = Inventory()
        self.interaction: InteractionSystem | None = None

        self.mode = GameMode.MAIN_MENU
        self._settings_return_mode = GameMode.MAIN_MENU
        self._skip_mouse_frames: int = 0
        self._refresh_menu_states()
        self.audio.start_ambient()

    def _refresh_menu_states(self) -> None:
        has_save = self.save_manager.has_any_save()
        self.main_menu.set_disabled("continue", not has_save)
        self.pause_menu.set_disabled("load", not has_save)
        if self.save_manager.last_recovery_notice:
            self.main_menu.status_banner = self.save_manager.last_recovery_notice

    def _bind_event_listeners(self) -> None:
        self.event_bus.clear()
        self.event_bus.subscribe(
            "clue_discovered",
            lambda ev: self.audio.play_sfx(ev.payload.get("audio_ref", "sfx_clue.wav")),
        )
        self.event_bus.subscribe(
            "puzzle_solved",
            lambda ev: self._on_puzzle_solved(ev.payload),
        )
        self.event_bus.subscribe(
            "chapter_completed",
            lambda ev: self._on_chapter_completed(),
        )
        self.event_bus.subscribe(
            "ending_reached",
            lambda ev: self._on_ending_reached(ev.payload),
        )

    def _on_puzzle_solved(self, payload: dict[str, Any]) -> None:
        if payload.get("puzzle_id") == "puz_ghost_gate":
            if self.narrative_system:
                self.narrative_system.show_toast("Ghost Echo synchronized on Storage Plate!", 3.2)
            return
        self.audio.play_sfx("sfx_puzzle_solved.wav")
        if self.narrative_system:
            self.narrative_system.show_toast(f"Solved: {payload.get('title', 'Puzzle')}", 3.5)

    def _on_chapter_completed(self) -> None:
        if self.world is None or self.narrative_system is None:
            return
        clues_found = len(self.narrative_system.discovered)
        total_clues = len(self.narrative_system.registry)
        next_id = self.chapter_cfg.get("next_chapter_id")
        footer = (
            "Press ENTER to advance to the next chapter"
            if next_id
            else "Press ENTER or ESC to continue"
        )
        self.complete_overlay = InfoOverlay(
            self.chapter_cfg.get("completion_title", "Chapter Complete"),
            [
                self.chapter_cfg.get("completion_text", "Chapter complete."),
                f"Loops Completed: {self.world.loop_number}",
                f"Clues Discovered: {clues_found} / {total_clues}",
                "Progress saved or ready for next sector." if next_id else "Final sector complete.",
            ],
            footer=footer,
        )
        self._pending_next_chapter = next_id
        self._set_mode(GameMode.CHAPTER_COMPLETE)

    def _on_ending_reached(self, payload: dict[str, Any]) -> None:
        if self.world is None or self.narrative_system is None:
            return
        clues_found = len(self.narrative_system.discovered)
        total_clues = len(self.narrative_system.registry)
        self.complete_overlay = InfoOverlay(
            str(payload.get("ending_title", "Ending Reached")),
            [
                str(payload.get("ending_text", "")),
                f"Final Loop Count: {self.world.loop_number}",
                f"Chapter Clues Discovered: {clues_found} / {total_clues}",
                "Thank you for playing THE LOOP — Reality Reset.",
            ],
            footer="Press ENTER or ESC to return to Main Menu",
        )
        self._pending_next_chapter = "__MAIN_MENU__"
        self._set_mode(GameMode.CHAPTER_COMPLETE)

    def start_new_game(self, chapter_id: str = "ch_01_awakening") -> None:
        """Initialize a fresh chapter run at Loop 01."""
        self._pending_next_chapter: str | None = None
        self._bind_event_listeners()
        world, ch_cfg = self.map_loader.load_chapter_world(chapter_id)
        self.world = world
        self.chapter_cfg = ch_cfg

        puzzle_defs = self.map_loader.load_puzzles_config(chapter_id)
        self.puzzle_system = PuzzleSystem(puzzle_defs, self.event_bus)
        self.narrative_system = NarrativeSystem(ch_cfg.get("clues", []), self.event_bus)
        self.inventory.clear()
        self.ghost_system.clear()

        spawn = ch_cfg["spawn"]
        sx, sy, sang = float(spawn["x"]), float(spawn["y"]), float(spawn["angle"])
        self.player.set_pose(sx, sy, sang)
        self.camera.set_fov(self.settings.fov_deg)
        self.camera.sync_from_player(sx, sy, sang, 0.0, False)

        self.ghost_system.start_recording(world.chapter_id, world.loop_number, sx, sy, sang)
        self.interaction = InteractionSystem(
            self.object_manager,
            self.puzzle_system,
            self.narrative_system,
            self.ghost_system,
            self.event_bus,
        )

        self.renderer.load_textures(world.texture_map)
        self.room_manager.apply_dynamic_reality(world, self.puzzle_system.solved_ids)
        self.object_manager.update_doors(world, 0.0)
        self.narrative_system.show_toast(ch_cfg.get("intro_text", "Explore the facility."), 4.5)
        self._set_mode(GameMode.PLAYING)

    def load_saved_game(self, save_id: int = 1) -> bool:
        """Load a save slot and restore chapter, loop, memories, clues, puzzles, and ghost."""
        data: LoadedSaveData | None = self.save_manager.load_game(save_id)
        self._refresh_menu_states()
        if data is None:
            return False

        self.start_new_game(data.chapter_id)
        assert self.world is not None
        assert self.puzzle_system is not None
        assert self.narrative_system is not None

        self.world.loop_number = data.loop_number
        self.world.progress_flags = dict(data.progress_flags)
        self.object_manager.apply_persistent_states(self.world, data.memories)
        self.narrative_system.apply_saved_clues(data.clues)
        self.puzzle_system.apply_progress(data.puzzle_progress, self.world)
        self.inventory.import_items(data.inventory_items)

        self.ghost_system.recordings = list(data.ghost_recordings)
        if self.ghost_system.recordings and self.world.loop_number >= 2:
            self.ghost_system.select_recording_for_playback(self.ghost_system.recordings[-1])

        self.player.set_pose(data.player_x, data.player_y, data.player_angle)
        self.camera.sync_from_player(data.player_x, data.player_y, data.player_angle, 0.0, False)
        self.ghost_system.start_recording(
            self.world.chapter_id,
            self.world.loop_number,
            data.player_x,
            data.player_y,
            data.player_angle,
        )

        self.room_manager.apply_dynamic_reality(self.world, self.puzzle_system.solved_ids)
        self.object_manager.update_doors(self.world, 0.0)
        self.narrative_system.show_toast(f"Loaded Save — Loop {self.world.loop_number:02d}", 3.0)
        self._set_mode(GameMode.PLAYING)
        return True

    def save_current_game(self, save_id: int = 1) -> bool:
        """Save current game state atomically to SQLite."""
        if (
            self.world is None
            or self.puzzle_system is None
            or self.narrative_system is None
        ):
            return False
        self.save_manager.save_game(
            save_id=save_id,
            save_name=f"Slot {save_id} — Loop {self.world.loop_number:02d}",
            world=self.world,
            player_x=self.player.x,
            player_y=self.player.y,
            player_angle=self.player.angle,
            inventory=self.inventory,
            object_manager=self.object_manager,
            memory_system=self.memory_system,
            narrative_system=self.narrative_system,
            puzzle_system=self.puzzle_system,
            ghost_system=self.ghost_system,
        )
        self._refresh_menu_states()
        self.narrative_system.show_toast("Progress saved.", 2.5)
        return True

    def trigger_reality_reset(self) -> None:
        """Execute a loop reset preserving persistent memory, clues, and progress."""
        if (
            self.world is None
            or self.puzzle_system is None
            or self.narrative_system is None
        ):
            return
        spawn = self.chapter_cfg["spawn"]
        chapter_spawn = (float(spawn["x"]), float(spawn["y"]), float(spawn["angle"]))

        self.inventory.reset_transient_items()
        self.puzzle_system.reset_non_persistent_puzzles()

        nx, ny, na = self.loop_manager.trigger_reset(
            world=self.world,
            player_pose=(self.player.x, self.player.y, self.player.angle),
            chapter_spawn=chapter_spawn,
            solved_puzzles=self.puzzle_system.solved_ids,
        )
        self.player.set_pose(nx, ny, na)
        self.camera.sync_from_player(nx, ny, na, 0.0, False)
        self.audio.play_sfx("sfx_reset.wav")
        self.narrative_system.show_toast(
            f"REALITY RESET — LOOP {self.world.loop_number:02d}  (Echo Replaying)", 4.0
        )

    def _set_mode(self, new_mode: GameMode) -> None:
        self.mode = new_mode
        grab_mouse = new_mode == GameMode.PLAYING and not self.headless
        pygame.event.set_grab(grab_mouse)
        pygame.mouse.set_visible(not grab_mouse)
        # Flush relative mouse delta and discard first frame on enter so camera never snaps
        pygame.mouse.get_rel()
        if new_mode == GameMode.PLAYING:
            self._skip_mouse_frames = 1

    def _apply_settings(self) -> None:
        self.renderer.effects_enabled = self.settings.effects_enabled
        w, h = self.screen.get_size()
        self.renderer.resize(w, h, self.settings.render_scale)
        self.camera.set_fov(self.settings.fov_deg)
        self.audio.apply_volumes()

    def _toggle_fullscreen(self) -> None:
        if self.headless:
            return
        if self.settings.fullscreen:
            info = pygame.display.Info()
            self.screen = pygame.display.set_mode(
                (info.current_w, info.current_h), pygame.FULLSCREEN
            )
        else:
            self.screen = pygame.display.set_mode(
                (config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.RESIZABLE
            )
        w, h = self.screen.get_size()
        self.renderer.resize(w, h, self.settings.render_scale)

    def run(self) -> None:
        """Main desktop loop with clamped delta time and graceful error handling."""
        try:
            while self.running:
                raw_dt = self.clock.tick(self.fps_cap) / 1000.0
                dt = min(raw_dt, config.MAX_DELTA_TIME)
                self._record_frame(raw_dt)
                self._process_events()
                if self.mode == GameMode.PLAYING:
                    self._update_simulation(dt)
                self._render()
                if self.show_fps:
                    self._draw_fps_overlay()
                pygame.display.flip()
        except Exception as exc:
            self.logger.exception("Unhandled error in main loop: %s", exc)
            raise
        finally:
            self._log_fps_summary()
            pygame.event.set_grab(False)
            pygame.mouse.set_visible(True)
            pygame.quit()

    def _record_frame(self, raw_dt: float) -> None:
        """Sample real frame time during gameplay only (menus would skew results)."""
        if self.mode != GameMode.PLAYING:
            return
        if self.fps_monitor.add_frame(raw_dt):
            w, h = self.screen.get_size()
            self.logger.info(
                "%s",
                FpsMonitor.format(
                    self.fps_monitor.window_stats(),
                    f"[perf {w}x{h} scale={self.settings.render_scale} cap={self.fps_cap or 'off'}]",
                ),
            )

    def _log_fps_summary(self) -> None:
        stats = self.fps_monitor.session_stats()
        if stats.frames == 0:
            return
        w, h = self.screen.get_size() if pygame.display.get_init() else (0, 0)
        line = FpsMonitor.format(
            stats,
            f"[perf SESSION {w}x{h} scale={self.settings.render_scale} cap={self.fps_cap or 'off'}]",
        )
        self.logger.info("%s", line)
        print(line)

    def _draw_fps_overlay(self) -> None:
        w, h = self.screen.get_size()
        text = (
            f"{self.fps_monitor.current_fps:5.1f} FPS  |  {w}x{h}  "
            f"scale {self.settings.render_scale:.1f}  cap {self.fps_cap or 'off'}"
        )
        surf = self.font_sm.render(text, True, config.COLOR_SUCCESS)
        box = pygame.Surface((surf.get_width() + 16, surf.get_height() + 10), pygame.SRCALPHA)
        box.fill((*config.COLOR_BASE_DARK, 200))
        x = w // 2 - box.get_width() // 2
        self.screen.blit(box, (x, 8))
        self.screen.blit(surf, (x + 8, 13))

    def _process_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F3:
                self.show_fps = not self.show_fps
                continue
            if event.type == pygame.VIDEORESIZE and not self.settings.fullscreen:
                w = max(640, event.w)
                h = max(360, event.h)
                self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                self.renderer.resize(w, h, self.settings.render_scale)
            elif event.type == pygame.WINDOWFOCUSLOST and self.mode == GameMode.PLAYING:
                self._set_mode(GameMode.PAUSED)
                continue
            elif event.type == pygame.WINDOWFOCUSGAINED and self.mode == GameMode.PLAYING:
                pygame.mouse.get_rel()
                self._skip_mouse_frames = 1
                continue

            self._dispatch_mode_event(event)

    def _dispatch_mode_event(self, event: pygame.event.Event) -> None:
        if self.mode == GameMode.MAIN_MENU:
            action = self.main_menu.handle_event(event)
            if action == "new_game":
                self.start_new_game("ch_01_awakening")
            elif action == "continue":
                self.load_saved_game(1)
            elif action == "chapter_select":
                self._set_mode(GameMode.CHAPTER_SELECT)
            elif action == "settings":
                self._settings_return_mode = GameMode.MAIN_MENU
                self._set_mode(GameMode.SETTINGS)
            elif action == "credits":
                self._set_mode(GameMode.CREDITS)
            elif action == "quit":
                self.running = False

        elif self.mode == GameMode.CHAPTER_SELECT:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self._set_mode(GameMode.MAIN_MENU)
                return
            action = self.chapter_menu.handle_event(event)
            if action == "back":
                self._set_mode(GameMode.MAIN_MENU)
            elif action is not None:
                self.start_new_game(action)

        elif self.mode == GameMode.CREDITS:
            if self.credits_overlay.handle_event(event):
                self._set_mode(GameMode.MAIN_MENU)

        elif self.mode == GameMode.CHAPTER_COMPLETE and self.complete_overlay is not None:
            if self.complete_overlay.handle_event(event):
                nxt = getattr(self, "_pending_next_chapter", None)
                if nxt == "__MAIN_MENU__":
                    self._refresh_menu_states()
                    self._set_mode(GameMode.MAIN_MENU)
                elif nxt:
                    self.start_new_game(nxt)
                else:
                    self._set_mode(GameMode.PLAYING)

        elif self.mode == GameMode.SETTINGS:
            prev_fs = self.settings.fullscreen
            res = self.settings_overlay.handle_event(event)
            if res in ("apply", "close"):
                if self.settings.fullscreen != prev_fs:
                    self._toggle_fullscreen()
                self._apply_settings()
            if res == "close":
                self._set_mode(self._settings_return_mode)

        elif self.mode == GameMode.PAUSED:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self._set_mode(GameMode.PLAYING)
                return
            action = self.pause_menu.handle_event(event)
            if action == "resume":
                self._set_mode(GameMode.PLAYING)
            elif action == "save":
                self.save_current_game(1)
                self._set_mode(GameMode.PLAYING)
            elif action == "load":
                self.load_saved_game(1)
            elif action == "reset_loop":
                self._set_mode(GameMode.PLAYING)
                self.trigger_reality_reset()
            elif action == "settings":
                self._settings_return_mode = GameMode.PAUSED
                self._set_mode(GameMode.SETTINGS)
            elif action == "main_menu":
                self._refresh_menu_states()
                self._set_mode(GameMode.MAIN_MENU)
            elif action == "quit":
                self.running = False

        elif self.mode == GameMode.JOURNAL and self.narrative_system is not None:
            if self.journal_ui.handle_event(event, len(self.narrative_system.discovered)):
                self._set_mode(GameMode.PLAYING)

        elif self.mode == GameMode.INVENTORY:
            if self.inventory_ui.handle_event(event, self.inventory):
                self._set_mode(GameMode.PLAYING)

        elif self.mode == GameMode.PLAYING:
            self._handle_playing_event(event)

    def _handle_playing_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self._set_mode(GameMode.PAUSED)
            elif event.key == pygame.K_j:
                self._set_mode(GameMode.JOURNAL)
            elif event.key == pygame.K_i:
                self._set_mode(GameMode.INVENTORY)
            elif event.key == pygame.K_f:
                self.player.toggle_flashlight()
                self.audio.play_sfx("sfx_interact.wav")
            elif event.key == pygame.K_e:
                self._perform_interact()

    def _perform_interact(self) -> None:
        if self.world is None or self.interaction is None or self.narrative_system is None:
            return
        target = self.object_manager.find_target_object(
            self.world, self.player.x, self.player.y, self.player.angle
        )
        result = self.interaction.interact(target, self.world, self.inventory)
        if not result.acted:
            return
        if result.sound:
            self.audio.play_sfx(result.sound)
        if result.message:
            self.narrative_system.show_toast(result.message, 3.4)
        if result.trigger_reset:
            self.trigger_reality_reset()

    def _update_simulation(self, dt: float) -> None:
        if (
            self.world is None
            or self.puzzle_system is None
            or self.narrative_system is None
            or self.interaction is None
        ):
            return

        dx, _ = pygame.mouse.get_rel()
        if self._skip_mouse_frames > 0:
            self._skip_mouse_frames -= 1
        elif dx != 0:
            self.player.apply_mouse_look(dx, self.settings.mouse_sensitivity)

        keys = pygame.key.get_pressed()
        forward = (1.0 if keys[pygame.K_w] else 0.0) - (1.0 if keys[pygame.K_s] else 0.0)
        strafe = (1.0 if keys[pygame.K_d] else 0.0) - (1.0 if keys[pygame.K_a] else 0.0)
        turn = (1.0 if keys[pygame.K_RIGHT] else 0.0) - (1.0 if keys[pygame.K_LEFT] else 0.0)

        stepped = self.player.update(dt, forward, strafe, turn, self.world)
        if stepped:
            self.audio.play_sfx("sfx_footstep.wav")

        self.camera.sync_from_player(
            self.player.x,
            self.player.y,
            self.player.angle,
            self.player.bob_phase,
            self.player.is_moving,
        )

        self.world.elapsed_loop_time += dt
        self.object_manager.update_doors(self.world, dt)
        self.interaction.update_player_plates(self.world, self.player.x, self.player.y)

        # Ghost recording & playback
        self.ghost_system.update_recording(dt, self.player.x, self.player.y, self.player.angle)
        self.ghost_system.update_playback(dt, self.world)

        # Evaluate dynamic reality and puzzles
        self.puzzle_system.evaluate_all(self.world, self.inventory.item_ids(), dt)
        self.room_manager.apply_dynamic_reality(self.world, self.puzzle_system.solved_ids)

        # Visual transition & HUD notifications
        self.loop_manager.update_transition(dt)
        self.narrative_system.update(dt)

    def _render_world_and_hud(self) -> None:
        if self.world is None or self.interaction is None or self.narrative_system is None:
            return
        ambient = self.room_manager.get_ambient_light(
            self.world, self.player.x, self.player.y, config.AMBIENT_LIGHT_BASE
        )
        self.renderer.render_scene(
            target_surface=self.screen,
            camera=self.camera,
            world=self.world,
            ambient=ambient,
            flashlight_on=self.player.flashlight_on,
            ghost_pose=self.ghost_system.pose,
            transition=self.loop_manager.transition,
        )
        room = self.room_manager.get_room_at(self.world, self.player.x, self.player.y)
        room_name = room.name if room is not None else "Corridor Threshold"
        target = self.object_manager.find_target_object(
            self.world, self.player.x, self.player.y, self.player.angle
        )
        prompt = self.interaction.get_prompt_for_target(target)
        self.hud.render(
            surface=self.screen,
            font_lg=self.font_lg,
            font_md=self.font_md,
            font_sm=self.font_sm,
            world=self.world,
            room_name=room_name,
            flashlight_on=self.player.flashlight_on,
            ghost_active=self.ghost_system.pose.active,
            target_prompt=prompt,
            toast_message=self.narrative_system.active_toast,
        )

    def _render(self) -> None:
        if self.mode == GameMode.MAIN_MENU:
            self.main_menu.render(
                self.screen, self.font_title, self.font_lg, self.font_md, self.font_sm
            )
            return

        if self.mode == GameMode.CHAPTER_SELECT:
            self.chapter_menu.render(
                self.screen, self.font_title, self.font_lg, self.font_md, self.font_sm
            )
            return

        if self.mode == GameMode.CREDITS:
            self.main_menu.render(
                self.screen, self.font_title, self.font_lg, self.font_md, self.font_sm
            )
            self.credits_overlay.render(
                self.screen, self.font_title, self.font_md, self.font_sm
            )
            return

        if self.mode == GameMode.SETTINGS and self._settings_return_mode == GameMode.MAIN_MENU:
            self.main_menu.render(
                self.screen, self.font_title, self.font_lg, self.font_md, self.font_sm
            )
            self.settings_overlay.render(self.screen, self.font_title, self.font_md)
            return

        # Render frozen/active 2.5D viewport underneath in-game overlays
        self._render_world_and_hud()

        if self.mode == GameMode.PAUSED:
            self.pause_menu.render(
                self.screen,
                self.font_title,
                self.font_lg,
                self.font_md,
                self.font_sm,
                transparent_bg=True,
            )
        elif self.mode == GameMode.SETTINGS:
            self.settings_overlay.render(self.screen, self.font_title, self.font_md)
        elif (
            self.mode == GameMode.JOURNAL
            and self.narrative_system is not None
            and self.puzzle_system is not None
        ):
            self.journal_ui.render(
                self.screen,
                self.font_title,
                self.font_md,
                self.font_sm,
                self.narrative_system,
                self.puzzle_system,
            )
        elif self.mode == GameMode.INVENTORY:
            self.inventory_ui.render(
                self.screen,
                self.font_title,
                self.font_md,
                self.font_sm,
                self.inventory,
            )
        elif self.mode == GameMode.CHAPTER_COMPLETE and self.complete_overlay is not None:
            self.complete_overlay.render(
                self.screen, self.font_title, self.font_md, self.font_sm
            )
