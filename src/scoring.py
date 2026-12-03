"""Scoring system and progression bonuses."""

from typing import Tuple
import config


class ScoreManager:
    """Tracks score, high score, survival points, and capture bonuses."""

    def __init__(self, high_score: int = 0) -> None:
        self.score: int = 0
        self.high_score: int = high_score
        self.levels_completed: int = 0
        self.survival_accumulator: float = 0.0
        self.combo: int = 0
        self.combo_timer: float = 0.0

    def reset_run(self) -> None:
        """Reset score for a new game run while preserving high score."""
        self.score = 0
        self.levels_completed = 0
        self.survival_accumulator = 0.0
        self.combo = 0
        self.combo_timer = 0.0

    def add_points(self, amount: int) -> None:
        """Add points and update high score if beaten."""
        if amount <= 0:
            return
        self.score += amount
        if self.score > self.high_score:
            self.high_score = self.score

    def update_survival(self, dt: float) -> None:
        """Award passive survival points over time and tick capture combo window."""
        if self.combo_timer > 0.0:
            self.combo_timer = max(0.0, self.combo_timer - dt)
            if self.combo_timer == 0.0:
                self.combo = 0

        self.survival_accumulator += dt
        if self.survival_accumulator >= 1.0:
            seconds = int(self.survival_accumulator)
            self.survival_accumulator -= seconds
            self.add_points(seconds * config.SURVIVAL_POINTS_PER_SECOND)

    def award_capture(
        self,
        captured_cells: int,
        trail_length: int,
        stolen_enemy_cells: int = 0,
        bonus_nodes: int = 0,
    ) -> Tuple[int, str]:
        """
        Calculate and award points for a territory capture, including combos,
        stolen enemy territory, and bonus energy nodes.

        Returns:
            (total_points_awarded, label_text)
        """
        if captured_cells <= 0:
            return 0, ""

        if self.combo_timer > 0.0:
            self.combo = min(config.MAX_CAPTURE_COMBO, self.combo + 1)
        else:
            self.combo = 1
        self.combo_timer = config.COMBO_WINDOW_SECONDS

        base = captured_cells * config.POINTS_PER_CELL
        labels = []

        if captured_cells >= config.LARGE_CAPTURE_THRESHOLD:
            base = int(base * config.LARGE_CAPTURE_MULTIPLIER)
            labels.append("MEGA CAPTURE!")

        if trail_length >= config.RISKY_TRAIL_THRESHOLD:
            base += config.RISKY_CAPTURE_BONUS
            labels.append("RISKY!")

        if stolen_enemy_cells > 0:
            base += stolen_enemy_cells * config.STOLEN_CELL_BONUS
            labels.append("STOLEN!")

        if bonus_nodes > 0:
            base += bonus_nodes * config.BONUS_NODE_POINTS
            labels.append(f"NODE x{bonus_nodes}!" if bonus_nodes > 1 else "NODE!")

        if self.combo > 1:
            combo_mult = 1.0 + 0.25 * (self.combo - 1)
            base = int(base * combo_mult)
            labels.append(f"x{self.combo} COMBO")

        self.add_points(base)
        tag = f"+{base}"
        if labels:
            tag = f"+{base} {' '.join(labels)}"
        return base, tag

    def award_level_complete(self, bonus_points: int) -> int:
        """Award level completion bonus and increment completed count."""
        self.levels_completed += 1
        self.add_points(bonus_points)
        return bonus_points
