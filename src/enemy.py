"""Enemy bot entities and movement."""

import random
from typing import List, Tuple
import config
from src.ai import (
    DIRECTIONS,
    choose_guard_direction,
    choose_hunter_direction,
    choose_patrol_direction,
)


BASE_SPEED_DELAYS = {
    "patrol": 0.135,
    "hunter": 0.115,
    "guard": 0.125,
}


class Enemy:
    """Represents an AI-controlled enemy bot on the grid."""

    def __init__(
        self,
        enemy_type: str,
        start_x: int,
        start_y: int,
        speed_multiplier: float = 1.0,
        aggression: float = 0.5,
    ) -> None:
        self.enemy_type = enemy_type
        self.color: Tuple[int, int, int] = config.ENEMY_COLORS.get(
            enemy_type, (255, 100, 100)
        )

        self.grid_x: int = start_x
        self.grid_y: int = start_y
        self.prev_x: int = start_x
        self.prev_y: int = start_y
        self.visual_x: float = float(start_x)
        self.visual_y: float = float(start_y)

        base_delay = BASE_SPEED_DELAYS.get(enemy_type, 0.125)
        self.move_delay: float = max(0.055, base_delay / max(0.5, speed_multiplier))
        self.move_timer: float = random.uniform(0.0, self.move_delay)
        self.aggression: float = aggression

        self.direction: Tuple[int, int] = random.choice(DIRECTIONS)
        self.pulse_timer: float = random.uniform(0.0, 3.14)
        self.step_count: int = 0
        self.trail: List[Tuple[int, int]] = []
        self.trail_set: set[Tuple[int, int]] = set()
        self.stun_timer: float = 0.0

    def stun(self, duration: float) -> None:
        """Stun this enemy for the given duration."""
        self.stun_timer = max(self.stun_timer, duration)

    def clear_trail(self) -> None:
        """Clear this enemy's exposed trail."""
        self.trail.clear()
        self.trail_set.clear()

    def update(self, dt: float, territory, player, frozen: bool = False) -> None:
        """Advance enemy movement and AI unless stunned or time-frozen."""
        if self.stun_timer > 0.0:
            self.stun_timer = max(0.0, self.stun_timer - dt)
            return
        if frozen:
            return

        self.pulse_timer += dt
        self.move_timer += dt

        if self.move_timer >= self.move_delay:
            self.move_timer -= self.move_delay
            self._step(territory, player)

        t = min(1.0, self.move_timer / self.move_delay) if self.move_delay > 0 else 1.0
        self.visual_x = self.prev_x + (self.grid_x - self.prev_x) * t
        self.visual_y = self.prev_y + (self.grid_y - self.prev_y) * t

    def _step(self, territory, player) -> None:
        """Choose next direction via AI and step one grid cell."""
        cols = territory.cols
        rows = territory.rows
        grid = territory.grid
        terrain = territory.terrain

        if self.enemy_type == "hunter":
            self.direction = choose_hunter_direction(
                self.grid_x,
                self.grid_y,
                self.direction,
                grid,
                cols,
                rows,
                player.trail,
                (player.grid_x, player.grid_y),
                self.aggression,
                terrain=terrain,
            )
        elif self.enemy_type == "guard":
            self.direction = choose_guard_direction(
                self.grid_x,
                self.grid_y,
                self.direction,
                grid,
                cols,
                rows,
                player.trail,
                (player.grid_x, player.grid_y),
                (player.start_x, player.start_y),
                self.aggression,
                terrain=terrain,
            )
        else:
            self.direction = choose_patrol_direction(
                self.grid_x,
                self.grid_y,
                self.direction,
                grid,
                cols,
                rows,
                terrain=terrain,
            )

        nx = self.grid_x + self.direction[0]
        ny = self.grid_y + self.direction[1]

        self.prev_x = self.grid_x
        self.prev_y = self.grid_y

        if (
            0 <= nx < cols
            and 0 <= ny < rows
            and not territory.is_blocked(nx, ny)
            and not (self.enemy_type in ("patrol", "guard") and grid[ny][nx] == config.CELL_PLAYER)
        ):
            self.grid_x = nx
            self.grid_y = ny
            self.step_count += 1

            # Track exposed enemy trail outside CELL_ENEMY; solidify into domain on return
            cell_here = grid[ny][nx]
            if cell_here == config.CELL_ENEMY:
                if self.trail:
                    for tx, ty in self.trail:
                        if grid[ty][tx] == config.CELL_UNCLAIMED:
                            territory.set_cell(tx, ty, config.CELL_ENEMY)
                    self.clear_trail()
            elif cell_here == config.CELL_UNCLAIMED:
                pos = (nx, ny)
                if pos not in self.trail_set:
                    self.trail.append(pos)
                    self.trail_set.add(pos)
                # Keep a live exposed tail while continuously solidifying older segments
                while len(self.trail) > 14:
                    ox, oy = self.trail.pop(0)
                    self.trail_set.discard((ox, oy))
                    if grid[oy][ox] == config.CELL_UNCLAIMED:
                        territory.set_cell(ox, oy, config.CELL_ENEMY)
