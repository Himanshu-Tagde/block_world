"""Global configuration and constants for Territory Survival."""

from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
SOUNDS_DIR = ASSETS_DIR / "sounds"
SETTINGS_FILE = BASE_DIR / "settings.json"
SAVE_FILE = BASE_DIR / "save_data.json"

# Game Title & Window
GAME_TITLE = "NEON TERRITORY // SURVIVAL"
DEFAULT_WINDOW_WIDTH = 1280
DEFAULT_WINDOW_HEIGHT = 880
MIN_WINDOW_WIDTH = 800
MIN_WINDOW_HEIGHT = 600
HUD_HEIGHT = 64
FPS = 60

# Grid Configuration (Exact specification)
GRID_COLS = 60
GRID_ROWS = 40
CELL_SIZE = 20
WORLD_WIDTH = GRID_COLS * CELL_SIZE   # 1200
WORLD_HEIGHT = GRID_ROWS * CELL_SIZE  # 800
TOTAL_CELLS = GRID_COLS * GRID_ROWS   # 2400

# Cell Types (Ownership)
CELL_UNCLAIMED = 0
CELL_PLAYER = 1
CELL_TRAIL = 2
CELL_ENEMY = 3

# Terrain Types (Map Features)
TERRAIN_NORMAL = 0
TERRAIN_WALL = 1
TERRAIN_BOOST = 2
TERRAIN_BONUS = 3
TERRAIN_FREEZE = 4

# Player Configuration
PLAYER_START_RADIUS = 2  # 5x5 starting territory in the center (25 cells)
PLAYER_MOVE_DELAY = 0.085  # Seconds between grid cells (smooth & responsive)
INITIAL_LIVES = 3

# Directions (dx, dy)
DIR_UP = (0, -1)
DIR_DOWN = (0, 1)
DIR_LEFT = (-1, 0)
DIR_RIGHT = (1, 0)
DIR_NONE = (0, 0)

# Level Progression: (level_number, target_percent, enemy_specs, speed_multiplier, aggression)
# enemy_specs: list of enemy types ("patrol", "hunter", "guard")
LEVEL_CONFIGS = [
    {
        "level": 1,
        "target_percent": 20.0,
        "enemies": ["patrol", "hunter", "guard"],
        "speed_multiplier": 1.0,
        "aggression": 0.45,
        "bonus_points": 500,
    },
    {
        "level": 2,
        "target_percent": 35.0,
        "enemies": ["patrol", "hunter", "guard", "patrol"],
        "speed_multiplier": 1.15,
        "aggression": 0.60,
        "bonus_points": 1000,
    },
    {
        "level": 3,
        "target_percent": 50.0,
        "enemies": ["patrol", "hunter", "guard", "hunter"],
        "speed_multiplier": 1.28,
        "aggression": 0.72,
        "bonus_points": 1500,
    },
    {
        "level": 4,
        "target_percent": 65.0,
        "enemies": ["patrol", "hunter", "guard", "hunter", "guard"],
        "speed_multiplier": 1.40,
        "aggression": 0.85,
        "bonus_points": 2200,
    },
    {
        "level": 5,
        "target_percent": 80.0,
        "enemies": ["patrol", "hunter", "guard", "hunter", "guard", "hunter"],
        "speed_multiplier": 1.55,
        "aggression": 0.95,
        "bonus_points": 3500,
    },
]

# Scoring
POINTS_PER_CELL = 10
STOLEN_CELL_BONUS = 15
BONUS_NODE_POINTS = 100
ENEMY_KILL_POINTS = 300
CAPTURE_OVERDRIVE_THRESHOLD = 15
CAPTURE_OVERDRIVE_DURATION = 3.0
LARGE_CAPTURE_THRESHOLD = 35
LARGE_CAPTURE_MULTIPLIER = 1.5
RISKY_TRAIL_THRESHOLD = 18
RISKY_CAPTURE_BONUS = 150
SURVIVAL_POINTS_PER_SECOND = 2
COMBO_WINDOW_SECONDS = 4.5
MAX_CAPTURE_COMBO = 5

# Boost Pad & Active Abilities
BOOST_SPEED_MULTIPLIER = 1.45
BOOST_DURATION_SECONDS = 2.5
FREEZE_DURATION_SECONDS = 3.5
EMP_MAX_CHARGES = 3
EMP_INITIAL_CHARGES = 1
EMP_RADIUS = 8
EMP_STUN_SECONDS = 2.5
EMP_CHARGE_CAPTURE_THRESHOLD = 12

# Colors (Modern Minimalist Dark Neon Arcade)
COLOR_BG = (10, 12, 20)
COLOR_ARENA_BG = (14, 17, 28)
COLOR_GRID_LINE = (24, 30, 48)
COLOR_BORDER = (55, 75, 115)

COLOR_PLAYER_TERRITORY = (0, 115, 165)
COLOR_PLAYER_TERRITORY_INNER = (0, 148, 205)
COLOR_PLAYER_TERRITORY_BORDER = (0, 235, 255)
COLOR_PLAYER_TRAIL = (90, 245, 255)
COLOR_PLAYER_TRAIL_CORE = (220, 255, 255)
COLOR_PLAYER_BODY = (0, 255, 245)
COLOR_PLAYER_CORE = (255, 255, 255)

COLOR_ENEMY_TERRITORY = (95, 26, 56)
COLOR_ENEMY_TERRITORY_INNER = (135, 38, 78)
COLOR_ENEMY_TERRITORY_BORDER = (225, 65, 125)

COLOR_TERRAIN_WALL = (32, 42, 64)
COLOR_TERRAIN_WALL_TOP = (52, 68, 102)
COLOR_TERRAIN_WALL_BORDER = (95, 125, 180)
COLOR_TERRAIN_BOOST = (0, 210, 175)
COLOR_TERRAIN_BONUS = (255, 205, 50)
COLOR_TERRAIN_FREEZE = (110, 215, 255)
COLOR_EMP = (170, 115, 255)

ENEMY_COLORS = {
    "patrol": (255, 150, 30),   # Neon Amber
    "hunter": (255, 45, 105),   # Neon Crimson/Magenta
    "guard": (180, 75, 255),    # Neon Violet
}

COLOR_TEXT_PRIMARY = (235, 242, 255)
COLOR_TEXT_SECONDARY = (145, 165, 200)
COLOR_TEXT_ACCENT = (0, 235, 255)
COLOR_TEXT_WARNING = (255, 90, 110)
COLOR_TEXT_SUCCESS = (70, 255, 160)
COLOR_TEXT_GOLD = (255, 210, 60)

COLOR_HUD_BG = (14, 18, 30)
COLOR_PANEL_BG = (18, 23, 38)
COLOR_PANEL_BORDER = (45, 65, 105)
COLOR_BUTTON_BG = (26, 34, 56)
COLOR_BUTTON_HOVER = (38, 52, 84)
COLOR_BUTTON_ACTIVE = (0, 180, 225)
