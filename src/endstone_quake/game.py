import random
import time

from endstone import Player
from endstone.command import CommandSenderWrapper
from endstone.enchantments import Enchantment
from endstone.event import event_handler, PlayerDeathEvent, PlayerRespawnEvent, PlayerQuitEvent
from endstone.inventory import ItemStack
from endstone.level import Location


class QuakeGameManager:
    MATCH_DURATION_SECONDS = 600
    PRE_START_FREEZE_SECONDS = 5
    WIN_KILLS = 25
    VICTORY_WARNING_KILLS = 20
    RESPAWN_INVINCIBILITY_SECONDS = 3
    RESPAWN_DELAY_TICKS = 2
    END_CALLBACK_DELAY_TICKS = 100
    WINNER_TITLE_STAY_TICKS = 100

    SPAWN_PROTECTION_TAG = "quake_spawn_protect"

    def __init__(self, plugin, arenas):
        self.plugin = plugin
        self.arenas = arenas
        self.active_matches = {}
        self.player_to_match = {}
        self.pending_respawns = {}
        self.match_end_lock = set()
        self.arenas.on_arena_removed.append(self.on_arena_removed)
        self.arenas.can_remove = self.can_remove_arena
        self.plugin.register_events(self)

    def get_online_player(self, name):
        try:
            return self.plugin.server.get_player(name)
        except Exception:
            return None

    def run_command(self, command):
        try:
            return self.plugin.server.dispatch_command(CommandSenderWrapper(self.plugin.server.command_sender), command)
        except Exception:
            return False

    def send_message(self, name, message):
        player = self.get_online_player(name)
        if player is not None:
            player.send_message(message)

    def broadcast(self, match, message):
        for name in list(match["players"]):
            self.send_message(name, message)

    def send_title(self, name, title, subtitle="", fade_in=0, stay=40, fade_out=10):
        player = self.get_online_player(name)
        if player is not None:
            try:
                player.send_title(title, subtitle, fade_in, stay, fade_out)
            except Exception:
                pass

    def broadcast_title(self, match, title, subtitle="", fade_in=0, stay=40, fade_out=10):
        for name in list(match["players"]):
            self.send_title(name, title, subtitle, fade_in, stay, fade_out)

    def add_tag(self, player, tag):
        try:
            if tag not in player.scoreboard_tags:
                player.add_scoreboard_tag(tag)
        except Exception:
            pass

    def remove_tag(self, player, tag):
        try:
            if tag in player.scoreboard_tags:
                player.remove_scoreboard_tag(tag)
        except Exception:
            pass

    def teleport(self, player, x, y, z, yaw=None, pitch=None):
        loc = player.location
        dest = Location(
            loc.dimension,
            float(x), float(y), float(z),
            float(loc.pitch if pitch is None else pitch),
            float(loc.yaw if yaw is None else yaw),
        )
        player.teleport(dest)

    def create_quake_item(self):
        spear = ItemStack("minecraft:iron_spear", 1)
        meta = spear.item_meta
        meta.display_name = "\u00a7pQuake"
        meta.add_enchant(Enchantment.UNBREAKING, 3)
        meta.add_enchant("minecraft:lunge", 2)
        spear.set_item_meta(meta)
        return spear

    def give_quake_item(self, player):
        try:
            player.inventory.set_item(0, self.create_quake_item())
        except Exception:
            pass

    def remove_quake_item(self, player):
        try:
            player.inventory.set_item(0, None)
        except Exception:
            pass

    def match_of(self, player_name):
        arena = self.player_to_match.get(player_name)
        return self.active_matches.get(arena) if arena else None

    def is_playing(self, player_name):
        return player_name in self.player_to_match

    def can_remove_arena(self, arena_name):
        match = self.active_matches.get(arena_name)
        return match is None or match.get("ended", False)

    def on_arena_removed(self, arena_name, arena):
        if arena_name in self.active_matches:
            self.end_match(arena_name, reason="arena_removed")

    def _pick_spawn(self, match):
        spawns = match["spawns"]
        return random.choice(spawns) if spawns else None

    def start_match(self, arena_name, player_names):
        arena = self.arenas.arenas().get(arena_name)
        if arena is None:
            return False

        match = self.active_matches.get(arena_name)
        if match is None or match.get("ended"):
            match = {
                "arena": arena_name,
                "players": set(),
                "kills": {},
                "deaths": {},
                "headshots": {},
                "spawns": {},
                "started": False,
                "starting": False,
                "ended": False,
                "winner": None,
                "start_time": 0.0,
                "tasks": [],
            }
            self.active_matches[arena_name] = match

        for name in player_names:
            player = self.get_online_player(name)
            if player is None or name in match["players"]:
                continue
            match["players"].add(name)
            match["kills"][name] = 0
            match["deaths"][name] = 0
            match["headshots"][name] = 0
            self.player_to_match[name] = arena_name
            self.give_quake_item(player)
            spawn = self._pick_spawn(match) if match["spawns"] else None
            if spawn:
                self.teleport(player, spawn[0], spawn[1], spawn[2], spawn[3], 0)
            match["spawns"][name] = spawn or self._spawn_of(arena)

        if not match["started"] and not match["starting"]:
            self._schedule_countdown(match)
        return True

    def _spawn_of(self, arena):
        spawns = arena.get("spawns", [])
        return random.choice(spawns) if spawns else None

    def _schedule_countdown(self, match):
        match["starting"] = True
        remaining = {"v": self.PRE_START_FREEZE_SECONDS}

        def tick():
            if match.get("ended"):
                return
            if remaining["v"] > 0:
                self.broadcast_title(match, f"\u00a7e{remaining['v']}", "\u00a77Preparation...")
                for name in list(match["players"]):
                    player = self.get_online_player(name)
                    spawn = match["spawns"].get(name)
                    if player is not None and spawn:
                        self.teleport(player, spawn[0], spawn[1], spawn[2], spawn[3], 0)
                remaining["v"] -= 1
            else:
                match["starting"] = False
                match["started"] = True
                match["start_time"] = time.time()
                self.broadcast_title(match, "\u00a7aGO !", "\u00a7fPremier a 25 kills")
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

    def handle_command(self, sender, args):
        sub = (args[0].lower() if args else "help")
        if sub in ("join", "rejoindre"):
            if not isinstance(sender, Player):
                sender.send_message("Reserve aux joueurs.")
                return True
            self.cmd_join(sender, args[1].lower() if len(args) > 1 else None)
            return True
        if sub in ("leave", "quitter"):
            if isinstance(sender, Player):
                self.cmd_leave(sender)
            return True
        if sub in ("start",):
            self.cmd_start(sender, args[1].lower() if len(args) > 1 else None)
            return True
        if sub in ("stop",):
            self.cmd_stop(sender, args[1].lower() if len(args) > 1 else None)
            return True
        if sub in ("list", "arenas"):
            self.cmd_list(sender)
            return True
        sender.send_message("\u00a7e/quake join <arene> \u00a77- rejoindre")
        sender.send_message("\u00a7e/quake leave \u00a77- quitter")
        sender.send_message("\u00a7e/quake start <arene> \u00a77- lancer")
        sender.send_message("\u00a7e/quake stop <arene> \u00a77- arreter")
        sender.send_message("\u00a7e/quake list \u00a77- arenes")
        return True

    def cmd_join(self, player, arena_name):
        if self.is_playing(player.name):
            player.send_message("\u00a7cTu es deja dans une partie.")
            return
        available = self.arenas.arenas()
        if not available:
            player.send_message("\u00a7cAucune arene disponible.")
            return
        if arena_name is None:
            arena_name = next(iter(available))
        if arena_name not in available:
            player.send_message("\u00a7cArene inconnue.")
            return
        if self.start_match(arena_name, [player.name]):
            player.send_message(f"\u00a7aPartie rejointe : \u00a7e{arena_name}")
        else:
            player.send_message("\u00a7cImpossible de rejoindre cette arene.")

    def cmd_leave(self, player):
        match = self.match_of(player.name)
        if match is None:
            player.send_message("\u00a7cTu n'es pas dans une partie.")
            return
        self.remove_player(player.name)
        player.send_message("\u00a7eTu as quitte la partie.")

    def cmd_start(self, sender, arena_name):
        if arena_name not in self.arenas.arenas():
            sender.send_message("\u00a7cArene inconnue.")
            return
        match = self.active_matches.get(arena_name)
        if match and match.get("started"):
            sender.send_message("\u00a7cPartie deja en cours.")
            return
        if self.start_match(arena_name, list(match["players"]) if match else []):
            sender.send_message(f"\u00a7aPartie lancee sur {arena_name}.")
        else:
            sender.send_message("\u00a7cEchec du lancement.")

    def cmd_stop(self, sender, arena_name):
        if arena_name is None:
            arena_name = next(iter(self.active_matches), None)
        if arena_name and arena_name in self.active_matches:
            self.end_match(arena_name, reason="admin")
            sender.send_message("\u00a7ePartie arretee.")
        else:
            sender.send_message("\u00a7cAucune partie active.")

    def cmd_list(self, sender):
        arenas = self.arenas.arenas()
        if not arenas:
            sender.send_message("\u00a7cAucune arene.")
            return
        for name, arena in arenas.items():
            match = self.active_matches.get(name)
            state = "\u00a7cen cours" if match and not match.get("ended") else "\u00a7alibre"
            sender.send_message(f"\u00a7e{name} \u00a77- {len(arena['spawns'])} spawns - {state}")

    def handle_weapon_kill(self, shooter_name, target_name, is_headshot=False):
        match = self.match_of(shooter_name)
        if match is None or match.get("ended") or not match.get("started"):
            return False
        if target_name not in match["players"] or shooter_name == target_name:
            return False
        target = self.get_online_player(target_name)
        if target is not None and self.SPAWN_PROTECTION_TAG in target.scoreboard_tags:
            return False

        match["kills"][shooter_name] = match["kills"].get(shooter_name, 0) + 1
        if is_headshot:
            match["headshots"][shooter_name] = match["headshots"].get(shooter_name, 0) + 1
        kills = match["kills"][shooter_name]
        self._refresh_scoreboard(match)

        remaining = self.WIN_KILLS - kills
        if remaining == 5:
            self.broadcast(match, f"\u00a7e{shooter_name} n'est plus qu'a 5 kills de la victoire !")
        elif kills >= self.WIN_KILLS:
            self.end_match(match["arena"], winner=shooter_name, reason="kills")
        return True

    def _refresh_scoreboard(self, match):
        objective = f"quake_{match['arena']}"
        self.run_command(f'scoreboard objectives add {objective} dummy "Quake"')
        for name, kills in match["kills"].items():
            self.run_command(f'scoreboard players set "{name}" {objective} {kills}')
        self.run_command(f"scoreboard objectives setdisplay sidebar {objective}")

    def _clear_scoreboard(self, match):
        self.run_command(f"scoreboard objectives remove quake_{match['arena']}")

    @event_handler
    def on_player_death(self, event: PlayerDeathEvent):
        player = event.player
        match = self.match_of(player.name)
        if match is None or match.get("ended"):
            return
        match["deaths"][player.name] = match["deaths"].get(player.name, 0) + 1
        killer = event.damage_source
        killer_name = None
        try:
            actor = killer.actor
            killer_name = actor.name if actor is not None else None
        except Exception:
            killer_name = None
        if killer_name and killer_name in match["players"] and killer_name != player.name:
            self.broadcast(match, f"\u00a7c{player.name} \u00a77a ete elimine par \u00a7e{killer_name}")
        self.pending_respawns[player.name] = match["arena"]
        self.plugin.server.scheduler.run_task(
            self.plugin, lambda: self._respawn(player.name), delay=self.RESPAWN_DELAY_TICKS
        )

    def _respawn(self, player_name):
        arena = self.pending_respawns.pop(player_name, None)
        if arena is None:
            return
        match = self.active_matches.get(arena)
        player = self.get_online_player(player_name)
        if match is None or match.get("ended") or player is None:
            return
        spawn = match["spawns"].get(player_name)
        if spawn:
            self.teleport(player, spawn[0], spawn[1], spawn[2], spawn[3], 0)
        try:
            player.health = 20.0
        except Exception:
            pass
        self.give_quake_item(player)
        self.add_tag(player, self.SPAWN_PROTECTION_TAG)
        self.plugin.server.scheduler.run_task(
            self.plugin,
            lambda: self.remove_tag(player, self.SPAWN_PROTECTION_TAG),
            delay=self.RESPAWN_INVINCIBILITY_SECONDS * 20,
        )

    @event_handler
    def on_player_respawn(self, event: PlayerRespawnEvent):
        player = event.player
        match = self.match_of(player.name)
        if match is None or match.get("ended"):
            return
        spawn = match["spawns"].get(player.name)
        if spawn:
            self.teleport(player, spawn[0], spawn[1], spawn[2], spawn[3], 0)
        self.give_quake_item(player)

    @event_handler
    def on_player_quit(self, event: PlayerQuitEvent):
        self.remove_player(event.player.name)

    def remove_player(self, player_name):
        match = self.match_of(player_name)
        if match is None:
            self.player_to_match.pop(player_name, None)
            return
        match["players"].discard(player_name)
        self.player_to_match.pop(player_name, None)
        player = self.get_online_player(player_name)
        if player is not None:
            self.remove_tag(player, self.SPAWN_PROTECTION_TAG)
        if not match["players"]:
            self.end_match(match["arena"], reason="empty")

    def end_match(self, arena_name, winner=None, reason="time"):
        match = self.active_matches.get(arena_name)
        if match is None or match.get("ended"):
            return
        if arena_name in self.match_end_lock:
            return
        self.match_end_lock.add(arena_name)

        match["ended"] = True
        match["winner"] = winner
        task = match.get("countdown_task")
        if task is not None:
            try:
                task.cancel()
            except Exception:
                pass
        for task in match.get("tasks", []):
            try:
                task.cancel()
            except Exception:
                pass

        if winner:
            self.broadcast_title(match, "\u00a76Victoire !", f"\u00a7e{winner}", stay=self.WINNER_TITLE_STAY_TICKS)
            self.broadcast(match, f"\u00a76{winner} \u00a7eremporte la partie !")
        else:
            self.broadcast_title(match, "\u00a7cFin de la partie", "", stay=self.WINNER_TITLE_STAY_TICKS)
            self.broadcast(match, "\u00a7eLa partie est terminee.")

        for name in list(match["players"]):
            self.player_to_match.pop(name, None)
            player = self.get_online_player(name)
            if player is not None:
                self.remove_tag(player, self.SPAWN_PROTECTION_TAG)
                self.remove_quake_item(player)
        match["players"].clear()

        self._clear_scoreboard(match)

        def cleanup():
            self.active_matches.pop(arena_name, None)
            self.match_end_lock.discard(arena_name)

        self.plugin.server.scheduler.run_task(self.plugin, cleanup, delay=self.END_CALLBACK_DELAY_TICKS)
