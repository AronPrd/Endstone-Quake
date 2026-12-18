"""Quake - mini-game for Endstone servers."""

import time

from endstone.plugin import Plugin
from endstone.command import Command, CommandSender

from endstone_quake import theme
from endstone_quake.arenas import ArenaManager, make_arena_commands
from endstone_quake.game import QuakeGameManager
from endstone_quake.weapon import QuakeWeaponListener
from endstone_quake.updater import run_auto_update

__version__ = "1.1.3"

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


def _da_countdown(self, match):
    """Shared ObiDev countdown: `Starting 5s  ||||...` on the action bar."""
    match["starting"] = True
    total = self.PRE_START_FREEZE_SECONDS
    remaining = {"v": total}

    def tick():
        if match.get("ended"):
            return
        if remaining["v"] > 0:
            bar = theme.bar(remaining["v"], total, length=20)
            text = f"{theme.AQUA}Starting {theme.YELLOW}{remaining['v']}s  {bar}"
            for name in list(match["players"]):
                player = self.get_online_player(name)
                spawn = match["spawns"].get(name)
                if player is not None:
                    theme.actionbar(player, text)
                    if spawn:
                        self.teleport(player, spawn[0], spawn[1], spawn[2], spawn[3], 0)
                if 1 <= remaining["v"] <= 5:
                    theme.sound(self.plugin.server, name, "random.orb", 1.0, 1.0 + (5 - remaining["v"]) * 0.1)
            remaining["v"] -= 1
        else:
            match["starting"] = False
            match["started"] = True
            match["start_time"] = time.time()
            for name in list(match["players"]):
                player = self.get_online_player(name)
                if player is not None:
                    theme.actionbar(player, f"{theme.GREEN}{theme.BOLD}GO! {theme.GRAY}- {theme.WHITE}Quake")
                    theme.sound(self.plugin.server, name, "random.levelup", 1.0, 1.2)
            self._refresh_scoreboard(match)
            task = match.get("countdown_task")
            if task is not None:
                task.cancel()

    match["countdown_task"] = self.plugin.server.scheduler.run_task(
        self.plugin, tick, delay=0, period=20
    )
    end_task = self.plugin.server.scheduler.run_task(
        self.plugin,
        lambda: self.end_match(match["arena"], reason="time"),
        delay=self.MATCH_DURATION_SECONDS * 20,
    )
    match["tasks"].append(end_task)


QuakeGameManager._schedule_countdown = _da_countdown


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
