"""AI decision-making behaviors for enemy bots."""

import random
from typing import List, Tuple
import config

DIRECTIONS = [config.DIR_UP, config.DIR_DOWN, config.DIR_LEFT, config.DIR_RIGHT]


def _manhattan(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _valid_moves(
    x: int,
    y: int,
    current_dir: Tuple[int, int],
    cols: int,
    rows: int,
    avoid_player_territory: bool,
    grid: List[List[int]],
    terrain: List[List[int]] | None = None,
) -> List[Tuple[int, int]]:
    """Return valid cardinal directions within bounds, avoiding walls and instant reversal."""
    candidates: List[Tuple[int, int]] = []
    reverse_dir = (-current_dir[0], -current_dir[1])

    for dx, dy in DIRECTIONS:
        nx, ny = x + dx, y + dy
        if 0 <= nx < cols and 0 <= ny < rows:
            if terrain is not None and terrain[ny][nx] == config.TERRAIN_WALL:
                continue
            if avoid_player_territory and grid[ny][nx] == config.CELL_PLAYER:
                continue
            if (dx, dy) != reverse_dir:
                candidates.append((dx, dy))

    if not candidates:
        # Allow reversal if cornered, still never enter walls or (when forbidden) player territory
        for dx, dy in DIRECTIONS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < cols and 0 <= ny < rows:
                if terrain is not None and terrain[ny][nx] == config.TERRAIN_WALL:
                    continue
                if avoid_player_territory and grid[ny][nx] == config.CELL_PLAYER:
                    continue
                candidates.append((dx, dy))

    return candidates


def choose_patrol_direction(
    x: int,
    y: int,
    current_dir: Tuple[int, int],
    grid: List[List[int]],
    cols: int,
    rows: int,
    terrain: List[List[int]] | None = None,
) -> Tuple[int, int]:
    """Enemy 1 (Patrol): Moves mostly straight, turns at boundaries or randomly."""
    valid = _valid_moves(
        x, y, current_dir, cols, rows, avoid_player_territory=True, grid=grid, terrain=terrain
    )
    if not valid:
        return config.DIR_NONE

    if current_dir in valid and random.random() < 0.82:
        return current_dir
    return random.choice(valid)


def choose_hunter_direction(
    x: int,
    y: int,
    current_dir: Tuple[int, int],
    grid: List[List[int]],
    cols: int,
    rows: int,
    trail: List[Tuple[int, int]],
    player_pos: Tuple[int, int],
    aggression: float,
    terrain: List[List[int]] | None = None,
) -> Tuple[int, int]:
    """Enemy 2 (Hunter): Detects exposed player trails and steers to intercept them."""
    valid = _valid_moves(
        x, y, current_dir, cols, rows, avoid_player_territory=False, grid=grid, terrain=terrain
    )
    if not valid:
        return config.DIR_NONE

    # Detection radius scales with level aggression
    detect_radius = int(14 + aggression * 22)

    target: Tuple[int, int] | None = None
    if trail:
        # Find nearest exposed trail cell
        best_dist = detect_radius + 1
        for tx, ty in trail:
            d = _manhattan((x, y), (tx, ty))
            if d < best_dist:
                best_dist = d
                target = (tx, ty)

        # Also consider intercepting the player head if close
        if target is None and _manhattan((x, y), player_pos) <= detect_radius:
            target = player_pos

    if target is not None and random.random() < (0.65 + 0.30 * aggression):
        # Pick the valid move that minimizes distance to target
        best_move = min(
            valid,
            key=lambda d: _manhattan((x + d[0], y + d[1]), target),  # type: ignore[arg-type]
        )
        return best_move

    return choose_patrol_direction(x, y, current_dir, grid, cols, rows, terrain=terrain)


def choose_guard_direction(
    x: int,
    y: int,
    current_dir: Tuple[int, int],
    grid: List[List[int]],
    cols: int,
    rows: int,
    trail: List[Tuple[int, int]],
    player_pos: Tuple[int, int],
    player_center: Tuple[int, int],
    aggression: float,
    terrain: List[List[int]] | None = None,
) -> Tuple[int, int]:
    """Enemy 3 (Guard): Patrols near player's territory perimeter and intercepts nearby trails."""
    valid = _valid_moves(
        x, y, current_dir, cols, rows, avoid_player_territory=True, grid=grid, terrain=terrain
    )
    if not valid:
        return config.DIR_NONE

    # If player leaves territory nearby, intercept!
    if trail:
        nearest_trail = min(trail, key=lambda t: _manhattan((x, y), t))
        if _manhattan((x, y), nearest_trail) <= int(10 + aggression * 14):
            return min(valid, key=lambda d: _manhattan((x + d[0], y + d[1]), nearest_trail))

    # Otherwise orbit near player's territory / player position at a guard distance
    dist_to_player = _manhattan((x, y), player_pos)
    ideal_dist = 8
    if dist_to_player > ideal_dist + 4:
        # Move closer to player's territory
        if random.random() < 0.7:
            return min(valid, key=lambda d: _manhattan((x + d[0], y + d[1]), player_center))
    elif dist_to_player < 4:
        # Keep slight spacing when player is inside safe zone
        return max(valid, key=lambda d: _manhattan((x + d[0], y + d[1]), player_pos))

    if current_dir in valid and random.random() < 0.72:
        return current_dir
    return random.choice(valid)
