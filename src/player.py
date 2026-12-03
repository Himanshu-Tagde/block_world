"""Player entity, movement, and trail management."""

from typing import List, Tuple
import config


class Player:
    """Represents the player character on the grid."""

    def __init__(self, start_x: int, start_y: int) -> None:
        self.start_x = start_x
        self.start_y = start_y

        self.grid_x: int = start_x
        self.grid_y: int = start_y
        self.prev_x: int = start_x
        self.prev_y: int = start_y

        # Visual position in grid coordinates for smooth interpolation
        self.visual_x: float = float(start_x)
        self.visual_y: float = float(start_y)

        self.direction: Tuple[int, int] = config.DIR_NONE
        self.next_direction: Tuple[int, int] = config.DIR_NONE
        self.move_delay: float = config.PLAYER_MOVE_DELAY
        self.move_timer: float = 0.0

        self.trail: List[Tuple[int, int]] = []
        self.trail_set: set[Tuple[int, int]] = set()
        self.is_outside: bool = False
        self.alive: bool = True

        # Animation & buff state
        self.pulse_timer: float = 0.0
        self.boost_timer: float = 0.0

    def activate_boost(self, duration: float = config.BOOST_DURATION_SECONDS) -> None:
        """Activate temporary speed boost from a boost pad."""
        self.boost_timer = max(self.boost_timer, duration)

    def set_direction(self, new_dir: Tuple[int, int]) -> None:
        """Queue a new movement direction, preventing instant 180-degree reversal."""
        if new_dir == config.DIR_NONE:
            return

        # Prevent reversing into the opposite direction of current movement
        if self.direction != config.DIR_NONE:
            if (new_dir[0] == -self.direction[0] and new_dir[1] == -self.direction[1]):
                return

        self.next_direction = new_dir

    def update(self, dt: float, territory=None) -> bool:
        """
        Advance movement timer and interpolation.

        Returns True if the player stepped onto a new grid cell this frame.
        """
        self.pulse_timer += dt
        if self.boost_timer > 0.0:
            self.boost_timer = max(0.0, self.boost_timer - dt)

        if not self.alive:
            return False

        if self.direction == config.DIR_NONE and self.next_direction == config.DIR_NONE:
            self.visual_x = float(self.grid_x)
            self.visual_y = float(self.grid_y)
            return False

        effective_delay = (
            self.move_delay / config.BOOST_SPEED_MULTIPLIER
            if self.boost_timer > 0.0
            else self.move_delay
        )
        self.move_timer += dt
        stepped = False

        if self.move_timer >= effective_delay:
            self.move_timer -= effective_delay
            stepped = self._step_cell(territory)

        # Smooth interpolation between prev cell and current cell
        t = min(1.0, self.move_timer / effective_delay) if effective_delay > 0 else 1.0
        self.visual_x = self.prev_x + (self.grid_x - self.prev_x) * t
        self.visual_y = self.prev_y + (self.grid_y - self.prev_y) * t

        return stepped

    def _step_cell(self, territory=None) -> bool:
        """Attempt to move one cell in the queued direction."""
        if self.next_direction != config.DIR_NONE:
            # Double-check reversal guard against current direction
            if not (
                self.direction != config.DIR_NONE
                and self.next_direction[0] == -self.direction[0]
                and self.next_direction[1] == -self.direction[1]
            ):
                self.direction = self.next_direction

        if self.direction == config.DIR_NONE:
            return False

        nx = self.grid_x + self.direction[0]
        ny = self.grid_y + self.direction[1]

        # Clamp within world boundaries and solid terrain walls
        if not (0 <= nx < config.GRID_COLS and 0 <= ny < config.GRID_ROWS):
            self.prev_x = self.grid_x
            self.prev_y = self.grid_y
            return False
        if territory is not None and territory.is_blocked(nx, ny):
            self.prev_x = self.grid_x
            self.prev_y = self.grid_y
            return False

        self.prev_x = self.grid_x
        self.prev_y = self.grid_y
        self.grid_x = nx
        self.grid_y = ny
        return True

    def add_trail_cell(self, x: int, y: int) -> None:
        """Record a cell as part of the player's active trail."""
        pos = (x, y)
        if pos not in self.trail_set:
            self.trail.append(pos)
            self.trail_set.add(pos)
        self.is_outside = True

    def clear_trail(self) -> None:
        """Clear the player's active trail."""
        self.trail.clear()
        self.trail_set.clear()
        self.is_outside = False

    def respawn(self, x: int | None = None, y: int | None = None) -> None:
        """Reset player to safe starting position."""
        rx = self.start_x if x is None else x
        ry = self.start_y if y is None else y
        self.grid_x = rx
        self.grid_y = ry
        self.prev_x = rx
        self.prev_y = ry
        self.visual_x = float(rx)
        self.visual_y = float(ry)
        self.direction = config.DIR_NONE
        self.next_direction = config.DIR_NONE
        self.move_timer = 0.0
        self.clear_trail()
        self.alive = True
        self.boost_timer = 0.0
