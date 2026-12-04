"""Grid world, terrain features, and flood-fill territory capture system."""

from collections import deque
import random
from typing import Any, Dict, Iterable, List, Optional, Tuple
import config


class TerritoryManager:
    """Manages the 60x40 grid, terrain features, territory ownership, and flood-fill capture."""

    def __init__(self, cols: int = config.GRID_COLS, rows: int = config.GRID_ROWS) -> None:
        self.cols = cols
        self.rows = rows
        self.total_cells = cols * rows
        self.grid: List[List[int]] = [[config.CELL_UNCLAIMED] * cols for _ in range(rows)]
        self.terrain: List[List[int]] = [[config.TERRAIN_NORMAL] * cols for _ in range(rows)]
        self.player_cell_count: int = 0
        self.wall_count: int = 0
        self.surface_dirty: bool = True
        self.last_capture_info: Dict[str, Any] = {
            "total": 0,
            "trail_count": 0,
            "enclosed_count": 0,
            "stolen_enemy_count": 0,
            "bonus_nodes_claimed": 0,
            "blocked_by_enemies": [],
        }

    @property
    def claimable_cells(self) -> int:
        """Total non-wall cells available to be captured."""
        return max(1, self.total_cells - self.wall_count)

    def reset(self, center_x: int, center_y: int, radius: int = config.PLAYER_START_RADIUS) -> None:
        """Reset the grid and terrain, and create the player's starting safe territory."""
        for y in range(self.rows):
            row_g = self.grid[y]
            row_t = self.terrain[y]
            for x in range(self.cols):
                row_g[x] = config.CELL_UNCLAIMED
                row_t[x] = config.TERRAIN_NORMAL

        self.player_cell_count = 0
        self.wall_count = 0
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                gx = center_x + dx
                gy = center_y + dy
                if 0 <= gx < self.cols and 0 <= gy < self.rows:
                    self.grid[gy][gx] = config.CELL_PLAYER
                    self.player_cell_count += 1

        self.surface_dirty = True

    def get_cell(self, x: int, y: int) -> int:
        """Return the ownership cell type at (x, y)."""
        if 0 <= x < self.cols and 0 <= y < self.rows:
            return self.grid[y][x]
        return -1

    def get_terrain(self, x: int, y: int) -> int:
        """Return the terrain type at (x, y)."""
        if 0 <= x < self.cols and 0 <= y < self.rows:
            return self.terrain[y][x]
        return config.TERRAIN_WALL

    def is_blocked(self, x: int, y: int) -> bool:
        """Return True if (x, y) is out of bounds or occupied by a solid wall."""
        if not (0 <= x < self.cols and 0 <= y < self.rows):
            return True
        return self.terrain[y][x] == config.TERRAIN_WALL

    def set_terrain(self, x: int, y: int, terrain_type: int) -> None:
        """Set terrain type at (x, y), maintaining wall_count and clearing ownership on walls."""
        if not (0 <= x < self.cols and 0 <= y < self.rows):
            return
        old_t = self.terrain[y][x]
        if old_t == terrain_type:
            return
        if old_t == config.TERRAIN_WALL:
            self.wall_count -= 1
        if terrain_type == config.TERRAIN_WALL:
            self.wall_count += 1
            if self.grid[y][x] == config.CELL_PLAYER:
                self.player_cell_count -= 1
            self.grid[y][x] = config.CELL_UNCLAIMED
        self.terrain[y][x] = terrain_type
        self.surface_dirty = True

    def set_cell(self, x: int, y: int, cell_type: int) -> None:
        """Set a cell ownership type and keep player_cell_count accurate."""
        if not (0 <= x < self.cols and 0 <= y < self.rows):
            return
        if self.terrain[y][x] == config.TERRAIN_WALL:
            return
        old = self.grid[y][x]
        if old == cell_type:
            return
        if old == config.CELL_PLAYER:
            self.player_cell_count -= 1
        if cell_type == config.CELL_PLAYER:
            self.player_cell_count += 1
        self.grid[y][x] = cell_type
        self.surface_dirty = True

    def generate_terrain(
        self,
        level: int = 1,
        player_center: Optional[Tuple[int, int]] = None,
        avoid_points: Iterable[Tuple[int, int]] = (),
    ) -> None:
        """Populate the arena with tactical walls, speed boost pads, and bonus energy nodes."""
        avoid_list = list(avoid_points)
        cx, cy = player_center if player_center is not None else (self.cols // 2, self.rows // 2)

        def is_safe_spot(gx: int, gy: int, min_player_dist: int = 6) -> bool:
            if not (2 <= gx < self.cols - 2 and 2 <= gy < self.rows - 2):
                return False
            if self.grid[gy][gx] != config.CELL_UNCLAIMED:
                return False
            if self.terrain[gy][gx] != config.TERRAIN_NORMAL:
                return False
            if abs(gx - cx) + abs(gy - cy) < min_player_dist:
                return False
            for ax, ay in avoid_list:
                if abs(gx - ax) + abs(gy - ay) <= 2:
                    return False
            return True

        # 1. Place compact neon monolith wall clusters (symmetric pairs for clean arcade feel)
        wall_shapes = [
            [(0, 0), (1, 0), (0, 1), (1, 1)],       # 2x2 pillar
            [(0, 0), (1, 0), (2, 0)],               # 3x1 bar
            [(0, 0), (0, 1), (0, 2)],               # 1x3 bar
            [(0, 0), (1, 0), (0, 1)],               # 3-cell corner
        ]
        num_pairs = min(5, 2 + (level + 1) // 2)
        placed_pairs = 0
        attempts = 0
        while placed_pairs < num_pairs and attempts < 80:
            attempts += 1
            shape = random.choice(wall_shapes)
            bx = random.randint(4, self.cols // 2 - 4)
            by = random.randint(4, self.rows - 6)
            mx = self.cols - 1 - bx
            my = self.rows - 1 - by

            cells_a = [(bx + dx, by + dy) for dx, dy in shape]
            cells_b = [(mx - dx, my - dy) for dx, dy in shape]
            if all(is_safe_spot(x, y, min_player_dist=7) for x, y in cells_a + cells_b):
                for x, y in cells_a + cells_b:
                    self.set_terrain(x, y, config.TERRAIN_WALL)
                placed_pairs += 1

        # 2. Place Hyper-Lane Boost Pads
        num_boosts = 4 + min(3, level)
        placed_boosts = 0
        attempts = 0
        while placed_boosts < num_boosts and attempts < 80:
            attempts += 1
            bx = random.randint(4, self.cols - 5)
            by = random.randint(4, self.rows - 5)
            if is_safe_spot(bx, by, min_player_dist=5):
                self.set_terrain(bx, by, config.TERRAIN_BOOST)
                placed_boosts += 1

        # 3. Place Bonus Energy Nodes (high-value capture targets)
        num_nodes = 5 + min(4, level)
        placed_nodes = 0
        attempts = 0
        while placed_nodes < num_nodes and attempts < 100:
            attempts += 1
            nx = random.randint(3, self.cols - 4)
            ny = random.randint(3, self.rows - 4)
            if is_safe_spot(nx, ny, min_player_dist=7):
                self.set_terrain(nx, ny, config.TERRAIN_BONUS)
                placed_nodes += 1

        # 4. Place Time-Freeze Orbs
        num_freezes = 2 + min(2, level // 2)
        placed_freezes = 0
        attempts = 0
        while placed_freezes < num_freezes and attempts < 80:
            attempts += 1
            fx = random.randint(4, self.cols - 5)
            fy = random.randint(4, self.rows - 5)
            if is_safe_spot(fx, fy, min_player_dist=6):
                self.set_terrain(fx, fy, config.TERRAIN_FREEZE)
                placed_freezes += 1

        self.surface_dirty = True

    def paint_enemy_territory(self, cx: int, cy: int, radius: int = 1) -> None:
        """Paint a small enemy territory patch without overwriting player territory or walls."""
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < self.cols and 0 <= ny < self.rows:
                    if (
                        self.grid[ny][nx] == config.CELL_UNCLAIMED
                        and self.terrain[ny][nx] != config.TERRAIN_WALL
                    ):
                        self.grid[ny][nx] = config.CELL_ENEMY
                        self.surface_dirty = True

    def clear_trail(self, trail: Iterable[Tuple[int, int]]) -> None:
        """Revert any trail cells back to unclaimed (or leave non-trail untouched)."""
        for tx, ty in trail:
            if 0 <= tx < self.cols and 0 <= ty < self.rows:
                if self.grid[ty][tx] == config.CELL_TRAIL:
                    self.grid[ty][tx] = config.CELL_UNCLAIMED
                    self.surface_dirty = True

    def get_capture_percentage(self) -> float:
        """Return percentage of claimable arena controlled by the player."""
        return (self.player_cell_count / self.claimable_cells) * 100.0

    def find_safe_spawn(self, preferred_x: int, preferred_y: int) -> Tuple[int, int]:
        """Return preferred position if owned by player, otherwise nearest player cell."""
        if self.get_cell(preferred_x, preferred_y) == config.CELL_PLAYER:
            return preferred_x, preferred_y

        best_dist = float("inf")
        best_pos = (preferred_x, preferred_y)
        for y in range(self.rows):
            for x in range(self.cols):
                if self.grid[y][x] == config.CELL_PLAYER:
                    d = abs(x - preferred_x) + abs(y - preferred_y)
                    if d < best_dist:
                        best_dist = d
                        best_pos = (x, y)
        return best_pos

    def capture_territory(
        self,
        trail: List[Tuple[int, int]],
        enemy_positions: Iterable[Tuple[int, int]] = (),
    ) -> Tuple[int, List[Tuple[int, int]]]:
        """
        Execute flood-fill territory capture when the player closes a loop.

        Returns:
            (newly_captured_count, list_of_captured_cells)
        Details are also recorded in self.last_capture_info.
        """
        if not trail:
            self.last_capture_info = {
                "total": 0,
                "trail_count": 0,
                "enclosed_count": 0,
                "stolen_enemy_count": 0,
                "bonus_nodes_claimed": 0,
                "blocked_by_enemies": [],
            }
            return 0, []

        captured_cells: List[Tuple[int, int]] = []
        trail_count = 0
        enclosed_count = 0
        stolen_enemy_count = 0
        bonus_nodes_claimed = 0
        blocked_by_enemies: List[Tuple[int, int]] = []

        # Step 1: Convert trail cells into player territory
        for tx, ty in trail:
            if 0 <= tx < self.cols and 0 <= ty < self.rows:
                if self.terrain[ty][tx] == config.TERRAIN_WALL:
                    continue
                if self.grid[ty][tx] != config.CELL_PLAYER:
                    if self.grid[ty][tx] == config.CELL_ENEMY:
                        stolen_enemy_count += 1
                    if self.terrain[ty][tx] == config.TERRAIN_BONUS:
                        bonus_nodes_claimed += 1
                        self.terrain[ty][tx] = config.TERRAIN_NORMAL
                    self.grid[ty][tx] = config.CELL_PLAYER
                    self.player_cell_count += 1
                    captured_cells.append((tx, ty))
                    trail_count += 1

        # Step 2: Two-phase flood-fill from outside edges, then enemy positions
        # visited == 0: unvisited, 1: reachable from outside, 2: reachable from an enclosed enemy
        cols = self.cols
        rows = self.rows
        grid = self.grid
        terrain = self.terrain
        visited = [[0] * cols for _ in range(rows)]
        queue: deque[Tuple[int, int]] = deque()

        def bfs_mark(mark_val: int) -> None:
            while queue:
                cx, cy = queue.popleft()
                if (
                    cx > 0
                    and visited[cy][cx - 1] == 0
                    and grid[cy][cx - 1] != config.CELL_PLAYER
                    and terrain[cy][cx - 1] != config.TERRAIN_WALL
                ):
                    visited[cy][cx - 1] = mark_val
                    queue.append((cx - 1, cy))
                if (
                    cx + 1 < cols
                    and visited[cy][cx + 1] == 0
                    and grid[cy][cx + 1] != config.CELL_PLAYER
                    and terrain[cy][cx + 1] != config.TERRAIN_WALL
                ):
                    visited[cy][cx + 1] = mark_val
                    queue.append((cx + 1, cy))
                if (
                    cy > 0
                    and visited[cy - 1][cx] == 0
                    and grid[cy - 1][cx] != config.CELL_PLAYER
                    and terrain[cy - 1][cx] != config.TERRAIN_WALL
                ):
                    visited[cy - 1][cx] = mark_val
                    queue.append((cx, cy - 1))
                if (
                    cy + 1 < rows
                    and visited[cy + 1][cx] == 0
                    and grid[cy + 1][cx] != config.CELL_PLAYER
                    and terrain[cy + 1][cx] != config.TERRAIN_WALL
                ):
                    visited[cy + 1][cx] = mark_val
                    queue.append((cx, cy + 1))

        def try_seed(sx: int, sy: int, mark_val: int) -> bool:
            if 0 <= sx < cols and 0 <= sy < rows:
                if (
                    visited[sy][sx] == 0
                    and grid[sy][sx] != config.CELL_PLAYER
                    and terrain[sy][sx] != config.TERRAIN_WALL
                ):
                    visited[sy][sx] = mark_val
                    queue.append((sx, sy))
                    return True
            return False

        # Phase 2a: Seed all borders
        for x in range(cols):
            try_seed(x, 0, 1)
            try_seed(x, rows - 1, 1)
        for y in range(rows):
            try_seed(0, y, 1)
            try_seed(cols - 1, y, 1)
        bfs_mark(1)

        # Phase 2b: Seed enemy positions; any unvisited enemy is inside an enclosed pocket
        for ex, ey in enemy_positions:
            if try_seed(ex, ey, 2):
                blocked_by_enemies.append((ex, ey))
                bfs_mark(2)

        # Step 3: Any unvisited non-player, non-wall cell is enclosed -> capture it
        for y in range(rows):
            row_visited = visited[y]
            row_grid = grid[y]
            row_terrain = terrain[y]
            for x in range(cols):
                if (
                    row_visited[x] == 0
                    and row_grid[x] != config.CELL_PLAYER
                    and row_terrain[x] != config.TERRAIN_WALL
                ):
                    if row_grid[x] == config.CELL_ENEMY:
                        stolen_enemy_count += 1
                    if row_terrain[x] == config.TERRAIN_BONUS:
                        bonus_nodes_claimed += 1
                        row_terrain[x] = config.TERRAIN_NORMAL
                    row_grid[x] = config.CELL_PLAYER
                    self.player_cell_count += 1
                    captured_cells.append((x, y))
                    enclosed_count += 1

        if captured_cells:
            self.surface_dirty = True

        self.last_capture_info = {
            "total": len(captured_cells),
            "trail_count": trail_count,
            "enclosed_count": enclosed_count,
            "stolen_enemy_count": stolen_enemy_count,
            "bonus_nodes_claimed": bonus_nodes_claimed,
            "blocked_by_enemies": blocked_by_enemies,
        }

        return len(captured_cells), captured_cells
