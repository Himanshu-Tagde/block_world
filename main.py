"""Entry point for Neon Territory Survival (desktop and pygbag web/mobile)."""

import asyncio
from src.game import Game


async def main() -> None:
    game = Game()
    await game.run()


if __name__ == "__main__":
    asyncio.run(main())
