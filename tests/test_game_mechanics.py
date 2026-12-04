"""Unit tests for player movement, territory capture, collision, and level progression."""

import sys
import unittest
from pathlib import Path

# Ensure territory_survival is on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config
from src.collision import check_enemy_eliminations, check_player_collisions
from src.enemy import Enemy
from src.game import Game, STATE_GAMEOVER, STATE_PLAYING, STATE_VICTORY
from src.player import Player
from src.territory import TerritoryManager


class TestPlayerMovement(unittest.TestCase):
    def test_step_and_prevent_instant_reversal(self) -> None:
        player = Player(30, 20)
        player.set_direction(config.DIR_RIGHT)
        stepped = player.update(config.PLAYER_MOVE_DELAY)
        self.assertTrue(stepped)
        self.assertEqual((player.grid_x, player.grid_y), (31, 20))

        # Attempt instant 180-degree reversal (LEFT while moving RIGHT)
        player.set_direction(config.DIR_LEFT)
        player.update(config.PLAYER_MOVE_DELAY)
        # Should continue RIGHT instead of reversing
        self.assertEqual((player.grid_x, player.grid_y), (32, 20))

    def test_world_boundary_clamping(self) -> None:
        player = Player(0, 0)
        player.set_direction(config.DIR_LEFT)
        stepped = player.update(config.PLAYER_MOVE_DELAY)
        self.assertFalse(stepped)
        self.assertEqual((player.grid_x, player.grid_y), (0, 0))


class TestTerritoryCapture(unittest.TestCase):
    def test_enclosed_loop_capture_does_not_fill_map(self) -> None:
        tm = TerritoryManager(60, 40)
        tm.reset(30, 20, radius=2)  # 5x5: x in [28..32], y in [18..22] -> 25 cells

        # Draw a trail extending right from (32,18) -> (35,18) -> (35,22) -> (32,22)
        trail = [
            (33, 18), (34, 18), (35, 18),
            (35, 19), (35, 20), (35, 21), (35, 22),
            (34, 22), (33, 22),
        ]
        for tx, ty in trail:
            tm.set_cell(tx, ty, config.CELL_TRAIL)

        count, _ = tm.capture_territory(trail)
        # Trail = 9 cells, enclosed interior (33..34, 19..21) = 2 * 3 = 6 cells -> total 15
        self.assertEqual(count, 15)
        self.assertEqual(tm.player_cell_count, 25 + 15)
        # Outside cell must remain unclaimed
        self.assertEqual(tm.get_cell(0, 0), config.CELL_UNCLAIMED)
        self.assertEqual(tm.get_cell(36, 20), config.CELL_UNCLAIMED)

    def test_enemy_inside_enclosed_pocket_blocks_capture_of_that_pocket(self) -> None:
        tm = TerritoryManager(60, 40)
        tm.reset(30, 20, radius=2)

        trail = [
            (33, 18), (34, 18), (35, 18),
            (35, 19), (35, 20), (35, 21), (35, 22),
            (34, 22), (33, 22),
        ]
        # Place an enemy inside the enclosed pocket at (34, 20)
        count, _ = tm.capture_territory(trail, enemy_positions=[(34, 20)])
        # Only the 9 trail cells are converted; the interior pocket with the enemy is NOT captured
        self.assertEqual(count, 9)
        self.assertEqual(tm.get_cell(34, 20), config.CELL_UNCLAIMED)
        self.assertEqual(tm.last_capture_info["blocked_by_enemies"], [(34, 20)])

    def test_wall_blocks_player_and_excludes_from_claimable(self) -> None:
        tm = TerritoryManager(60, 40)
        tm.reset(30, 20, radius=2)
        tm.set_terrain(33, 20, config.TERRAIN_WALL)
        self.assertEqual(tm.claimable_cells, tm.total_cells - 1)

        player = Player(32, 20)
        player.set_direction(config.DIR_RIGHT)
        stepped = player.update(config.PLAYER_MOVE_DELAY, tm)
        self.assertFalse(stepped)
        self.assertEqual((player.grid_x, player.grid_y), (32, 20))

    def test_bonus_node_and_stolen_enemy_capture(self) -> None:
        tm = TerritoryManager(60, 40)
        tm.reset(30, 20, radius=2)
        tm.set_terrain(34, 20, config.TERRAIN_BONUS)
        tm.set_cell(33, 20, config.CELL_ENEMY)

        trail = [
            (33, 18), (34, 18), (35, 18),
            (35, 19), (35, 20), (35, 21), (35, 22),
            (34, 22), (33, 22),
        ]
        count, _ = tm.capture_territory(trail)
        self.assertEqual(count, 15)
        self.assertEqual(tm.last_capture_info["bonus_nodes_claimed"], 1)
        self.assertEqual(tm.last_capture_info["stolen_enemy_count"], 1)
        self.assertEqual(tm.get_terrain(34, 20), config.TERRAIN_NORMAL)

    def test_boost_pad_accelerates_player(self) -> None:
        player = Player(30, 20)
        player.activate_boost(2.0)
        self.assertGreater(player.boost_timer, 0.0)
        player.set_direction(config.DIR_RIGHT)
        # Boosted player steps faster than normal PLAYER_MOVE_DELAY
        stepped = player.update(config.PLAYER_MOVE_DELAY / config.BOOST_SPEED_MULTIPLIER + 0.001)
        self.assertTrue(stepped)
        self.assertEqual((player.grid_x, player.grid_y), (31, 20))


class TestCollision(unittest.TestCase):
    def test_enemy_hits_exposed_trail(self) -> None:
        player = Player(30, 20)
        player.add_trail_cell(33, 20)
        enemy = Enemy("patrol", 33, 20)
        hit = check_player_collisions(player, [enemy])
        self.assertIsNotNone(hit)
        self.assertEqual(hit[0], "trail_hit")

    def test_player_safe_inside_territory(self) -> None:
        player = Player(30, 20)
        player.is_outside = False
        enemy = Enemy("patrol", 30, 20)
        hit = check_player_collisions(player, [enemy])
        self.assertIsNone(hit)
        eliminated = check_enemy_eliminations(player, [enemy])
        self.assertEqual(eliminated, [enemy])

    def test_overdrive_rams_and_kills_enemy(self) -> None:
        player = Player(34, 20)
        player.is_outside = True
        player.activate_boost(2.0)
        guard = Enemy("guard", 34, 20)

        # Should not kill player when Overdrive is active
        self.assertIsNone(check_player_collisions(player, [guard]))
        # Should eliminate the guard
        self.assertEqual(check_enemy_eliminations(player, [guard]), [guard])

    def test_patrol_and_guard_blocked_from_player_territory(self) -> None:
        tm = TerritoryManager(60, 40)
        tm.reset(30, 20, radius=2)
        player = Player(30, 20)

        # Surround (27, 20) on 3 sides with player territory/walls so only reversing left is valid
        tm.set_cell(27, 19, config.CELL_PLAYER)
        tm.set_cell(27, 21, config.CELL_PLAYER)

        for etype in ("patrol", "guard"):
            enemy = Enemy(etype, 27, 20)
            enemy.direction = config.DIR_RIGHT  # Facing directly into CELL_PLAYER at (28, 20)
            for _ in range(10):
                enemy._step(tm, player)
                self.assertNotEqual(tm.get_cell(enemy.grid_x, enemy.grid_y), config.CELL_PLAYER)

    def test_enemy_claims_continuous_domain_without_gaps(self) -> None:
        tm = TerritoryManager(60, 40)
        tm.reset(30, 20, radius=2)
        tm.paint_enemy_territory(10, 10, radius=1)
        player = Player(30, 20)
        enemy = Enemy("patrol", 10, 10)
        visited = []
        for _ in range(6):
            enemy._step(tm, player)
            visited.append((enemy.grid_x, enemy.grid_y))
        # Every stepped cell is either already CELL_ENEMY or in the live continuous trail
        for vx, vy in visited:
            self.assertTrue(
                tm.get_cell(vx, vy) == config.CELL_ENEMY or (vx, vy) in enemy.trail_set
            )

    def test_player_cuts_enemy_trail_to_kill_enemy(self) -> None:
        player = Player(12, 10)
        player.is_outside = True
        enemy = Enemy("patrol", 14, 10)
        enemy.trail.append((12, 10))
        enemy.trail_set.add((12, 10))

        self.assertEqual(check_enemy_eliminations(player, [enemy]), [enemy])


class TestLevelProgression(unittest.TestCase):
    def test_lives_and_game_over(self) -> None:
        game = Game(headless=True)
        game.start_new_game()
        self.assertEqual(game.state, STATE_PLAYING)
        self.assertEqual(game.lives, 3)

        # Simulate 3 deaths
        game.player.add_trail_cell(35, 20)
        game._handle_player_death((35, 20))
        self.assertEqual(game.lives, 2)
        self.assertEqual(game.state, STATE_PLAYING)

        game._handle_player_death((35, 20))
        self.assertEqual(game.lives, 1)

        game._handle_player_death((35, 20))
        self.assertEqual(game.lives, 0)
        self.assertEqual(game.state, STATE_GAMEOVER)

    def test_level_completion_at_target_percent(self) -> None:
        game = Game(headless=True)
        game.start_new_game()
        # Level 1 requires 20% of 2400 = 480 cells
        for y in range(24):
            for x in range(20):
                game.territory.set_cell(x, y, config.CELL_PLAYER)

        game._check_level_complete()
        self.assertEqual(game.state, STATE_VICTORY)
        self.assertEqual(game.scoring.levels_completed, 1)

    def test_emp_shockwave_stuns_nearby_enemies_and_consumes_charge(self) -> None:
        game = Game(headless=True)
        game.start_new_game()
        self.assertEqual(game.emp_charges, config.EMP_INITIAL_CHARGES)

        near_enemy = Enemy("patrol", game.player.grid_x + 3, game.player.grid_y)
        far_enemy = Enemy("patrol", game.player.grid_x + 20, game.player.grid_y)
        game.enemies = [near_enemy, far_enemy]

        triggered = game.trigger_emp()
        self.assertTrue(triggered)
        self.assertEqual(game.emp_charges, config.EMP_INITIAL_CHARGES - 1)
        self.assertGreater(near_enemy.stun_timer, 0.0)
        self.assertEqual(far_enemy.stun_timer, 0.0)

        # Stunned enemy does not move during update
        nx, ny = near_enemy.grid_x, near_enemy.grid_y
        near_enemy.update(0.5, game.territory, game.player)
        self.assertEqual((near_enemy.grid_x, near_enemy.grid_y), (nx, ny))

    def test_time_freeze_orb_freezes_enemies(self) -> None:
        game = Game(headless=True)
        game.start_new_game()
        px, py = game.player.grid_x, game.player.grid_y
        game.territory.set_terrain(px + 1, py, config.TERRAIN_FREEZE)
        game.player.set_direction(config.DIR_RIGHT)
        game.step_simulation(config.PLAYER_MOVE_DELAY + 0.001)

        self.assertGreater(game.freeze_timer, 0.0)
        self.assertEqual(game.territory.get_terrain(px + 1, py), config.TERRAIN_NORMAL)

        # Frozen enemy does not move
        enemy = game.enemies[0]
        ex, ey = enemy.grid_x, enemy.grid_y
        game.step_simulation(0.5)
        self.assertEqual((enemy.grid_x, enemy.grid_y), (ex, ey))

    def test_swipe_steering_changes_player_direction(self) -> None:
        game = Game(headless=True)
        game.start_new_game()
        game._process_swipe((100, 100))
        game._process_swipe((150, 105))  # Right swipe
        self.assertEqual(game.player.next_direction, config.DIR_RIGHT)
        game.player.update(config.PLAYER_MOVE_DELAY)
        game._process_swipe((150, 160))  # Down swipe
        self.assertEqual(game.player.next_direction, config.DIR_DOWN)


if __name__ == "__main__":
    unittest.main()
