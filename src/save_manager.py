"""JSON persistence for settings, high score, and progression."""

import json
from pathlib import Path
from typing import Any, Dict
import config

DEFAULT_SETTINGS: Dict[str, Any] = {
    "sound_enabled": True,
    "music_volume": 0.6,
    "sfx_volume": 0.7,
    "show_grid": True,
    "glow_effects": True,
    "high_score": 0,
    "best_level": 1,
}


class SaveManager:
    """Loads and saves game settings and progress in JSON format."""

    def __init__(self, filepath: Path = config.SETTINGS_FILE) -> None:
        self.filepath = filepath
        self.data: Dict[str, Any] = dict(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> Dict[str, Any]:
        """Load JSON data from disk, falling back to defaults on error."""
        if not self.filepath.exists():
            self.save()
            return self.data

        try:
            with self.filepath.open("r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                for key, default_val in DEFAULT_SETTINGS.items():
                    self.data[key] = loaded.get(key, default_val)
        except (OSError, json.JSONDecodeError):
            self.data = dict(DEFAULT_SETTINGS)
        return self.data

    def save(self) -> None:
        """Persist current settings and progress to disk."""
        try:
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            with self.filepath.open("w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2)
        except OSError:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def set(self, key: str, value: Any, autosave: bool = True) -> None:
        self.data[key] = value
        if autosave:
            self.save()

    def update_high_score(self, score: int, level: int) -> None:
        changed = False
        if score > self.data.get("high_score", 0):
            self.data["high_score"] = score
            changed = True
        if level > self.data.get("best_level", 1):
            self.data["best_level"] = level
            changed = True
        if changed:
            self.save()
