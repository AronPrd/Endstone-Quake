"""Quake - mini-jeu pour serveur Endstone."""

from endstone.plugin import Plugin
from endstone.command import Command, CommandSender

from endstone_quake.updater import run_auto_update

__version__ = "0.1.0"

YELLOW = "\033[33m"
GREEN = "\033[32m"
ORANGE = "\033[38;5;208m"
RED = "\033[31m"
RESET = "\033[0m"


class QuakePlugin(Plugin):
    name = "Quake"
    version = __version__
    prefix = "Quake"
    api_version = "0.11"
    description = "Mini-jeu Quake : arenes et matchs via le matchmaking Endstone-MiniGame."

    commands = {}
    permissions = {}

    def on_load(self) -> None:
        run_auto_update()

    def on_enable(self) -> None:
        self.logger.info(f"{YELLOW}[Quake] Activation de Quake v{__version__}...{RESET}")
        self.arenas = {}
        self.logger.info(f"{GREEN}[Quake] Active avec succes (v{__version__}).{RESET}")

    def on_disable(self) -> None:
        run_auto_update()
        self.logger.info(f"{ORANGE}[Quake] Desactive (v{__version__}).{RESET}")

    def on_command(self, sender: CommandSender, command: Command, args: list) -> bool:
        return False

    # API consommee par Endstone-MiniGame (matchmaking)
    def mm_list_arenas(self) -> list:
        return [
            {"id": aid, "free": arena.get("free", True)}
            for aid, arena in getattr(self, "arenas", {}).items()
        ]

    def mm_start_game(self, players: list, arena_id: str) -> bool:
        arena = getattr(self, "arenas", {}).get(arena_id)
        if arena is None or not arena.get("free", True):
            return False
        arena["free"] = False
        arena["players"] = set(players)
        return True

    def mm_remove_player(self, player: str) -> None:
        for arena in getattr(self, "arenas", {}).values():
            players = arena.get("players", set())
            if player in players:
                players.discard(player)
                if not players:
                    arena["free"] = True
