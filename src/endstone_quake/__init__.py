"""Quake - mini-game for Endstone servers."""

from endstone.plugin import Plugin
from endstone.command import Command, CommandSender

from endstone_quake.arenas import ArenaManager, make_arena_commands
from endstone_quake.game import QuakeGameManager
from endstone_quake.weapon import QuakeWeaponListener
from endstone_quake.updater import run_auto_update

__version__ = "1.1.2"

YELLOW = "\033[33m"
GREEN = "\033[32m"
ORANGE = "\033[38;5;208m"
RESET = "\033[0m"

_arena_commands, _arena_permissions = make_arena_commands("quake")

_commands = dict(_arena_commands)
_commands["quake"] = {
    "description": "Quake mini-game commands",
    "usages": [
        "/quake join <arena: str>",
        "/quake stop <arena: str>",
        "/quake list",
    ],
    "permissions": ["quake.command.use"],
}
_permissions = dict(_arena_permissions)
_permissions["quake.command.use"] = {
    "description": "List Quake arenas",
    "default": True,
}
_permissions["quake.command.admin"] = {
    "description": "Quake administration (arenas, join, stop) - operators only",
    "default": "op",
}


class QuakePlugin(Plugin):
    name = "Quake"
    version = __version__
    prefix = "Quake"
    api_version = "0.11"
    description = "Quake mini-game: dynamic arenas, matches and weapons."

    commands = _commands
    permissions = _permissions

    def on_load(self) -> None:
        run_auto_update()

    def on_enable(self) -> None:
        self.logger.info(f"{YELLOW}[Quake] Enabling Quake v{__version__}...{RESET}")
        self.arena_manager = ArenaManager(self, "quake")
        self.game = QuakeGameManager(self, self.arena_manager)
        self.weapon = QuakeWeaponListener(self, self.game)
        self.arenas = self.arena_manager.arenas()
        self.logger.info(
            f"{GREEN}[Quake] Enabled successfully (v{__version__}), "
            f"{len(self.arenas)} arena(s).{RESET}"
        )

    def on_disable(self) -> None:
        if hasattr(self, "game"):
            for arena_name in list(self.game.active_matches):
                self.game.end_match(arena_name, reason="disable")
        run_auto_update()
        self.logger.info(f"{ORANGE}[Quake] Disabled (v{__version__}).{RESET}")

    def on_command(self, sender: CommandSender, command: Command, args: list) -> bool:
        if command.name == "quake":
            sub = args[0].lower() if args else ""
            if sub in ("join", "rejoindre", "stop") and not sender.has_permission("quake.command.admin"):
                sender.send_message("§cThis command is reserved for operators.")
                return True
            return self.game.handle_command(sender, args)
        if command.name.endswith("quake"):
            return self.arena_manager.handle(sender, command, args)
        return False

    def mm_list_arenas(self) -> list:
        return [
            {"id": aid, "free": self.game.can_remove_arena(aid)}
            for aid in self.arena_manager.arenas()
        ]

    def mm_start_game(self, players: list, arena_id: str) -> bool:
        return self.game.start_match(arena_id, list(players))

    def mm_remove_player(self, player: str) -> None:
        self.game.remove_player(player)
