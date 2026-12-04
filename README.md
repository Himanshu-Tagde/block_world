# Neon Territory Survival

A fast-paced 2D arcade territory-capture survival game built with **Python 3.11+** and **Pygame**, inspired by Paper.io and Splix.io.

## Features
- **60×40 Grid Arena (1200×800)** inside a centered, resizable window at 60 FPS.
- **Flood-Fill Territory Capture**: Leave your neon safe zone, draw an exposed trail, and close a loop to claim territory. Enemies inside a pocket prevent that pocket from being captured!
- **3 Distinct Enemy AI Types**:
  - **Patrol (Orange)**: Wanders the arena and changes direction at obstacles/boundaries.
  - **Hunter (Crimson)**: Actively detects and intercepts exposed player trails.
  - **Guard (Violet)**: Patrols near your territory perimeter to block expansion.
- **5 Progressive Levels**: Target territory scales from **20% → 35% → 50% → 65% → 80%** with faster, smarter, and more numerous enemies.
- **Scoring & Persistence**: Points for territory size, mega captures, risky trails, survival time, and level bonuses. High scores and settings are saved to `settings.json`.
- **Procedural Arcade Audio**: Synthesized `.wav` sound effects generated automatically in `assets/sounds/` (or runs silently if audio is disabled).

---

## Setup Instructions (Windows CMD)

1. Open **Command Prompt (CMD)** and navigate to the project folder:
   ```cmd
   cd territory_survival
   ```

2. Create a Python virtual environment (if not already created):
   ```cmd
   python -m venv venv
   ```

3. Activate the virtual environment:
   ```cmd
   venv\Scripts\activate.bat
   ```

4. Install dependencies:
   ```cmd
   pip install -r requirements-desktop.txt
   ```

---

## Running the Game

Run the game with a single command from `territory_survival\`:

```cmd
venv\Scripts\python.exe main.py
```

*(Or simply `python main.py` if your `venv` is already activated.)*

### Running Automated Tests
```cmd
venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Controls
- **W / Arrow Up**: Move Up
- **S / Arrow Down**: Move Down
- **A / Arrow Left**: Move Left
- **D / Arrow Right**: Move Right
- **ESC**: Pause / Resume / Back

---

## Territory Capture Algorithm (Flood-Fill)

Implemented in `src/territory.py` (`TerritoryManager.capture_territory`):
1. **Trail Conversion**: When the player re-enters `CELL_PLAYER` after leaving it, all cells in `player.trail` are converted to `CELL_PLAYER`.
2. **Outside & Enemy Seeding**: A 4-directional Breadth-First Search (BFS) is seeded from:
   - All non-player cells along the 4 arena borders.
   - Every active enemy bot's current grid position `(ex, ey)`.
3. **Flood-Fill Traversal**: The BFS marks all non-player cells reachable from the outside or occupied by an enemy as `visited`.
4. **Enclosure Capture**: Any remaining unvisited non-player cell is guaranteed to be completely enclosed by `CELL_PLAYER` and free of enemies, so it is converted to `CELL_PLAYER`. Multiple disconnected enclosed pockets are handled automatically in a single pass.

---

## Project Architecture

```text
territory_survival/
├── main.py                  # Entry point
├── config.py                # Grid, colors, level configs, scoring constants
├── settings.json            # Saved settings & high score
├── requirements-desktop.txt # Python dependencies (desktop)
├── assets/
│   └── sounds/              # Auto-generated retro WAV sound effects
├── src/
│   ├── game.py              # Main game loop, state machine, level loading
│   ├── player.py            # Player movement, input buffering, trail tracking
│   ├── territory.py         # 60x40 grid & flood-fill capture algorithm
│   ├── enemy.py             # Enemy entities & movement
│   ├── ai.py                # Patrol, Hunter, and Guard AI behaviors
│   ├── collision.py         # Trail and body collision rules
│   ├── scoring.py           # Score, multipliers, and survival points
│   ├── save_manager.py      # JSON persistence
│   ├── effects.py           # Particles, floating text, procedural SFX
│   ├── ui.py                # Offscreen-cached world renderer & HUD
│   └── menu.py              # Main, Instructions, Settings, Pause, Game Over, Victory
└── tests/
    └── test_game_mechanics.py
```
