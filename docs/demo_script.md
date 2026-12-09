# Live Demo Script — THE LOOP (Reality Reset)

A 3–5 minute evaluator walkthrough demonstrating exploration, transient vs. persistent memory across a Reality Reset, timestamped ghost replay solving a plate puzzle, dynamic reality changes, and atomic SQLite save/load recovery.

---

## 0. Launch with FPS Overlay

```powershell
.\.venv\Scripts\python.exe main.py --fps
```

- Press `F3` at any time to toggle the top-center FPS/resolution counter.
- Select **New Game** (loads **Chapter 01 — Awakening**, `LOOP 01`, `1280×720`).

---

## 1. Exploration, Clue Discovery & Transient State (Reception)

1. Turn slightly left and inspect the **Facility Directive Log** (`E`) to record `clue_01_protocol`.
2. Press `J` to open the **Investigation Journal** (simulation pauses automatically), verify the clue and its evidence link, then press `J` or `ESC` to close.
3. Flip the **Desk Circuit Breaker** (`E`) to `ON` — note this is a **Transient** object.
4. Pick up the **Storage Keycard** (`E`), press `I` to verify it appears in **Inventory** tagged `[TRANSIENT]`, then close Inventory.
5. Approach **Reception Corridor Door** and press `E` to slide it open and walk into **Central Hallway**.

---

## 2. Switch Sequence, Persistent Memory & Recording Setup (Hallway → Storage)

1. Notice the **Corridor Chronometer** reads `08:00` (baseline).
2. Flip **Relay Alpha** (`E`), then **Relay Beta** (`E`) — solves `Observation Power Sequence` (`switch_sequence`), unsealing the **Observation Chamber Door** and adding `clue_02_relay_log`.
3. Approach **Storage Vault Door** and press `E` to unlock it with the **Storage Keycard** (`item_requirement`).
4. Inside **Storage Vault**:
   - Interact with **Chronos Memory Anchor** (`E`) to **Attune** it (`PERSISTENT` memory object — crystal shifts to bright cyan, records `clue_03_anchor`).
   - Step onto the **Sync Pressure Plate** and stand there for **3–4 seconds** so the 15 Hz loop recorder captures your position holding the plate down.

---

## 3. Reality Reset & Transient vs. Persistent Verification

1. Walk back to the south end of Central Hallway and activate the **Reality Reset Console** (`E`).
2. Observe the smooth **Reality Reset** visual/audio transition:
   - HUD updates to **`LOOP 02`**, **`CHRONO 07:59 [DRIFT]`**, and **`ECHO REPLAY ACTIVE`**.
   - **Transient state reset**: Desk Circuit Breaker is back to `OFF`, Reception Corridor Door is closed again, and the transient Storage Keycard has left your Inventory (`I`).
   - **Persistent & Progress state preserved**: Journal (`J`) still holds all discovered clues, Observation Chamber Door remains unsealed, and the Chronos Memory Anchor in Storage remains **Attuned**.

---

## 4. Ghost Replay Solving the Plate Puzzle (Observation Chamber)

1. Open Reception Corridor Door (`E`), walk across Central Hallway, and enter **Observation Chamber** through the unsealed eastern door.
2. Read **Observer Protocol Log** (`E`) for `clue_04_observer`.
3. Watch for the HUD toast **`Ghost Echo synchronized on Storage Plate!`** as your translucent cyan **Ghost** replays Loop 01 into Storage and depresses the Sync Pressure Plate (`ghost_triggered_plate`).
4. While the Ghost holds the plate, interact with the **Sector A Exit Conduit** (`E`) — satisfies `multi_loop_condition` (`Loop >= 2` + Attuned Memory Anchor + Ghost Plate) and completes **Chapter 01** (pressing `ENTER` advances directly into **Chapter 02 — The Forgotten**).

---

## 5. Atomic Save / Load & Corruption Recovery

1. Press `ESC` → **Save Progress** (writes atomically to `saves/the_loop.db`).
2. Press `ESC` → **Quit**.
3. Relaunch `.\.venv\Scripts\python.exe main.py --fps` and click **Continue** — confirms chapter, loop number, memories, clues, puzzles, ghost recordings, and player pose restore cleanly.
4. *(Optional corruption demo)* Overwrite `saves/the_loop.db` with arbitrary text and relaunch: the game automatically backs up the damaged file to `saves/the_loop.db.corrupt.<timestamp>.bak`, shows a recovery notice banner on the Main Menu, and lets you start a **New Game** without crashing.
5. Check the console output or `logs/the_loop.log` on exit for the logged `[perf SESSION ...]` average, min, 1% low, and max FPS summary.
