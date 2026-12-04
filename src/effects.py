"""Visual particle/text effects and procedural arcade sound synthesis."""

import math
import random
import struct
import sys
try:
    import wave
except ImportError:
    wave = None  # Not included in pygbag WebAssembly stdlib
from pathlib import Path
from typing import Dict, List, Tuple
import pygame
import config


def _generate_tone_wav(
    filepath: Path,
    freq_start: float,
    freq_end: float,
    duration: float,
    volume: float = 0.35,
    waveform: str = "sine",
) -> None:
    """Synthesize a simple retro arcade WAV file using the Python standard library."""
    if wave is None:
        return
    sample_rate = 22050
    num_samples = max(1, int(sample_rate * duration))
    filepath.parent.mkdir(parents=True, exist_ok=True)

    with wave.open(str(filepath), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        frames = bytearray()
        phase = 0.0
        for i in range(num_samples):
            t = i / num_samples
            freq = freq_start + (freq_end - freq_start) * t
            # Exponential fade-out envelope
            env = (1.0 - t) ** 1.4
            phase += 2.0 * math.pi * freq / sample_rate

            if waveform == "square":
                raw = 1.0 if math.sin(phase) >= 0 else -1.0
            elif waveform == "noise":
                raw = random.uniform(-1.0, 1.0)
            else:
                raw = math.sin(phase)

            sample_val = int(max(-1.0, min(1.0, raw * env * volume)) * 32767)
            frames.extend(struct.pack("<h", sample_val))

        wf.writeframes(bytes(frames))


class SoundManager:
    """Manages optional procedural/loaded sound effects."""

    def __init__(self, enabled: bool = True, volume: float = 0.7) -> None:
        self.enabled = enabled
        self.volume = volume
        self.available = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self._init_sounds()

    def _init_sounds(self) -> None:
        if sys.platform == "emscripten":
            # Browser WebAudio in pygbag does not support these procedural WAV files reliably
            self.available = False
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.available = True
        except Exception:
            self.available = False
            return

        specs = {
            "move": (320.0, 360.0, 0.035, 0.14, "sine"),
            "capture": (440.0, 880.0, 0.18, 0.32, "sine"),
            "collision": (180.0, 70.0, 0.22, 0.35, "square"),
            "death": (280.0, 55.0, 0.38, 0.40, "square"),
            "level_complete": (523.25, 1046.5, 0.42, 0.35, "sine"),
            "click": (620.0, 780.0, 0.05, 0.22, "sine"),
        }

        for name, (f0, f1, dur, vol, wave_type) in specs.items():
            wav_path = config.SOUNDS_DIR / f"{name}.wav"
            try:
                if not wav_path.exists():
                    _generate_tone_wav(wav_path, f0, f1, dur, vol, wave_type)
                snd = pygame.mixer.Sound(str(wav_path))
                snd.set_volume(self.volume)
                self.sounds[name] = snd
            except (pygame.error, OSError):
                pass

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled

    def set_volume(self, volume: float) -> None:
        self.volume = max(0.0, min(1.0, volume))
        for snd in self.sounds.values():
            snd.set_volume(self.volume)

    def play(self, name: str) -> None:
        if not self.enabled or not self.available:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()


class FloatingText:
    """Animated score/event popup text in world coordinates."""

    def __init__(
        self,
        text: str,
        x: float,
        y: float,
        color: Tuple[int, int, int] = config.COLOR_TEXT_ACCENT,
        duration: float = 1.2,
    ) -> None:
        self.text = text
        self.x = x
        self.y = y
        self.color = color
        self.duration = duration
        self.elapsed = 0.0

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        self.y -= 38.0 * dt
        return self.elapsed < self.duration

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        alpha = max(0, min(255, int(255 * (1.0 - self.elapsed / self.duration))))
        rendered = font.render(self.text, True, self.color)
        rendered.set_alpha(alpha)
        rect = rendered.get_rect(center=(int(self.x), int(self.y)))
        surface.blit(rendered, rect)


class Particle:
    """Lightweight neon burst particle."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        color: Tuple[int, int, int],
        life: float = 0.45,
        size: float = 3.5,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.life = life
        self.max_life = life
        self.size = size

    def update(self, dt: float) -> bool:
        self.elapsed_step = dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.94
        self.vy *= 0.94
        self.life -= dt
        return self.life > 0

    def draw(self, surface: pygame.Surface) -> None:
        ratio = max(0.0, self.life / self.max_life)
        radius = max(1, int(self.size * ratio))
        pygame.draw.circle(surface, self.color, (int(self.x), int(self.y)), radius)


class EffectsManager:
    """Manages floating notifications, particles, and screen flashes."""

    MAX_PARTICLES = 180

    def __init__(self) -> None:
        self.texts: List[FloatingText] = []
        self.particles: List[Particle] = []
        self.capture_ripples: List[List[float]] = []  # [gx, gy, delay, timer, duration]
        self.shockwaves: List[List[object]] = []  # [wx, wy, max_r, timer, duration, color]
        self.flash_alpha: float = 0.0
        self.flash_color: Tuple[int, int, int] = config.COLOR_PLAYER_BODY
        self._ripple_surf: pygame.Surface | None = None
        self._flash_surf: pygame.Surface | None = None

    def clear(self) -> None:
        self.texts.clear()
        self.particles.clear()
        self.capture_ripples.clear()
        self.shockwaves.clear()
        self.flash_alpha = 0.0

    def spawn_shockwave(
        self,
        world_x: float,
        world_y: float,
        max_radius: float = 160.0,
        color: Tuple[int, int, int] = config.COLOR_EMP,
        duration: float = 0.42,
    ) -> None:
        """Spawn an expanding neon shockwave ring."""
        self.shockwaves.append([world_x, world_y, max_radius, 0.0, duration, color])

    def spawn_capture_wave(
        self,
        cells: List[Tuple[int, int]],
        origin_x: int,
        origin_y: int,
    ) -> None:
        """Spawn a radial capture flash wave across newly claimed cells."""
        # Limit wave count for huge captures to keep 60 FPS rock-solid
        step = 1 if len(cells) <= 300 else 2
        for idx in range(0, len(cells), step):
            gx, gy = cells[idx]
            dist = abs(gx - origin_x) + abs(gy - origin_y)
            delay = min(0.28, dist * 0.012)
            self.capture_ripples.append([float(gx), float(gy), delay, 0.0, 0.36])

    def add_floating_text(
        self,
        text: str,
        world_x: float,
        world_y: float,
        color: Tuple[int, int, int] = config.COLOR_TEXT_ACCENT,
    ) -> None:
        self.texts.append(FloatingText(text, world_x, world_y, color))

    def spawn_burst(
        self,
        world_x: float,
        world_y: float,
        color: Tuple[int, int, int],
        count: int = 14,
        speed: float = 160.0,
    ) -> None:
        for _ in range(count):
            if len(self.particles) >= self.MAX_PARTICLES:
                self.particles.pop(0)
            angle = random.uniform(0, 2 * math.pi)
            spd = random.uniform(speed * 0.35, speed)
            self.particles.append(
                Particle(
                    world_x,
                    world_y,
                    math.cos(angle) * spd,
                    math.sin(angle) * spd,
                    color,
                    life=random.uniform(0.28, 0.55),
                    size=random.uniform(2.5, 4.5),
                )
            )

    def trigger_flash(
        self, color: Tuple[int, int, int], intensity: float = 70.0
    ) -> None:
        self.flash_color = color
        self.flash_alpha = intensity

    def update(self, dt: float) -> None:
        self.texts = [t for t in self.texts if t.update(dt)]
        self.particles = [p for p in self.particles if p.update(dt)]
        alive_ripples: List[List[float]] = []
        for r in self.capture_ripples:
            if r[2] > 0.0:
                r[2] -= dt
                alive_ripples.append(r)
            else:
                r[3] += dt
                if r[3] < r[4]:
                    alive_ripples.append(r)
        self.capture_ripples = alive_ripples
        alive_waves: List[List[object]] = []
        for w in self.shockwaves:
            w[3] = float(w[3]) + dt
            if float(w[3]) < float(w[4]):
                alive_waves.append(w)
        self.shockwaves = alive_waves
        if self.flash_alpha > 0:
            self.flash_alpha = max(0.0, self.flash_alpha - 220.0 * dt)

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        if self.shockwaves:
            for wx, wy, max_r, timer, duration, color in self.shockwaves:
                ratio = min(1.0, float(timer) / float(duration))
                radius = max(4, int(float(max_r) * (1.0 - (1.0 - ratio) ** 2)))
                alpha = max(0, min(230, int(230 * (1.0 - ratio))))
                ring_surf = pygame.Surface((radius * 2 + 6, radius * 2 + 6), pygame.SRCALPHA)
                pygame.draw.circle(
                    ring_surf,
                    (*color, alpha),  # type: ignore[arg-type]
                    (radius + 3, radius + 3),
                    radius,
                    max(2, int(6 * (1.0 - ratio))),
                )
                surface.blit(ring_surf, (int(wx) - radius - 3, int(wy) - radius - 3))
        if self.capture_ripples:
            cs = config.CELL_SIZE
            if self._ripple_surf is None:
                self._ripple_surf = pygame.Surface((cs, cs), pygame.SRCALPHA)
            ripple_surf = self._ripple_surf
            for gx, gy, delay, timer, duration in self.capture_ripples:
                if delay > 0.0:
                    continue
                t = 1.0 - (timer / duration)
                alpha = max(0, min(200, int(195 * t * t)))
                ripple_surf.fill((175, 255, 255, alpha))
                surface.blit(ripple_surf, (int(gx) * cs, int(gy) * cs))
        for p in self.particles:
            p.draw(surface)
        for t in self.texts:
            t.draw(surface, font)
        if self.flash_alpha > 1.0:
            size = surface.get_size()
            if self._flash_surf is None or self._flash_surf.get_size() != size:
                self._flash_surf = pygame.Surface(size, pygame.SRCALPHA)
            self._flash_surf.fill((*self.flash_color, int(self.flash_alpha)))
            surface.blit(self._flash_surf, (0, 0))
