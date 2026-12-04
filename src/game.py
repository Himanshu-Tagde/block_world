"""Main Game controller managing states, levels, loop, and coordination."""

import asyncio
import random
import sys
from typing import List, Optional, Tuple
import pygame
import config
from src.collision import check_enemy_eliminations, check_player_collisions
from src.effects import EffectsManager, SoundManager
from src.enemy import Enemy
from src.menu import MenuManager
from src.player import Player
from src.save_manager import SaveManager
from src.scoring import ScoreManager
from src.territory import TerritoryManager
from src.ui import HUD, WorldRenderer

STATE_MENU = "menu"
STATE_INSTRUCTIONS = "instructions"
STATE_SETTINGS = "settings"
STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_GAMEOVER = "gameover"
STATE_VICTORY = "victory"


class Game:
    """Top-level game engine coordinating logic, rendering, audio, and UI."""

    def __init__(self, headless: bool = False) -> None:
        self.headless = headless
        if not headless:
            pygame.init()
            pygame.display.set_caption(config.GAME_TITLE)
            if sys.platform == "emscripten":
                self.screen = pygame.display.set_mode((1280, 720))
            else:
                self.screen = pygame.display.set_mode(
                    (config.DEFAULT_WINDOW_WIDTH, config.DEFAULT_WINDOW_HEIGHT),
                    pygame.RESIZABLE,
                )
            self.clock = pygame.time.Clock()
        else:
            self.screen = None
            self.clock = None

        self.save_manager = SaveManager()
        self.sound = SoundManager(
            enabled=bool(self.save_manager.get("sound_enabled", True)),
            volume=float(self.save_manager.get("sfx_volume", 0.7)),
        )
        self.scoring = ScoreManager(high_score=int(self.save_manager.get("high_score", 0)))
        self.territory = TerritoryManager(config.GRID_COLS, config.GRID_ROWS)
        self.player = Player(config.GRID_COLS // 2, config.GRID_ROWS // 2)
        self.enemies: List[Enemy] = []
        self.effects = EffectsManager()

        if not headless:
            self.renderer = WorldRenderer()
            self.hud = HUD()
            self.menu = MenuManager()
        else:
            self.renderer = None
            self.hud = None
            self.menu = None

        self.state: str = STATE_MENU
        self.running: bool = True
        self.level_index: int = 0
        self.lives: int = config.INITIAL_LIVES
        self.last_bonus_points: int = 0
        self.emp_charges: int = config.EMP_INITIAL_CHARGES
        self.freeze_timer: float = 0.0
        self._swipe_anchor: Optional[Tuple[int, int]] = None
        self._active_finger: Optional[int] = None

    @property
    def current_level_cfg(self) -> dict:
        idx = min(self.level_index, len(config.LEVEL_CONFIGS) - 1)
        return config.LEVEL_CONFIGS[idx]

    def start_new_game(self) -> None:
        """Start a fresh run from Level 1."""
        self.scoring.reset_run()
        self.load_level(0)
        self.state = STATE_PLAYING

    def load_level(self, level_index: int) -> None:
        """Initialize grid, player, and enemies for the given level index."""
        self.level_index = max(0, min(level_index, len(config.LEVEL_CONFIGS) - 1))
        cfg = self.current_level_cfg

        cx, cy = config.GRID_COLS // 2, config.GRID_ROWS // 2
        self.territory.reset(cx, cy, config.PLAYER_START_RADIUS)
        self.player.respawn(cx, cy)
        self.lives = config.INITIAL_LIVES
        self.emp_charges = config.EMP_INITIAL_CHARGES
        self.freeze_timer = 0.0
        self.effects.clear()
        if self.hud is not None:
            self.hud.display_pct = self.territory.get_capture_percentage()

        self.enemies = []
        enemy_types = cfg["enemies"]
        speed_mult = cfg["speed_multiplier"]
        aggression = cfg["aggression"]

        spawn_zones = self._generate_enemy_spawns(len(enemy_types), cx, cy)
        self.territory.generate_terrain(
            level=cfg["level"],
            player_center=(cx, cy),
            avoid_points=spawn_zones,
        )
        for etype, (ex, ey) in zip(enemy_types, spawn_zones):
            self.territory.paint_enemy_territory(ex, ey, radius=1)
            self.enemies.append(Enemy(etype, ex, ey, speed_mult, aggression))

    def _generate_enemy_spawns(
        self, count: int, player_x: int, player_y: int
    ) -> List[Tuple[int, int]]:
        """Pick spread-out spawn coordinates away from the player's starting zone."""
        candidates = [
            (6, 6),
            (config.GRID_COLS - 7, 6),
            (6, config.GRID_ROWS - 7),
            (config.GRID_COLS - 7, config.GRID_ROWS - 7),
            (config.GRID_COLS // 2, 5),
            (config.GRID_COLS // 2, config.GRID_ROWS - 6),
            (7, config.GRID_ROWS // 2),
            (config.GRID_COLS - 8, config.GRID_ROWS // 2),
        ]
        random.shuffle(candidates)
        spawns: List[Tuple[int, int]] = []
        for x, y in candidates:
            if abs(x - player_x) + abs(y - player_y) >= 14:
                spawns.append((x, y))
            if len(spawns) == count:
                break
        while len(spawns) < count:
            rx = random.randint(3, config.GRID_COLS - 4)
            ry = random.randint(3, config.GRID_ROWS - 4)
            if abs(rx - player_x) + abs(ry - player_y) >= 12:
                spawns.append((rx, ry))
        return spawns

    async def run(self) -> None:
        """Main 60 FPS game loop (async for pygbag web/mobile compatibility)."""
        tick_fps = 0 if sys.platform == "emscripten" else config.FPS
        while self.running:
            dt = self.clock.tick(tick_fps) / 1000.0
            dt = min(dt, 0.05)  # Cap delta time to prevent physics jumps

            self._handle_events()
            if self.state == STATE_PLAYING:
                self._update_playing(dt)
            self._render()
            await asyncio.sleep(0)

        self.save_manager.update_high_score(
            self.scoring.high_score, self.current_level_cfg["level"]
        )
        pygame.quit()

    def _handle_events(self) -> None:
        mouse_pos = pygame.mouse.get_pos()

        if self.state == STATE_MENU:
            self.menu.update_hover(self.menu.main_buttons, mouse_pos)
        elif self.state == STATE_INSTRUCTIONS:
            self.menu.update_hover(self.menu.instructions_buttons, mouse_pos)
        elif self.state == STATE_SETTINGS:
            self.menu.update_hover(self.menu.settings_buttons, mouse_pos)
        elif self.state == STATE_PAUSED:
            self.menu.update_hover(self.menu.pause_buttons, mouse_pos)
        elif self.state == STATE_GAMEOVER:
            self.menu.update_hover(self.menu.gameover_buttons, mouse_pos)
        elif self.state == STATE_VICTORY:
            self.menu.update_hover(self.menu.victory_buttons, mouse_pos)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.VIDEORESIZE:
                w = max(config.MIN_WINDOW_WIDTH, event.w)
                h = max(config.MIN_WINDOW_HEIGHT, event.h)
                self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
                continue

            if event.type == pygame.KEYDOWN:
                self._handle_keydown(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self._handle_mouse_click(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._swipe_anchor = None
            elif event.type == pygame.MOUSEMOTION and self.state == STATE_PLAYING:
                if pygame.mouse.get_pressed()[0] and self._swipe_anchor is not None:
                    self._process_swipe(event.pos)
            elif event.type == pygame.FINGERDOWN and self.state == STATE_PLAYING:
                if self.screen is not None:
                    w, h = self.screen.get_size()
                    self._active_finger = event.finger_id
                    self._swipe_anchor = (int(event.x * w), int(event.y * h))
            elif event.type == pygame.FINGERMOTION and self.state == STATE_PLAYING:
                if self.screen is not None and event.finger_id == self._active_finger:
                    w, h = self.screen.get_size()
                    self._process_swipe((int(event.x * w), int(event.y * h)))
            elif event.type == pygame.FINGERUP:
                if event.finger_id == self._active_finger:
                    self._active_finger = None
                    self._swipe_anchor = None

    def _process_swipe(self, pos: Tuple[int, int]) -> None:
        """Convert touch/mouse swipe gestures into 4-way grid steering."""
        if self._swipe_anchor is None:
            self._swipe_anchor = pos
            return
        dx = pos[0] - self._swipe_anchor[0]
        dy = pos[1] - self._swipe_anchor[1]
        if max(abs(dx), abs(dy)) < 22:
            return
        if abs(dx) > abs(dy):
            self.player.set_direction(config.DIR_RIGHT if dx > 0 else config.DIR_LEFT)
        else:
            self.player.set_direction(config.DIR_DOWN if dy > 0 else config.DIR_UP)
        self._swipe_anchor = pos

    def _handle_keydown(self, key: int) -> None:
        if self.state == STATE_PLAYING:
            if key in (pygame.K_w, pygame.K_UP):
                self.player.set_direction(config.DIR_UP)
            elif key in (pygame.K_s, pygame.K_DOWN):
                self.player.set_direction(config.DIR_DOWN)
            elif key in (pygame.K_a, pygame.K_LEFT):
                self.player.set_direction(config.DIR_LEFT)
            elif key in (pygame.K_d, pygame.K_RIGHT):
                self.player.set_direction(config.DIR_RIGHT)
            elif key == pygame.K_SPACE:
                self.trigger_emp()
            elif key == pygame.K_ESCAPE:
                self.sound.play("click")
                self.state = STATE_PAUSED
        elif self.state == STATE_PAUSED and key == pygame.K_ESCAPE:
            self.sound.play("click")
            self.state = STATE_PLAYING
        elif self.state in (STATE_INSTRUCTIONS, STATE_SETTINGS) and key == pygame.K_ESCAPE:
            self.sound.play("click")
            self.state = STATE_MENU

    def _handle_mouse_click(self, pos: Tuple[int, int]) -> None:
        if self.state == STATE_PLAYING:
            if self.hud is not None:
                if self.hud.pause_rect.collidepoint(pos):
                    self.sound.play("click")
                    self.state = STATE_PAUSED
                    return
                if (
                    self.hud.emp_rect.collidepoint(pos)
                    or self.hud.touch_emp_rect.collidepoint(pos)
                ):
                    self.trigger_emp()
                    return
            self._swipe_anchor = pos
            return

        action = None
        if self.state == STATE_MENU:
            action = self.menu.handle_click(self.menu.main_buttons, pos)
        elif self.state == STATE_INSTRUCTIONS:
            action = self.menu.handle_click(self.menu.instructions_buttons, pos)
        elif self.state == STATE_SETTINGS:
            action = self.menu.handle_click(self.menu.settings_buttons, pos)
        elif self.state == STATE_PAUSED:
            action = self.menu.handle_click(self.menu.pause_buttons, pos)
        elif self.state == STATE_GAMEOVER:
            action = self.menu.handle_click(self.menu.gameover_buttons, pos)
        elif self.state == STATE_VICTORY:
            action = self.menu.handle_click(self.menu.victory_buttons, pos)

        if action is None:
            return

        self.sound.play("click")
        self._dispatch_action(action)

    def _dispatch_action(self, action: str) -> None:
        if action == "start":
            self.start_new_game()
        elif action == "instructions":
            self.state = STATE_INSTRUCTIONS
        elif action == "settings":
            self.state = STATE_SETTINGS
        elif action == "back":
            self.state = STATE_MENU
        elif action == "resume":
            self.state = STATE_PLAYING
        elif action == "restart":
            if self.state == STATE_GAMEOVER:
                self.start_new_game()
            else:
                self.load_level(self.level_index)
                self.state = STATE_PLAYING
        elif action == "next_level":
            if self.level_index + 1 < len(config.LEVEL_CONFIGS):
                self.load_level(self.level_index + 1)
                self.state = STATE_PLAYING
            else:
                self.start_new_game()
        elif action == "main_menu":
            self.state = STATE_MENU
        elif action == "exit":
            self.running = False
        elif action == "toggle_sound":
            cur = not bool(self.save_manager.get("sound_enabled", True))
            self.save_manager.set("sound_enabled", cur)
            self.sound.set_enabled(cur)
        elif action == "toggle_grid":
            cur = not bool(self.save_manager.get("show_grid", True))
            self.save_manager.set("show_grid", cur)
        elif action == "toggle_glow":
            cur = not bool(self.save_manager.get("glow_effects", True))
            self.save_manager.set("glow_effects", cur)

    def trigger_emp(self) -> bool:
        """Activate an EMP Shockwave around the player, stunning nearby enemies."""
        if self.emp_charges <= 0 or not self.player.alive:
            return False

        self.emp_charges -= 1
        px, py = self.player.grid_x, self.player.grid_y

        for enemy in self.enemies:
            dist = abs(enemy.grid_x - px) + abs(enemy.grid_y - py)
            if dist <= config.EMP_RADIUS:
                enemy.stun(config.EMP_STUN_SECONDS)

        # Clear nearby enemy territory within radius 3
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                if abs(dx) + abs(dy) <= 3:
                    gx, gy = px + dx, py + dy
                    if self.territory.get_cell(gx, gy) == config.CELL_ENEMY:
                        self.territory.set_cell(gx, gy, config.CELL_UNCLAIMED)

        wx = (self.player.visual_x + 0.5) * config.CELL_SIZE
        wy = (self.player.visual_y + 0.5) * config.CELL_SIZE
        self.effects.spawn_shockwave(
            wx, wy, max_radius=config.EMP_RADIUS * config.CELL_SIZE, color=config.COLOR_EMP
        )
        self.effects.spawn_burst(wx, wy, config.COLOR_EMP, count=20, speed=210.0)
        self.effects.add_floating_text("EMP SHOCKWAVE!", wx, wy - 16, config.COLOR_EMP)
        self.sound.play("capture")
        return True

    def step_simulation(self, dt: float) -> None:
        """Public simulation step used by both the main loop and unit tests."""
        self._update_playing(dt)

    def _update_playing(self, dt: float) -> None:
        self.scoring.update_survival(dt)
        self.effects.update(dt)
        if self.freeze_timer > 0.0:
            self.freeze_timer = max(0.0, self.freeze_timer - dt)

        stepped = self.player.update(dt, self.territory)
        if stepped:
            self._on_player_step()

        is_frozen = self.freeze_timer > 0.0
        for enemy in self.enemies:
            enemy.update(dt, self.territory, self.player, frozen=is_frozen)

        eliminated = check_enemy_eliminations(self.player, self.enemies)
        if eliminated:
            for enemy in eliminated:
                if enemy in self.enemies:
                    self.enemies.remove(enemy)
                    self.scoring.add_points(config.ENEMY_KILL_POINTS)
                    ex = (enemy.visual_x + 0.5) * config.CELL_SIZE
                    ey = (enemy.visual_y + 0.5) * config.CELL_SIZE
                    self.effects.spawn_burst(ex, ey, enemy.color, count=26, speed=230.0)
                    self.effects.spawn_burst(ex, ey, (255, 255, 255), count=10, speed=150.0)
                    self.effects.add_floating_text(
                        f"{enemy.enemy_type.upper()} KILLED! +{config.ENEMY_KILL_POINTS}",
                        ex,
                        ey - 14,
                        config.COLOR_TEXT_GOLD,
                    )
            self.sound.play("capture")
            self.effects.trigger_flash(config.COLOR_TEXT_GOLD, intensity=45.0)
            self.save_manager.update_high_score(
                self.scoring.high_score, self.current_level_cfg["level"]
            )

        collision = check_player_collisions(self.player, self.enemies)
        if collision is not None:
            self._handle_player_death(collision[1])

    def _on_player_step(self) -> None:
        px, py = self.player.grid_x, self.player.grid_y
        cell = self.territory.get_cell(px, py)
        terrain_type = self.territory.get_terrain(px, py)

        if terrain_type == config.TERRAIN_BOOST:
            was_boosted = self.player.boost_timer > 0.4
            self.player.activate_boost()
            wx = (px + 0.5) * config.CELL_SIZE
            wy = (py + 0.5) * config.CELL_SIZE
            self.effects.spawn_burst(wx, wy, config.COLOR_TERRAIN_BOOST, count=10, speed=130.0)
            if not was_boosted:
                self.effects.add_floating_text("HYPER BOOST!", wx, wy - 12, config.COLOR_TERRAIN_BOOST)
        elif terrain_type == config.TERRAIN_FREEZE:
            self.territory.set_terrain(px, py, config.TERRAIN_NORMAL)
            self.freeze_timer = config.FREEZE_DURATION_SECONDS
            wx = (px + 0.5) * config.CELL_SIZE
            wy = (py + 0.5) * config.CELL_SIZE
            self.effects.spawn_burst(wx, wy, config.COLOR_TERRAIN_FREEZE, count=18, speed=170.0)
            self.effects.trigger_flash(config.COLOR_TERRAIN_FREEZE, intensity=45.0)
            self.effects.add_floating_text("TIME FREEZE!", wx, wy - 14, config.COLOR_TERRAIN_FREEZE)
            self.sound.play("capture")

        if cell != config.CELL_PLAYER:
            self.territory.set_cell(px, py, config.CELL_TRAIL)
            self.player.add_trail_cell(px, py)
            self.sound.play("move")
        else:
            if self.player.is_outside and self.player.trail:
                trail_len = len(self.player.trail)
                enemy_positions = [(e.grid_x, e.grid_y) for e in self.enemies]
                captured_count, captured_cells = self.territory.capture_territory(
                    self.player.trail, enemy_positions
                )
                info = self.territory.last_capture_info
                self.player.clear_trail()

                pts, label = self.scoring.award_capture(
                    captured_count,
                    trail_len,
                    stolen_enemy_cells=info["stolen_enemy_count"],
                    bonus_nodes=info["bonus_nodes_claimed"],
                )
                self.sound.play("capture")
                self.save_manager.update_high_score(
                    self.scoring.high_score, self.current_level_cfg["level"]
                )

                wx = (px + 0.5) * config.CELL_SIZE
                wy = (py + 0.5) * config.CELL_SIZE
                if label:
                    self.effects.add_floating_text(label, wx, wy - 12, config.COLOR_TEXT_ACCENT)
                self.effects.spawn_burst(wx, wy, config.COLOR_PLAYER_BODY, count=16)
                self.effects.spawn_capture_wave(captured_cells, px, py)

                if captured_count >= config.CAPTURE_OVERDRIVE_THRESHOLD:
                    self.player.activate_boost(config.CAPTURE_OVERDRIVE_DURATION)
                    self.effects.add_floating_text(
                        "OVERDRIVE!", wx, wy - 30, config.COLOR_TEXT_GOLD
                    )

                if (
                    captured_count >= config.EMP_CHARGE_CAPTURE_THRESHOLD
                    or info["bonus_nodes_claimed"] > 0
                ):
                    if self.emp_charges < config.EMP_MAX_CHARGES:
                        self.emp_charges += 1
                        self.effects.add_floating_text(
                            "+1 EMP CHARGE!", wx, wy - 44, config.COLOR_EMP
                        )

                if info["blocked_by_enemies"]:
                    bx, by = info["blocked_by_enemies"][0]
                    self.effects.add_floating_text(
                        "POCKET BLOCKED!",
                        (bx + 0.5) * config.CELL_SIZE,
                        (by + 0.5) * config.CELL_SIZE - 14,
                        config.COLOR_TEXT_WARNING,
                    )

                self._check_level_complete()
            else:
                self.player.is_outside = False

    def _check_level_complete(self) -> None:
        pct = self.territory.get_capture_percentage()
        cfg = self.current_level_cfg
        if pct >= cfg["target_percent"]:
            self.last_bonus_points = self.scoring.award_level_complete(cfg["bonus_points"])
            self.save_manager.update_high_score(
                self.scoring.high_score, cfg["level"]
            )
            self.sound.play("level_complete")
            self.effects.trigger_flash(config.COLOR_TEXT_SUCCESS, intensity=80.0)
            self.state = STATE_VICTORY

    def _handle_player_death(self, hit_pos: Tuple[int, int]) -> None:
        self.territory.clear_trail(self.player.trail)
        self.player.clear_trail()
        self.lives -= 1

        wx = (hit_pos[0] + 0.5) * config.CELL_SIZE
        wy = (hit_pos[1] + 0.5) * config.CELL_SIZE
        self.effects.spawn_burst(wx, wy, config.COLOR_TEXT_WARNING, count=22, speed=210.0)
        self.effects.trigger_flash(config.COLOR_TEXT_WARNING, intensity=95.0)
        self.sound.play("collision")
        self.sound.play("death")

        self.save_manager.update_high_score(
            self.scoring.high_score, self.current_level_cfg["level"]
        )

        if self.lives <= 0:
            self.player.alive = False
            self.state = STATE_GAMEOVER
        else:
            sx, sy = self.territory.find_safe_spawn(
                self.player.start_x, self.player.start_y
            )
            self.player.respawn(sx, sy)
            self.effects.add_floating_text(
                f"LIFE LOST! ({self.lives} LEFT)",
                (sx + 0.5) * config.CELL_SIZE,
                (sy + 0.5) * config.CELL_SIZE - 14,
                config.COLOR_TEXT_WARNING,
            )

    def _render(self) -> None:
        if self.headless or self.screen is None:
            return

        if self.state == STATE_MENU:
            self.menu.draw_main_menu(
                self.screen,
                self.scoring.high_score,
                int(self.save_manager.get("best_level", 1)),
            )
        elif self.state == STATE_INSTRUCTIONS:
            self.menu.draw_instructions(self.screen)
        elif self.state == STATE_SETTINGS:
            self.menu.draw_settings(
                self.screen,
                bool(self.save_manager.get("sound_enabled", True)),
                bool(self.save_manager.get("show_grid", True)),
                bool(self.save_manager.get("glow_effects", True)),
            )
        else:
            self.screen.fill(config.COLOR_BG)
            cfg = self.current_level_cfg
            pct = self.territory.get_capture_percentage()

            self.hud.draw(
                self.screen,
                self.scoring.score,
                self.scoring.high_score,
                cfg["level"],
                len(config.LEVEL_CONFIGS),
                pct,
                cfg["target_percent"],
                self.lives,
                combo=self.scoring.combo,
                overdrive_timer=self.player.boost_timer,
                emp_charges=self.emp_charges,
                freeze_timer=self.freeze_timer,
            )
            self.renderer.render(
                self.screen,
                self.territory,
                self.player,
                self.enemies,
                self.effects,
                show_grid=bool(self.save_manager.get("show_grid", True)),
                glow_effects=bool(self.save_manager.get("glow_effects", True)),
                freeze_timer=self.freeze_timer,
            )
            if self.state == STATE_PLAYING:
                self.hud.draw_touch_controls(self.screen, self.emp_charges)

            if self.state == STATE_PAUSED:
                self.menu.draw_pause_menu(self.screen)
            elif self.state == STATE_GAMEOVER:
                self.menu.draw_game_over(
                    self.screen,
                    self.scoring.score,
                    self.scoring.high_score,
                    pct,
                    self.scoring.levels_completed,
                )
            elif self.state == STATE_VICTORY:
                is_final = self.level_index + 1 >= len(config.LEVEL_CONFIGS)
                self.menu.draw_victory(
                    self.screen,
                    cfg["level"],
                    is_final,
                    pct,
                    self.last_bonus_points,
                    self.scoring.score,
                )

        pygame.display.flip()
