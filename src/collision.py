"""Collision detection between enemies, player, and exposed trails."""

from typing import Iterable, List, Optional, Tuple


def check_player_collisions(
    player,
    enemies: Iterable,
) -> Optional[Tuple[str, Tuple[int, int]]]:
    """
    Check if any enemy destroys the player or their exposed trail.

    Rules:
    - Enemy touching the player's exposed trail destroys the player.
    - Player touching an enemy while outside safe territory results in death,
      unless Overdrive / Hyper Boost is active (which destroys the enemy instead).

    Returns:
        ("trail_hit", pos) or ("body_hit", pos) if fatal collision occurred, else None.
    """
    if not player.alive:
        return None

    player_pos = (player.grid_x, player.grid_y)
    overdrive = getattr(player, "boost_timer", 0.0) > 0.0

    for enemy in enemies:
        enemy_pos = (enemy.grid_x, enemy.grid_y)

        # Enemy touches exposed player trail
        if enemy_pos in player.trail_set:
            return ("trail_hit", enemy_pos)

        # Player touches enemy while outside safe territory (fatal unless Overdrive is active)
        if player.is_outside and not overdrive and enemy_pos == player_pos:
            return ("body_hit", player_pos)

    return None


def check_enemy_eliminations(player, enemies: Iterable) -> List:
    """
    Return enemies eliminated by the player this frame.

    Elimination occurs when:
    - The player touches an enemy's exposed trail (symmetric with enemy cutting player trail).
    - Overdrive / Hyper Boost is active and the player rams an enemy.
    - The player intercepts an enemy that stepped onto player territory (while player is safe).
    """
    if not player.alive:
        return []

    player_pos = (player.grid_x, player.grid_y)
    overdrive = getattr(player, "boost_timer", 0.0) > 0.0
    eliminated = []

    for enemy in enemies:
        enemy_pos = (enemy.grid_x, enemy.grid_y)
        enemy_trail = getattr(enemy, "trail_set", ())
        if player_pos in enemy_trail:
            eliminated.append(enemy)
            continue
        if overdrive:
            dist = abs(enemy.visual_x - player.visual_x) + abs(enemy.visual_y - player.visual_y)
            if enemy_pos == player_pos or dist <= 1.15:
                eliminated.append(enemy)
        elif not player.is_outside and enemy_pos == player_pos:
            eliminated.append(enemy)

    return eliminated
