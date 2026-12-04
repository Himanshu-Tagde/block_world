"""In-game HUD and optimized world renderer."""

import math
import sys
from typing import Dict, Tuple
import pygame
import config

IS_WEB = sys.platform == "emscripten"


def _make_font(size: int, bold: bool = True) -> pygame.font.Font:
    """Use built-in font on web/emscripten for instant startup; Consolas on desktop."""
    if IS_WEB:
        return pygame.font.Font(None, size + 4)
    return pygame.font.SysFont("consolas", size, bold=bold)


class WorldRenderer:
    """Renders the 1200x800 arena onto an offscreen surface and centers it in the window."""

    def __init__(self) -> None:
        self.world_surface = pygame.Surface((config.WORLD_WIDTH, config.WORLD_HEIGHT))
        self.territory_surface = pygame.Surface((config.WORLD_WIDTH, config.WORLD_HEIGHT))
        self.grid_surface = self._build_grid_surface()
        self.popup_font = _make_font(18, bold=True)
        self._glow_cache: Dict[Tuple[int, Tuple[int, int, int], int], pygame.Surface] = {}

    def _get_glow_surface(
        self, radius: int, color: Tuple[int, int, int], alpha: int
    ) -> pygame.Surface:
        key = (radius, color, alpha)
        surf = self._glow_cache.get(key)
        if surf is None:
            surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*color, alpha), (radius, radius), radius)
            if len(self._glow_cache) > 64:
                self._glow_cache.clear()
            self._glow_cache[key] = surf
        return surf

    def _build_grid_surface(self) -> pygame.Surface:
        """Pre-render subtle grid lines and sector crosshairs once for 60 FPS performance."""
        surf = pygame.Surface((config.WORLD_WIDTH, config.WORLD_HEIGHT), pygame.SRCALPHA)
        cs = config.CELL_SIZE
        for x in range(0, config.WORLD_WIDTH + 1, cs):
            pygame.draw.line(surf, (*config.COLOR_GRID_LINE, 65), (x, 0), (x, config.WORLD_HEIGHT), 1)
        for y in range(0, config.WORLD_HEIGHT + 1, cs):
            pygame.draw.line(surf, (*config.COLOR_GRID_LINE, 65), (0, y), (config.WORLD_WIDTH, y), 1)
        # Subtle 5x5 sector intersection markers for spatial depth
        marker_color = (45, 65, 105, 95)
        for y in range(cs * 5, config.WORLD_HEIGHT, cs * 5):
            for x in range(cs * 5, config.WORLD_WIDTH, cs * 5):
                pygame.draw.line(surf, marker_color, (x - 3, y), (x + 3, y), 1)
                pygame.draw.line(surf, marker_color, (x, y - 3), (x, y + 3), 1)
        return surf

    def _rebuild_territory_surface(self, territory) -> None:
        """Redraw static territory cells and terrain features only when dirty."""
        self.territory_surface.fill(config.COLOR_ARENA_BG)
        cs = config.CELL_SIZE
        grid = territory.grid
        terrain = territory.terrain
        rows = territory.rows
        cols = territory.cols

        for y in range(rows):
            row = grid[y]
            t_row = terrain[y]
            py = y * cs
            for x in range(cols):
                px = x * cs
                t_type = t_row[x]

                # Solid monolith walls take precedence over ownership rendering
                if t_type == config.TERRAIN_WALL:
                    pygame.draw.rect(
                        self.territory_surface,
                        config.COLOR_TERRAIN_WALL,
                        (px + 1, py + 1, cs - 2, cs - 2),
                        border_radius=6,
                    )
                    pygame.draw.rect(
                        self.territory_surface,
                        config.COLOR_TERRAIN_WALL_TOP,
                        (px + 4, py + 3, cs - 8, 4),
                        border_radius=2,
                    )
                    pygame.draw.rect(
                        self.territory_surface,
                        config.COLOR_TERRAIN_WALL_BORDER,
                        (px + 1, py + 1, cs - 2, cs - 2),
                        1,
                        border_radius=6,
                    )
                    continue

                cell = row[x]
                if cell == config.CELL_PLAYER:
                    pygame.draw.rect(
                        self.territory_surface,
                        config.COLOR_PLAYER_TERRITORY,
                        (px, py, cs, cs),
                    )
                    # Subtle horizontal neon sheen instead of a blocky checkerboard
                    pygame.draw.line(
                        self.territory_surface,
                        config.COLOR_PLAYER_TERRITORY_INNER,
                        (px, py + cs // 2),
                        (px + cs - 1, py + cs // 2),
                        1,
                    )
                    # Draw bright neon edge where player territory borders non-player cells
                    if y == 0 or grid[y - 1][x] != config.CELL_PLAYER:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_PLAYER_TERRITORY_BORDER,
                            (px, py),
                            (px + cs - 1, py),
                            2,
                        )
                    if y == rows - 1 or grid[y + 1][x] != config.CELL_PLAYER:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_PLAYER_TERRITORY_BORDER,
                            (px, py + cs - 1),
                            (px + cs - 1, py + cs - 1),
                            2,
                        )
                    if x == 0 or row[x - 1] != config.CELL_PLAYER:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_PLAYER_TERRITORY_BORDER,
                            (px, py),
                            (px, py + cs - 1),
                            2,
                        )
                    if x == cols - 1 or row[x + 1] != config.CELL_PLAYER:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_PLAYER_TERRITORY_BORDER,
                            (px + cs - 1, py),
                            (px + cs - 1, py + cs - 1),
                            2,
                        )
                elif cell == config.CELL_ENEMY:
                    pygame.draw.rect(
                        self.territory_surface,
                        config.COLOR_ENEMY_TERRITORY,
                        (px, py, cs, cs),
                    )
                    pygame.draw.line(
                        self.territory_surface,
                        config.COLOR_ENEMY_TERRITORY_INNER,
                        (px + 2, py + cs - 3),
                        (px + cs - 3, py + 2),
                        1,
                    )
                    # Draw neon border only on outer edges of enemy domain
                    if y == 0 or grid[y - 1][x] != config.CELL_ENEMY:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_ENEMY_TERRITORY_BORDER,
                            (px, py),
                            (px + cs - 1, py),
                            2,
                        )
                    if y == rows - 1 or grid[y + 1][x] != config.CELL_ENEMY:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_ENEMY_TERRITORY_BORDER,
                            (px, py + cs - 1),
                            (px + cs - 1, py + cs - 1),
                            2,
                        )
                    if x == 0 or row[x - 1] != config.CELL_ENEMY:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_ENEMY_TERRITORY_BORDER,
                            (px, py),
                            (px, py + cs - 1),
                            2,
                        )
                    if x == cols - 1 or row[x + 1] != config.CELL_ENEMY:
                        pygame.draw.line(
                            self.territory_surface,
                            config.COLOR_ENEMY_TERRITORY_BORDER,
                            (px + cs - 1, py),
                            (px + cs - 1, py + cs - 1),
                            2,
                        )

                # Overlay special floor terrain (Boost pads & Energy nodes)
                if t_type == config.TERRAIN_BOOST:
                    cx_p, cy_p = px + cs // 2, py + cs // 2
                    pygame.draw.rect(
                        self.territory_surface,
                        (12, 58, 55),
                        (px + 2, py + 2, cs - 4, cs - 4),
                        border_radius=3,
                    )
                    pygame.draw.polygon(
                        self.territory_surface,
                        config.COLOR_TERRAIN_BOOST,
                        [(cx_p - 5, cy_p + 4), (cx_p, cy_p - 5), (cx_p + 5, cy_p + 4)],
                    )
                elif t_type == config.TERRAIN_BONUS:
                    cx_p, cy_p = px + cs // 2, py + cs // 2
                    pts = [
                        (cx_p, cy_p - 6),
                        (cx_p + 6, cy_p),
                        (cx_p, cy_p + 6),
                        (cx_p - 6, cy_p),
                    ]
                    pygame.draw.polygon(self.territory_surface, config.COLOR_TERRAIN_BONUS, pts)
                    pygame.draw.circle(self.territory_surface, (255, 250, 200), (cx_p, cy_p), 2)
                elif t_type == config.TERRAIN_FREEZE:
                    cx_p, cy_p = px + cs // 2, py + cs // 2
                    pygame.draw.circle(
                        self.territory_surface, (18, 44, 72), (cx_p, cy_p), 8
                    )
                    pygame.draw.circle(
                        self.territory_surface, config.COLOR_TERRAIN_FREEZE, (cx_p, cy_p), 6, 2
                    )
                    pygame.draw.line(
                        self.territory_surface,
                        (225, 250, 255),
                        (cx_p - 4, cy_p),
                        (cx_p + 4, cy_p),
                        1,
                    )
                    pygame.draw.line(
                        self.territory_surface,
                        (225, 250, 255),
                        (cx_p, cy_p - 4),
                        (cx_p, cy_p + 4),
                        1,
                    )

        territory.surface_dirty = False

    def render(
        self,
        screen: pygame.Surface,
        territory,
        player,
        enemies,
        effects,
        show_grid: bool = True,
        glow_effects: bool = True,
        freeze_timer: float = 0.0,
    ) -> pygame.Rect:
        """Render world to offscreen surface and blit centered onto screen."""
        if territory.surface_dirty:
            self._rebuild_territory_surface(territory)

        self.world_surface.blit(self.territory_surface, (0, 0))
        if show_grid:
            self.world_surface.blit(self.grid_surface, (0, 0))

        cs = config.CELL_SIZE

        pcx = int((player.visual_x + 0.5) * cs)
        pcy = int((player.visual_y + 0.5) * cs)

        # Draw enemy trails as smooth glowing ribbons
        for enemy in enemies:
            if enemy.trail:
                ecx = int((enemy.visual_x + 0.5) * cs)
                ecy = int((enemy.visual_y + 0.5) * cs)
                e_pts = [(int((tx + 0.5) * cs), int((ty + 0.5) * cs)) for tx, ty in enemy.trail]
                e_pts.append((ecx, ecy))
                core_col = (
                    min(255, enemy.color[0] + 90),
                    min(255, enemy.color[1] + 90),
                    min(255, enemy.color[2] + 90),
                )
                if len(e_pts) >= 2:
                    pygame.draw.lines(self.world_surface, enemy.color, False, e_pts, 8)
                    pygame.draw.lines(self.world_surface, core_col, False, e_pts, 3)
                for pt in e_pts:
                    pygame.draw.circle(self.world_surface, enemy.color, pt, 4)
                    pygame.draw.circle(self.world_surface, core_col, pt, 1)

        # Draw active player trail as a smooth continuous glowing light-ribbon
        if player.trail:
            ribbon_pts = [(int((tx + 0.5) * cs), int((ty + 0.5) * cs)) for tx, ty in player.trail]
            if player.alive:
                ribbon_pts.append((pcx, pcy))
            if len(ribbon_pts) >= 2:
                pygame.draw.lines(self.world_surface, config.COLOR_PLAYER_TRAIL, False, ribbon_pts, 12)
                pygame.draw.lines(self.world_surface, config.COLOR_PLAYER_TRAIL_CORE, False, ribbon_pts, 4)
            for pt in ribbon_pts:
                pygame.draw.circle(self.world_surface, config.COLOR_PLAYER_TRAIL, pt, 6)
                pygame.draw.circle(self.world_surface, config.COLOR_PLAYER_TRAIL_CORE, pt, 2)

        # Draw player character (smoothly interpolated orb + Overdrive shield)
        if player.alive:
            pulse = 1.0 + 0.12 * math.sin(player.pulse_timer * 6.0)
            if glow_effects:
                glow_r = int((18 if player.boost_timer > 0 else 14) * pulse)
                glow_col = (
                    config.COLOR_TEXT_GOLD
                    if player.boost_timer > 0
                    else config.COLOR_PLAYER_BODY
                )
                glow_surf = self._get_glow_surface(
                    glow_r, glow_col, 85 if player.boost_timer > 0 else 65
                )
                self.world_surface.blit(glow_surf, (pcx - glow_r, pcy - glow_r))

            if player.boost_timer > 0:
                shield_r = int(12 * pulse)
                pygame.draw.circle(self.world_surface, config.COLOR_TEXT_GOLD, (pcx, pcy), shield_r, 2)

            pygame.draw.circle(self.world_surface, config.COLOR_PLAYER_BODY, (pcx, pcy), 8)
            pygame.draw.circle(self.world_surface, config.COLOR_PLAYER_CORE, (pcx, pcy), 4)

        # Draw enemy bots with distinct shapes per AI type
        for enemy in enemies:
            ecx = int((enemy.visual_x + 0.5) * cs)
            ecy = int((enemy.visual_y + 0.5) * cs)
            pulse = 1.0 + 0.1 * math.sin(enemy.pulse_timer * 5.0)
            if glow_effects:
                glow_r = int(13 * pulse)
                glow_surf = self._get_glow_surface(glow_r, enemy.color, 60)
                self.world_surface.blit(glow_surf, (ecx - glow_r, ecy - glow_r))

            if enemy.enemy_type == "hunter":
                # Sharp diamond / arrowhead
                pts = [
                    (ecx, ecy - 9),
                    (ecx + 9, ecy),
                    (ecx, ecy + 9),
                    (ecx - 9, ecy),
                ]
                pygame.draw.polygon(self.world_surface, enemy.color, pts)
                pygame.draw.circle(self.world_surface, (255, 220, 230), (ecx, ecy), 3)
            elif enemy.enemy_type == "guard":
                # Rotating hexagonal shield
                angle_offset = enemy.pulse_timer * 1.8
                hex_pts = [
                    (
                        ecx + int(9 * math.cos(angle_offset + i * math.pi / 3)),
                        ecy + int(9 * math.sin(angle_offset + i * math.pi / 3)),
                    )
                    for i in range(6)
                ]
                pygame.draw.polygon(self.world_surface, enemy.color, hex_pts)
                pygame.draw.circle(self.world_surface, (240, 210, 255), (ecx, ecy), 4, 1)
            else:
                # Patrol: neon orb
                pygame.draw.circle(self.world_surface, enemy.color, (ecx, ecy), 8)
                pygame.draw.circle(self.world_surface, (255, 235, 190), (ecx, ecy), 3)

            if enemy.stun_timer > 0.0 or freeze_timer > 0.0:
                ring_col = (
                    config.COLOR_TERRAIN_FREEZE
                    if freeze_timer > 0.0
                    else config.COLOR_EMP
                )
                pygame.draw.circle(self.world_surface, ring_col, (ecx, ecy), 12, 2)

        # Draw particles, floating score popups, and flashes
        effects.draw(self.world_surface, self.popup_font)

        # Arena outer border
        pygame.draw.rect(
            self.world_surface,
            config.COLOR_BORDER,
            (0, 0, config.WORLD_WIDTH, config.WORLD_HEIGHT),
            2,
        )

        # Center & aspect-fit into window below HUD
        win_w, win_h = screen.get_size()
        avail_w = max(200, win_w - 24)
        avail_h = max(200, win_h - config.HUD_HEIGHT - 16)
        scale = min(avail_w / config.WORLD_WIDTH, avail_h / config.WORLD_HEIGHT)
        dest_w = int(config.WORLD_WIDTH * scale)
        dest_h = int(config.WORLD_HEIGHT * scale)
        dest_x = (win_w - dest_w) // 2
        dest_y = config.HUD_HEIGHT + (avail_h - dest_h) // 2

        if dest_w == config.WORLD_WIDTH and dest_h == config.WORLD_HEIGHT:
            screen.blit(self.world_surface, (dest_x, dest_y))
        elif IS_WEB:
            scaled = pygame.transform.scale(self.world_surface, (dest_w, dest_h))
            screen.blit(scaled, (dest_x, dest_y))
        else:
            scaled = pygame.transform.smoothscale(self.world_surface, (dest_w, dest_h))
            screen.blit(scaled, (dest_x, dest_y))

        return pygame.Rect(dest_x, dest_y, dest_w, dest_h)


class HUD:
    """Draws the detailed, smoothly animated top arcade status bar."""

    def __init__(self) -> None:
        self.font_label = _make_font(12, bold=True)
        self.font_value = _make_font(20, bold=True)
        self.font_small = _make_font(13, bold=True)
        self.display_pct: float = 0.0
        self.pause_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.emp_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.touch_emp_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)

    def draw(
        self,
        screen: pygame.Surface,
        score: int,
        high_score: int,
        level: int,
        total_levels: int,
        territory_pct: float,
        target_pct: float,
        lives: int,
        combo: int = 0,
        overdrive_timer: float = 0.0,
        emp_charges: int = 0,
        freeze_timer: float = 0.0,
    ) -> None:
        # Smoothly glide the displayed territory percentage
        self.display_pct += (territory_pct - self.display_pct) * 0.18
        if abs(territory_pct - self.display_pct) < 0.05:
            self.display_pct = territory_pct

        win_w = screen.get_width()
        hud_rect = pygame.Rect(0, 0, win_w, config.HUD_HEIGHT)
        pygame.draw.rect(screen, config.COLOR_HUD_BG, hud_rect)
        pygame.draw.line(
            screen,
            (32, 46, 76),
            (0, config.HUD_HEIGHT - 2),
            (win_w, config.HUD_HEIGHT - 2),
            1,
        )
        pygame.draw.line(
            screen,
            config.COLOR_PLAYER_TERRITORY_BORDER,
            (0, config.HUD_HEIGHT - 1),
            (win_w, config.HUD_HEIGHT - 1),
            1,
        )

        # Left stat cards
        self._draw_stat_card(screen, 16, 134, "SCORE", f"{score:,}", config.COLOR_TEXT_ACCENT)
        self._draw_stat_card(screen, 158, 134, "HIGH", f"{high_score:,}", config.COLOR_TEXT_GOLD)
        self._draw_stat_card(
            screen, 300, 92, "LEVEL", f"{level}/{total_levels}", config.COLOR_TEXT_PRIMARY
        )

        # Territory progress bar (centered)
        bar_w = min(320, max(170, win_w // 4))
        bar_h = 16
        bar_x = max(408, (win_w - bar_w) // 2)
        bar_y = 34

        pct_label = self.font_label.render(
            f"TERRITORY  {self.display_pct:.1f}% / {target_pct:.0f}%",
            True,
            config.COLOR_TEXT_PRIMARY,
        )
        screen.blit(pct_label, (bar_x + 2, 12))

        # Combo / Overdrive / Freeze live badges above/beside progress bar
        badge_x = bar_x + bar_w + 12
        if freeze_timer > 0.0:
            self._draw_badge(
                screen, badge_x, 18, f"FREEZE {freeze_timer:.1f}s", config.COLOR_TERRAIN_FREEZE
            )
            badge_x += 116
        elif overdrive_timer > 0.0:
            self._draw_badge(
                screen, badge_x, 18, f"OVERDRIVE {overdrive_timer:.1f}s", config.COLOR_TEXT_GOLD
            )
            badge_x += 136
        elif combo > 1:
            self._draw_badge(screen, badge_x, 18, f"COMBO x{combo}", config.COLOR_TEXT_SUCCESS)

        # EMP charges indicator (left of Lives)
        emp_x = win_w - 318
        if emp_x > bar_x + bar_w + 8:
            emp_rect = pygame.Rect(emp_x, 10, 94, 44)
            self.emp_rect = emp_rect
            pygame.draw.rect(screen, (20, 26, 44), emp_rect, border_radius=8)
            pygame.draw.rect(screen, (40, 56, 90), emp_rect, 1, border_radius=8)
            emp_lbl = self.font_label.render("EMP [SPC]", True, config.COLOR_TEXT_SECONDARY)
            screen.blit(emp_lbl, (emp_x + 10, 14))
            for i in range(config.EMP_MAX_CHARGES):
                ex = emp_x + 20 + i * 24
                ey = 40
                if i < emp_charges:
                    pygame.draw.circle(screen, config.COLOR_EMP, (ex, ey), 6)
                    pygame.draw.circle(screen, (240, 225, 255), (ex, ey), 2)
                else:
                    pygame.draw.circle(screen, (45, 52, 72), (ex, ey), 6, 1)
        else:
            self.emp_rect = pygame.Rect(0, 0, 0, 0)

        # Bar track
        pygame.draw.rect(
            screen, (20, 26, 44), (bar_x, bar_y, bar_w, bar_h), border_radius=8
        )
        ratio = min(1.0, max(0.0, self.display_pct / max(1.0, target_pct)))
        fill_w = int(bar_w * ratio)
        if fill_w > 0:
            bar_color = (
                config.COLOR_TEXT_SUCCESS if ratio >= 1.0 else config.COLOR_TEXT_ACCENT
            )
            pygame.draw.rect(
                screen, bar_color, (bar_x, bar_y, fill_w, bar_h), border_radius=8
            )
            # Subtle top highlight & glowing tip
            if fill_w > 8:
                pygame.draw.line(
                    screen,
                    (200, 255, 255),
                    (bar_x + 4, bar_y + 3),
                    (bar_x + fill_w - 4, bar_y + 3),
                    1,
                )
            pygame.draw.circle(
                screen, (235, 255, 255), (bar_x + fill_w - 2, bar_y + bar_h // 2), 3
            )

        # Milestone ticks (25%, 50%, 75%)
        for frac in (0.25, 0.5, 0.75):
            tx = bar_x + int(bar_w * frac)
            pygame.draw.line(screen, (55, 72, 110), (tx, bar_y + 2), (tx, bar_y + bar_h - 2), 1)

        pygame.draw.rect(
            screen, config.COLOR_PANEL_BORDER, (bar_x, bar_y, bar_w, bar_h), 1, border_radius=8
        )

        # Lives (right side) inside a sleek pill
        lives_box_w = 104
        lives_x = win_w - 216
        pygame.draw.rect(
            screen, (20, 26, 44), (lives_x, 10, lives_box_w, 44), border_radius=8
        )
        pygame.draw.rect(
            screen, (40, 56, 90), (lives_x, 10, lives_box_w, 44), 1, border_radius=8
        )
        lives_lbl = self.font_label.render("LIVES", True, config.COLOR_TEXT_SECONDARY)
        screen.blit(lives_lbl, (lives_x + 10, 14))
        for i in range(config.INITIAL_LIVES):
            cx = lives_x + 20 + i * 28
            cy = 40
            if i < lives:
                pts = [(cx, cy - 7), (cx + 7, cy), (cx, cy + 7), (cx - 7, cy)]
                pygame.draw.polygon(screen, config.COLOR_TEXT_WARNING, pts)
                pygame.draw.circle(screen, (255, 210, 220), (cx, cy), 2)
            else:
                pts = [(cx, cy - 6), (cx + 6, cy), (cx, cy + 6), (cx - 6, cy)]
                pygame.draw.polygon(screen, (45, 52, 72), pts, 1)

        # Pause pill (tappable on mobile & clickable on desktop)
        pause_rect = pygame.Rect(win_w - 102, 14, 88, 36)
        self.pause_rect = pause_rect
        pygame.draw.rect(screen, (24, 32, 52), pause_rect, border_radius=8)
        pygame.draw.rect(screen, config.COLOR_PANEL_BORDER, pause_rect, 1, border_radius=8)
        pause_txt = self.font_small.render("ESC PAUSE", True, config.COLOR_TEXT_SECONDARY)
        screen.blit(pause_txt, pause_txt.get_rect(center=pause_rect.center))

    def draw_touch_controls(self, screen: pygame.Surface, emp_charges: int) -> None:
        """Draw a translucent bottom-right EMP tap button for mobile/touch play."""
        win_w, win_h = screen.get_size()
        radius = 34
        cx = win_w - radius - 22
        cy = win_h - radius - 22
        self.touch_emp_rect = pygame.Rect(cx - radius, cy - radius, radius * 2, radius * 2)

        btn_surf = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
        active = emp_charges > 0
        fill_col = (*config.COLOR_EMP, 70) if active else (30, 38, 58, 55)
        ring_col = (*config.COLOR_EMP, 190) if active else (70, 85, 115, 120)
        pygame.draw.circle(btn_surf, fill_col, (radius + 2, radius + 2), radius)
        pygame.draw.circle(btn_surf, ring_col, (radius + 2, radius + 2), radius, 2)
        screen.blit(btn_surf, (cx - radius - 2, cy - radius - 2))

        lbl_col = (240, 225, 255) if active else (110, 125, 155)
        lbl = self.font_small.render("EMP", True, lbl_col)
        cnt = self.font_label.render(f"x{emp_charges}", True, lbl_col)
        screen.blit(lbl, lbl.get_rect(center=(cx, cy - 6)))
        screen.blit(cnt, cnt.get_rect(center=(cx, cy + 12)))

    def _draw_stat_card(
        self,
        screen: pygame.Surface,
        x: int,
        width: int,
        label: str,
        value: str,
        color: Tuple[int, int, int],
    ) -> None:
        card = pygame.Rect(x, 10, width, 44)
        pygame.draw.rect(screen, (20, 26, 44), card, border_radius=8)
        pygame.draw.rect(screen, (38, 52, 84), card, 1, border_radius=8)
        # Left accent strip
        pygame.draw.rect(screen, color, (x + 2, 16, 3, 32), border_radius=2)
        lbl_surf = self.font_label.render(label, True, config.COLOR_TEXT_SECONDARY)
        val_surf = self.font_value.render(value, True, color)
        screen.blit(lbl_surf, (x + 12, 14))
        screen.blit(val_surf, (x + 12, 29))

    def _draw_badge(
        self,
        screen: pygame.Surface,
        x: int,
        y: int,
        text: str,
        color: Tuple[int, int, int],
    ) -> None:
        surf = self.font_label.render(text, True, color)
        w = surf.get_width() + 16
        rect = pygame.Rect(x, y, w, 24)
        pygame.draw.rect(screen, (22, 30, 48), rect, border_radius=12)
        pygame.draw.rect(screen, color, rect, 1, border_radius=12)
        screen.blit(surf, surf.get_rect(center=rect.center))
