import json
import math
import os
import re
import shutil
from pathlib import Path

from endstone import Player

TILE = 64
FILL_TILE = 32
NAME_RE = re.compile(r"^[a-z0-9_]{1,24}$")


def make_arena_commands(game):
    g = game.lower()
    perm = f"{g}.arena.admin"
    commands = {
        f"p1{g}": {"description": f"{game}: definir le coin 1 du modele", "usages": [f"/p1{g}"], "permissions": [perm]},
        f"p2{g}": {"description": f"{game}: definir le coin 2 du modele", "usages": [f"/p2{g}"], "permissions": [perm]},
        f"savearena{g}": {"description": f"{game}: sauvegarder le modele d'arene", "usages": [f"/savearena{g}"], "permissions": [perm]},
        f"addspawn{g}": {"description": f"{game}: ajouter un spawn au modele", "usages": [f"/addspawn{g}"], "permissions": [perm]},
        f"clearspawns{g}": {"description": f"{game}: supprimer les spawns du modele", "usages": [f"/clearspawns{g}"], "permissions": [perm]},
        f"placearena{g}": {"description": f"{game}: placer une arene", "usages": [f"/placearena{g} <name: str>"], "permissions": [perm]},
        f"cutarena{g}": {"description": f"{game}: retirer une arene", "usages": [f"/cutarena{g} <name: str>"], "permissions": [perm]},
        f"listarenas{g}": {"description": f"{game}: lister les arenes", "usages": [f"/listarenas{g}"], "permissions": [perm]},
        f"arenabase{g}": {"description": f"{game}: definir la zone de placement (x, z)", "usages": [f"/arenabase{g}"], "permissions": [perm]},
    }
    permissions = {perm: {"description": f"Gerer les arenes {game}", "default": "op"}}
    return commands, permissions


class ArenaManager:
    def __init__(self, plugin, game, spacing=1000, base=(-100000, 0)):
        self.plugin = plugin
        self.game = game.lower()
        self.dir = Path(plugin.data_folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.template_file = self.dir / "template" / "template.json"
        self.arenas_file = self.dir / "arenas.json"
        self.template_file.parent.mkdir(parents=True, exist_ok=True)
        self.selection = {}
        self.on_arena_added = []
        self.on_arena_removed = []
        self.can_remove = None
        self.template = self._read(self.template_file, None)
        self.data = self._read(self.arenas_file, {"base": list(base), "spacing": spacing, "arenas": {}})
        for a in self.data["arenas"].values():
            a["ready"] = True

    def arenas(self):
        return {n: a for n, a in self.data["arenas"].items() if a.get("ready")}

    def spawns(self, name):
        return [tuple(s) for s in self.data["arenas"][name]["spawns"]]

    @staticmethod
    def _read(path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    @staticmethod
    def _write(path, data):
        tmp = str(path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)

    def _save_arenas(self):
        self._write(self.arenas_file, self.data)

    def _save_template(self):
        self._write(self.template_file, self.template)

    def _cmd(self, command):
        server = self.plugin.server
        ok = server.dispatch_command(server.command_sender, command)
        if not ok:
            self.plugin.logger.warning(f"[{self.game}] commande echouee: {command}")
        return ok

    def _dim(self, player):
        try:
            return str(player.location.dimension.name).lower()
        except Exception:
            return "overworld"

    def _dim_cmd(self, dimension, command):
        return self._cmd(f"execute in {dimension} run {command}")

    def _later(self, ticks, fn):
        self.plugin.server.scheduler.run_task(self.plugin, fn, delay=ticks)

    def _tiles(self, size):
        for ox in range(0, size[0], TILE):
            for oy in range(0, size[1], TILE):
                for oz in range(0, size[2], TILE):
                    yield (ox, oy, oz,
                           min(TILE, size[0] - ox), min(TILE, size[1] - oy), min(TILE, size[2] - oz))

    def _sname(self, i):
        return f"mystructure:{self.game}_tpl_{i}"

    def _area(self, name, x0, z0, x1, z1, dimension="overworld"):
        self._dim_cmd(dimension, f"tickingarea add {x0} 0 {z0} {x1} 0 {z1} {name} true")

    def handle(self, sender, command, args):
        action = command.name[: -len(self.game)]
        player = sender if isinstance(sender, Player) else None
        if action in ("p1", "p2", "addspawn", "arenabase", "savearena") and player is None:
            sender.send_message("Commande reservee aux joueurs.")
            return True
        fn = getattr(self, "_do_" + action, None)
        if fn is None:
            return False
        fn(sender, args)
        return True

    @staticmethod
    def _block(player):
        loc = player.location
        return (math.floor(loc.x), math.floor(loc.y), math.floor(loc.z))

    def _export_structures(self):
        root = self.dir.parent.parent
        out = self.dir / "structures" / "mystructure"
        out.mkdir(parents=True, exist_ok=True)
        patterns = [
            "worlds/*/structures/mystructure/*.mcstructure",
            "worlds/*/behavior_packs/*/structures/mystructure/*.mcstructure",
            "behavior_packs/*/structures/mystructure/*.mcstructure",
            "development_behavior_packs/*/structures/mystructure/*.mcstructure",
        ]
        copied = 0
        for pattern in patterns:
            for path in root.glob(pattern):
                shutil.copy2(path, out / path.name)
                copied += 1
        if copied:
            self.plugin.logger.info(f"[{self.game}] {copied} fichier(s) .mcstructure copie(s) dans {out}")
        else:
            self.plugin.logger.warning(f"[{self.game}] fichiers .mcstructure introuvables dans {root}")
        return copied

    def _do_p1(self, player, args):
        self.selection.setdefault(player.name, {})["p1"] = self._block(player)
        player.send_message(f"Point 1 : {self._block(player)}")

    def _do_p2(self, player, args):
        self.selection.setdefault(player.name, {})["p2"] = self._block(player)
        player.send_message(f"Point 2 : {self._block(player)}")

    def _do_savearena(self, player, args):
        sel = self.selection.get(player.name, {})
        if "p1" not in sel or "p2" not in sel:
            player.send_message(f"Definis d'abord /p1{self.game} et /p2{self.game}.")
            return
        a, b = sel["p1"], sel["p2"]
        mn = [min(a[i], b[i]) for i in range(3)]
        mx = [max(a[i], b[i]) for i in range(3)]
        size = [mx[i] - mn[i] + 1 for i in range(3)]
        dimension = self._dim(player)
        areas = []
        for sx in range(0, size[0], 128):
            w = min(128, size[0] - sx)
            area = f"{self.game}_save_{sx}"
            self._area(area, mn[0] + sx, mn[2], mn[0] + sx + w - 1, mn[2] + size[2] - 1, dimension)
            areas.append(area)

        def save():
            spawns = []
            if self.template:
                old = self.template["min"]
                delta = [old[i] - mn[i] for i in range(3)]
                spawns = [[s[0] + delta[0], s[1] + delta[1], s[2] + delta[2], s[3]] for s in self.template["spawns"]]
                for i, _ in enumerate(self._tiles(self.template["size"])):
                    self._dim_cmd(dimension, f"structure delete {self._sname(i)}")
            for i, (ox, oy, oz, tx, ty, tz) in enumerate(self._tiles(size)):
                x, y, z = mn[0] + ox, mn[1] + oy, mn[2] + oz
                self._dim_cmd(dimension, f"structure save {self._sname(i)} {x} {y} {z} {x + tx - 1} {y + ty - 1} {z + tz - 1} disk")
            self.template = {"min": mn, "size": size, "spawns": spawns, "dimension": dimension}
            self._save_template()
            self._export_structures()
            player.send_message(f"Modele sauvegarde : {size[0]}x{size[1]}x{size[2]}, {len(spawns)} spawn(s).")

        def cleanup():
            for area in areas:
                self._dim_cmd(dimension, f"tickingarea remove {area}")

        self._later(60, save)
        self._later(180, cleanup)
        player.send_message("Sauvegarde du modele en cours...")

    def _do_addspawn(self, player, args):
        if not self.template:
            player.send_message(f"Sauvegarde d'abord le modele avec /savearena{self.game}.")
            return
        loc, mn = player.location, self.template["min"]
        rel = [round(loc.x - mn[0], 2), round(loc.y - mn[1], 2), round(loc.z - mn[2], 2), round(loc.yaw, 1)]
        self.template["spawns"].append(rel)
        self._save_template()
        player.send_message(f"Spawn #{len(self.template['spawns'])} ajoute (relatif) : {rel[:3]}")

    def _do_clearspawns(self, sender, args):
        if self.template:
            self.template["spawns"] = []
            self._save_template()
        sender.send_message("Spawns du modele supprimes.")

    def _do_arenabase(self, player, args):
        if self.data["arenas"]:
            player.send_message("Impossible : des arenes existent deja.")
            return
        x, _, z = self._block(player)
        self.data["base"] = [x, z]
        self._save_arenas()
        player.send_message(f"Zone de placement : x={x}, z={z}")

    def _do_listarenas(self, sender, args):
        if not self.data["arenas"]:
            sender.send_message("Aucune arene.")
            return
        for n, a in self.data["arenas"].items():
            sender.send_message(f"- {n} : origine {a['origin']}, {len(a['spawns'])} spawn(s)")

    def _do_placearena(self, sender, args):
        name = args[0].lower() if args else ""
        if not NAME_RE.match(name):
            sender.send_message("Nom invalide (a-z, 0-9, _).")
            return
        if not self.template:
            sender.send_message(f"Aucun modele : /savearena{self.game} d'abord.")
            return
        if name in self.data["arenas"]:
            sender.send_message("Ce nom existe deja.")
            return
        size, mn = self.template["size"], self.template["min"]
        spacing = self.data["spacing"]
        if size[0] + 32 > spacing:
            sender.send_message("Modele trop large pour l'espacement configure.")
            return
        if isinstance(sender, Player):
            loc = sender.location
            yaw = math.radians(loc.yaw)
            dist = 8 + size[0] / 2
            ox = math.floor(loc.x - math.sin(yaw) * dist)
            oz = math.floor(loc.z + math.cos(yaw) * dist)
            origin = [ox, math.floor(loc.y), oz]
            slot = 0
        else:
            used = {a["slot"] for a in self.data["arenas"].values()}
            slot = next(i for i in range(10000) if i not in used)
            bx, bz = self.data["base"]
            origin = [bx + slot * spacing, mn[1], bz]
        spawns = [[origin[0] + s[0], origin[1] + s[1], origin[2] + s[2], s[3]] for s in self.template["spawns"]]
        dimension = self.template.get("dimension", "overworld")
        arena = {"slot": slot, "origin": origin, "size": size, "spawns": spawns, "dimension": dimension, "ready": False}
        self.data["arenas"][name] = arena
        self._save_arenas()

        areas = []
        for sx in range(0, size[0], 128):
            w = min(128, size[0] - sx)
            area = f"{self.game}_{name}_{sx}"
            self._area(area, origin[0] + sx, origin[2], origin[0] + sx + w - 1, origin[2] + size[2] - 1, dimension)
            areas.append(area)

        def load():
            for i, (ox, oy, oz, *_r) in enumerate(self._tiles(size)):
                self._dim_cmd(dimension, f"structure load {self._sname(i)} {origin[0] + ox} {origin[1] + oy} {origin[2] + oz}")

        def finish():
            for area in areas:
                self._dim_cmd(dimension, f"tickingarea remove {area}")
            arena["ready"] = True
            for cb in self.on_arena_added:
                cb(name, arena)
            sender.send_message(f"Arene '{name}' prete ({len(spawns)} spawns).")

        self._later(60, load)
        self._later(160, finish)
        sender.send_message(f"Placement de '{name}' en cours...")

    def _do_cutarena(self, sender, args):
        name = args[0].lower() if args else ""
        arena = self.data["arenas"].get(name)
        if arena is None:
            sender.send_message("Arene inconnue.")
            return
        if self.can_remove and not self.can_remove(name):
            sender.send_message("Une partie est en cours dans cette arene.")
            return
        for cb in self.on_arena_removed:
            cb(name, arena)
        del self.data["arenas"][name]
        self._save_arenas()
        o, s = arena["origin"], arena["size"]
        dimension = arena.get("dimension", "overworld")
        areas = []
        for sx in range(0, s[0], 128):
            w = min(128, s[0] - sx)
            area = f"{self.game}_{name}_cut_{sx}"
            self._area(area, o[0] + sx, o[2], o[0] + sx + w - 1, o[2] + s[2] - 1, dimension)
            areas.append(area)

        def clear():
            for x in range(0, s[0], FILL_TILE):
                for y in range(0, s[1], FILL_TILE):
                    for z in range(0, s[2], FILL_TILE):
                        x1, y1, z1 = o[0] + x, o[1] + y, o[2] + z
                        x2 = o[0] + min(x + FILL_TILE, s[0]) - 1
                        y2 = o[1] + min(y + FILL_TILE, s[1]) - 1
                        z2 = o[2] + min(z + FILL_TILE, s[2]) - 1
                        self._dim_cmd(dimension, f"fill {x1} {y1} {z1} {x2} {y2} {z2} air")

        def cleanup():
            for area in areas:
                self._dim_cmd(dimension, f"tickingarea remove {area}")

        self._later(60, clear)
        self._later(200, cleanup)
        sender.send_message(f"Arene '{name}' retiree.")
