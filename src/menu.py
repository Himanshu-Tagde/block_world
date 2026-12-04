"""Menus, overlays, animated buttons, instructions, and settings screens."""

import math
import sys
from typing import List, Optional, Tuple
import pygame
import config


def _make_font(size: int, bold: bool = True) -> pygame.font.Font:
    if sys.platform == "emscripten":
        return pygame.font.Font(None, size + 4)
    return pygame.font.SysFont("consolas", size, bold=bold)


def _lerp_color(
    c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float
) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


class Button:
    """Interactive neon arcade button with smooth hover interpolation."""

    def __init__(
        self,
        text: str,
        action: str,
        width: int = 270,
        height: int = 48,
        accent: bool = False,
    ) -> None:
        self.text = text
        self.action = action
        self.rect = pygame.Rect(0, 0, width, height)
        self.hovered = False
        self.accent = accent
        self.hover_t: float = 0.0

    def update(self, mouse_pos: Tuple[int, int]) -> None:
        self.hovered = self.rect.collidepoint(mouse_pos)
        target = 1.0 if self.hovered else 0.0
        self.hover_t += (target - self.hover_t) * 0.22

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        t = self.hover_t
        expand_w = int(8 * t)
        expand_h = int(2 * t)
        draw_rect = self.rect.inflate(expand_w, expand_h)

        base_bg = (22, 34, 58) if self.accent else config.COLOR_BUTTON_BG
        hover_bg = (24, 62, 92) if self.accent else config.COLOR_BUTTON_HOVER
        bg = _lerp_color(base_bg, hover_bg, t)

        base_border = config.COLOR_TEXT_ACCENT if self.accent else config.COLOR_PANEL_BORDER
        border = _lerp_color(base_border, config.COLOR_TEXT_ACCENT, t)

        # Subtle outer glow when hovered
        if t > 0.05:
            glow_surf = pygame.Surface(
                (draw_rect.width + 12, draw_rect.height + 12), pygame.SRCALPHA
            )
            pygame.draw.rect(
                glow_surf,
                (*config.COLOR_TEXT_ACCENT, int(45 * t)),
                glow_surf.get_rect(),
                border_radius=12,
            )
            surface.blit(glow_surf, (draw_rect.x - 6, draw_rect.y - 6))

        pygame.draw.rect(surface, bg, draw_rect, border_radius=10)
        pygame.draw.rect(surface, border, draw_rect, 2, border_radius=10)

        # Left glowing indicator bar
        bar_col = _lerp_color(base_border, config.COLOR_TEXT_ACCENT, t)
        bar_h = int(draw_rect.height * (0.45 + 0.25 * t))
        bar_y = draw_rect.centery - bar_h // 2
        pygame.draw.rect(
            surface, bar_col, (draw_rect.x + 6, bar_y, 4, bar_h), border_radius=2
        )

        text_color = _lerp_color(
            config.COLOR_TEXT_PRIMARY, config.COLOR_TEXT_ACCENT, t
        )
        txt_surf = font.render(self.text, True, text_color)
        txt_rect = txt_surf.get_rect(center=draw_rect.center)
        surface.blit(txt_surf, txt_rect)


class MenuManager:
    """Renders and handles events for Main Menu, Instructions, Settings, Pause, Game Over, Victory."""

    def __init__(self) -> None:
        self.font_title = _make_font(46, bold=True)
        self.font_subtitle = _make_font(22, bold=True)
        self.font_button = _make_font(19, bold=True)
        self.font_body = _make_font(16, bold=False)
        self.font_small = _make_font(13, bold=True)
        self.font_stat_val = _make_font(24, bold=True)
        self._overlay_surf: Optional[pygame.Surface] = None

        self.main_buttons = [
            Button("START GAME", "start", accent=True),
            Button("INSTRUCTIONS", "instructions"),
            Button("SETTINGS", "settings"),
            Button("EXIT", "exit"),
        ]
        self.instructions_buttons = [Button("BACK", "back", width=220, accent=True)]
        self.settings_buttons = [
            Button("SOUND: ON", "toggle_sound", width=320),
            Button("GRID LINES: ON", "toggle_grid", width=320),
            Button("GLOW EFFECTS: ON", "toggle_glow", width=320),
            Button("BACK", "back", width=220, accent=True),
        ]
        self.pause_buttons = [
            Button("RESUME", "resume", accent=True),
            Button("RESTART LEVEL", "restart"),
            Button("MAIN MENU", "main_menu"),
            Button("EXIT", "exit"),
        ]
        self.gameover_buttons = [
            Button("RESTART", "restart", width=220, accent=True),
            Button("MAIN MENU", "main_menu", width=220),
        ]
        self.victory_buttons = [
            Button("NEXT LEVEL", "next_level", width=220, accent=True),
            Button("MAIN MENU", "main_menu", width=220),
        ]

    def _layout_buttons(
        self, buttons: List[Button], cx: int, start_y: int, gap: int = 14
    ) -> None:
        y = start_y
        for btn in buttons:
            btn.rect.centerx = cx
            btn.rect.y = y
            y += btn.rect.height + gap

    def handle_click(
        self, buttons: List[Button], mouse_pos: Tuple[int, int]
    ) -> str | None:
        for btn in buttons:
            if btn.rect.collidepoint(mouse_pos):
                return btn.action
        return None

    def update_hover(self, buttons: List[Button], mouse_pos: Tuple[int, int]) -> None:
        for btn in buttons:
            btn.update(mouse_pos)

    def _draw_panel(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        border_color: Tuple[int, int, int] = config.COLOR_PANEL_BORDER,
    ) -> None:
        # Soft drop shadow
        shadow = pygame.Surface((rect.width + 20, rect.height + 20), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 120), shadow.get_rect(), border_radius=18)
        screen.blit(shadow, (rect.x - 10, rect.y - 6))

        # Main glass panel
        pygame.draw.rect(screen, config.COLOR_PANEL_BG, rect, border_radius=14)
        # Subtle header band
        header_band = pygame.Rect(rect.x + 2, rect.y + 2, rect.width - 4, 66)
        pygame.draw.rect(screen, (22, 29, 48), header_band, border_radius=12)
        pygame.draw.line(
            screen,
            (38, 54, 86),
            (rect.x + 18, rect.y + 68),
            (rect.right - 18, rect.y + 68),
            1,
        )
        pygame.draw.rect(screen, border_color, rect, 2, border_radius=14)

        # Corner bracket accents
        c_len = 14
        for (px, py, dx, dy) in [
            (rect.left + 8, rect.top + 8, 1, 1),
            (rect.right - 8, rect.top + 8, -1, 1),
            (rect.left + 8, rect.bottom - 8, 1, -1),
            (rect.right - 8, rect.bottom - 8, -1, -1),
        ]:
            pygame.draw.line(screen, border_color, (px, py), (px + dx * c_len, py), 2)
            pygame.draw.line(screen, border_color, (px, py), (px, py + dy * c_len), 2)

    def _draw_stat_tile(
        self,
        screen: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        value: str,
        accent: Tuple[int, int, int],
    ) -> None:
        pygame.draw.rect(screen, (22, 28, 46), rect, border_radius=10)
        pygame.draw.rect(screen, (42, 58, 92), rect, 1, border_radius=10)
        pygame.draw.rect(screen, accent, (rect.x + 10, rect.y + 8, rect.width - 20, 3), border_radius=2)

        lbl = self.font_small.render(label, True, config.COLOR_TEXT_SECONDARY)
        val = self.font_stat_val.render(value, True, accent)
        screen.blit(lbl, lbl.get_rect(center=(rect.centerx, rect.y + 24)))
        screen.blit(val, val.get_rect(center=(rect.centerx, rect.y + 48)))

    def draw_main_menu(
        self, screen: pygame.Surface, high_score: int, best_level: int
    ) -> None:
        win_w, win_h = screen.get_size()
        cx = win_w // 2
        screen.fill(config.COLOR_BG)

        # Subtle decorative background grid with sector intersections
        for gx in range(0, win_w, 40):
            pygame.draw.line(screen, (16, 20, 34), (gx, 0), (gx, win_h))
        for gy in range(0, win_h, 40):
            pygame.draw.line(screen, (16, 20, 34), (0, gy), (win_w, gy))

        t_pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.003)
        title_col = _lerp_color(config.COLOR_PLAYER_TERRITORY_BORDER, (160, 255, 255), t_pulse)

        title = self.font_title.render("NEON TERRITORY", True, title_col)
        sub = self.font_small.render(
            "ARCADE SURVIVAL  //  CAPTURE TERRITORY  //  CHARGE OVERDRIVE",
            True,
            config.COLOR_TEXT_SECONDARY,
        )
        screen.blit(title, title.get_rect(center=(cx, win_h // 2 - 225)))
        screen.blit(sub, sub.get_rect(center=(cx, win_h // 2 - 182)))

        # Detailed side-by-side stat tiles
        tile_w, tile_h = 190, 68
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx - tile_w - 10, win_h // 2 - 150, tile_w, tile_h),
            "HIGH SCORE",
            f"{high_score:,}",
            config.COLOR_TEXT_GOLD,
        )
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx + 10, win_h // 2 - 150, tile_w, tile_h),
            "BEST LEVEL",
            f"LVL {best_level}",
            config.COLOR_TEXT_ACCENT,
        )

        self._layout_buttons(self.main_buttons, cx, win_h // 2 - 55, gap=14)
        for btn in self.main_buttons:
            btn.draw(screen, self.font_button)

    def draw_instructions(self, screen: pygame.Surface) -> None:
        win_w, win_h = screen.get_size()
        cx = win_w // 2
        screen.fill(config.COLOR_BG)

        panel = pygame.Rect(cx - 390, win_h // 2 - 285, 780, 570)
        self._draw_panel(screen, panel, config.COLOR_PLAYER_TERRITORY_BORDER)

        header = self.font_subtitle.render("HOW TO PLAY", True, config.COLOR_TEXT_ACCENT)
        screen.blit(header, header.get_rect(center=(cx, panel.top + 36)))

        sections = [
            (
                "CONTROLS & CAPTURE",
                config.COLOR_TEXT_GOLD,
                [
                    ("W A S D / Arrows  -  Steer smoothly across the arena", config.COLOR_TEXT_PRIMARY),
                    ("SPACE  -  Trigger EMP Shockwave (stuns nearby enemies)", config.COLOR_EMP),
                    ("Close a loop back to your zone to capture enclosed territory", config.COLOR_TEXT_PRIMARY),
                ],
            ),
            (
                "TERRAIN & POWER-UPS",
                config.COLOR_TERRAIN_BOOST,
                [
                    ("Monolith Walls (Slate): Impassable barriers for both you & AI", config.COLOR_TEXT_SECONDARY),
                    ("Boost Pads (Teal) / 15+ Captures: Trigger OVERDRIVE", config.COLOR_TERRAIN_BOOST),
                    ("Time-Freeze Orbs (Ice) & Energy Nodes (Gold): Freeze AI / +100", config.COLOR_TERRAIN_FREEZE),
                ],
            ),
            (
                "ENEMIES & ELIMINATION",
                config.COLOR_TEXT_WARNING,
                [
                    ("Patrol (Orange) & Guard (Violet): Blocked from your safe zone", config.ENEMY_COLORS["patrol"]),
                    ("Hunter (Crimson): Actively intercepts exposed trails", config.ENEMY_COLORS["hunter"]),
                    ("Ram enemies while OVERDRIVE is active to eliminate them (+300)", config.COLOR_TEXT_SUCCESS),
                ],
            ),
        ]

        y = panel.top + 82
        for sec_title, sec_col, items in sections:
            card = pygame.Rect(panel.left + 28, y, panel.width - 56, 118)
            pygame.draw.rect(screen, (22, 28, 46), card, border_radius=10)
            pygame.draw.rect(screen, (38, 52, 82), card, 1, border_radius=10)
            pygame.draw.rect(screen, sec_col, (card.x + 4, card.y + 10, 4, card.height - 20), border_radius=2)

            st_surf = self.font_small.render(sec_title, True, sec_col)
            screen.blit(st_surf, (card.x + 18, card.y + 10))
            iy = card.y + 34
            for text, col in items:
                s = self.font_body.render(text, True, col)
                screen.blit(s, (card.x + 18, iy))
                iy += 26
            y += 130

        self._layout_buttons(self.instructions_buttons, cx, panel.bottom - 66)
        for btn in self.instructions_buttons:
            btn.draw(screen, self.font_button)

    def draw_settings(
        self,
        screen: pygame.Surface,
        sound_enabled: bool,
        show_grid: bool,
        glow_effects: bool,
    ) -> None:
        win_w, win_h = screen.get_size()
        cx = win_w // 2
        screen.fill(config.COLOR_BG)

        self.settings_buttons[0].text = f"SOUND: {'ON' if sound_enabled else 'OFF'}"
        self.settings_buttons[1].text = f"GRID LINES: {'ON' if show_grid else 'OFF'}"
        self.settings_buttons[2].text = f"GLOW EFFECTS: {'ON' if glow_effects else 'OFF'}"

        panel = pygame.Rect(cx - 260, win_h // 2 - 220, 520, 440)
        self._draw_panel(screen, panel, config.COLOR_PLAYER_TERRITORY_BORDER)

        header = self.font_subtitle.render("SETTINGS", True, config.COLOR_TEXT_ACCENT)
        screen.blit(header, header.get_rect(center=(cx, panel.top + 36)))

        self._layout_buttons(self.settings_buttons, cx, panel.top + 96, gap=18)
        for btn in self.settings_buttons:
            btn.draw(screen, self.font_button)

    def _draw_overlay_backdrop(self, screen: pygame.Surface) -> None:
        size = screen.get_size()
        if self._overlay_surf is None or self._overlay_surf.get_size() != size:
            self._overlay_surf = pygame.Surface(size, pygame.SRCALPHA)
            self._overlay_surf.fill((6, 8, 14, 195))
        screen.blit(self._overlay_surf, (0, 0))

    def draw_pause_menu(self, screen: pygame.Surface) -> None:
        self._draw_overlay_backdrop(screen)
        win_w, win_h = screen.get_size()
        cx = win_w // 2

        panel = pygame.Rect(cx - 215, win_h // 2 - 200, 430, 400)
        self._draw_panel(screen, panel, config.COLOR_PLAYER_TERRITORY_BORDER)

        header = self.font_subtitle.render("GAME PAUSED", True, config.COLOR_TEXT_ACCENT)
        screen.blit(header, header.get_rect(center=(cx, panel.top + 36)))

        self._layout_buttons(self.pause_buttons, cx, panel.top + 92, gap=14)
        for btn in self.pause_buttons:
            btn.draw(screen, self.font_button)

    def draw_game_over(
        self,
        screen: pygame.Surface,
        score: int,
        high_score: int,
        territory_pct: float,
        levels_completed: int,
    ) -> None:
        self._draw_overlay_backdrop(screen)
        win_w, win_h = screen.get_size()
        cx = win_w // 2

        panel = pygame.Rect(cx - 260, win_h // 2 - 230, 520, 460)
        self._draw_panel(screen, panel, config.COLOR_TEXT_WARNING)

        header = self.font_subtitle.render("GAME OVER", True, config.COLOR_TEXT_WARNING)
        screen.blit(header, header.get_rect(center=(cx, panel.top + 36)))

        tw, th = 215, 68
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx - tw - 10, panel.top + 88, tw, th),
            "FINAL SCORE",
            f"{score:,}",
            config.COLOR_TEXT_ACCENT,
        )
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx + 10, panel.top + 88, tw, th),
            "HIGH SCORE",
            f"{high_score:,}",
            config.COLOR_TEXT_GOLD,
        )
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx - tw - 10, panel.top + 168, tw, th),
            "TERRITORY",
            f"{territory_pct:.1f}%",
            config.COLOR_TEXT_PRIMARY,
        )
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx + 10, panel.top + 168, tw, th),
            "LEVELS CLEARED",
            f"{levels_completed}",
            config.COLOR_TEXT_SUCCESS,
        )

        self._layout_buttons(self.gameover_buttons, cx, panel.top + 265, gap=14)
        for btn in self.gameover_buttons:
            btn.draw(screen, self.font_button)

    def draw_victory(
        self,
        screen: pygame.Surface,
        level: int,
        is_final_level: bool,
        territory_pct: float,
        bonus_points: int,
        total_score: int,
    ) -> None:
        self._draw_overlay_backdrop(screen)
        win_w, win_h = screen.get_size()
        cx = win_w // 2

        panel = pygame.Rect(cx - 260, win_h // 2 - 230, 520, 460)
        self._draw_panel(screen, panel, config.COLOR_TEXT_SUCCESS)

        title_txt = "VICTORY! ALL LEVELS CLEARED" if is_final_level else f"LEVEL {level} COMPLETE!"
        header = self.font_subtitle.render(title_txt, True, config.COLOR_TEXT_SUCCESS)
        screen.blit(header, header.get_rect(center=(cx, panel.top + 36)))

        tw, th = 215, 68
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx - tw - 10, panel.top + 88, tw, th),
            "TERRITORY",
            f"{territory_pct:.1f}%",
            config.COLOR_TEXT_ACCENT,
        )
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx + 10, panel.top + 88, tw, th),
            "LEVEL BONUS",
            f"+{bonus_points:,}",
            config.COLOR_TEXT_GOLD,
        )
        self._draw_stat_tile(
            screen,
            pygame.Rect(cx - 150, panel.top + 168, 300, th),
            "TOTAL SCORE",
            f"{total_score:,}",
            config.COLOR_TEXT_SUCCESS,
        )

        self.victory_buttons[0].text = "PLAY AGAIN" if is_final_level else "NEXT LEVEL"
        self._layout_buttons(self.victory_buttons, cx, panel.top + 265, gap=14)
        for btn in self.victory_buttons:
            btn.draw(screen, self.font_button)
