"""Entry point for Neon Territory Survival (desktop and pygbag web/mobile)."""

import asyncio
import sys
import traceback
import pygame


async def main() -> None:
    try:
        pygame.init()
        if sys.platform == "emscripten":
            screen = pygame.display.set_mode((1280, 720))
            screen.fill((10, 12, 20))
            pygame.display.flip()
            await asyncio.sleep(0)

        from src.game import Game

        game = Game()
        await game.run()
    except Exception:
        tb = traceback.format_exc()
        print(tb)
        try:
            pygame.init()
            screen = pygame.display.get_surface() or pygame.display.set_mode((1280, 720))
            font = pygame.font.Font(None, 24)
            screen.fill((30, 10, 15))
            y = 24
            for line in tb.splitlines():
                surf = font.render(line[:110], True, (255, 180, 180))
                screen.blit(surf, (20, y))
                y += 24
            pygame.display.flip()
            while True:
                await asyncio.sleep(0.1)
        except Exception:
            pass


asyncio.run(main())
