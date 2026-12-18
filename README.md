# Endstone-Quake

Quake mini-game plugin for Endstone servers.

## Installation

Drop `endstone_quake-X.Y.Z-py3-none-any.whl` into the server's `plugins/` folder, then restart.

## Auto-update

The plugin checks the latest stable GitHub release:

- on startup;
- on server shutdown.

When a newer version is available, the wheel is downloaded to `plugins/`, the previous installation is removed and the new version is installed. Restart the server to apply it. Pre-releases and beta versions are ignored.

## Permissions

The plugin uses two OP-based permissions:

| Permission | Default | Usage |
|---|---|---|
| `quake.command.use` | `true` | View arenas: `/quake list` |
| `quake.command.admin` | `op` | Everything else: arenas, `/quake join`, `/quake stop` |

Only `quake.command.use` is granted to normal players. All administrative commands (arena management, join, stop) go through `quake.command.admin` and are therefore reserved for operators.

## Commands

### Arenas (OP)

| Command | Description |
|---|---|
| `/p1quake` | Set corner 1 of the arena template |
| `/p2quake` | Set corner 2 of the arena template |
| `/savearenaquake` | Save the template (blocks + spawns) |
| `/addspawnquake` | Add a spawn to the template at your position |
| `/clearspawnsquake` | Remove all template spawns |
| `/placearenaquake <name>` | Place an arena in front of the player |
| `/cutarenaquake <name>` | Remove an arena and clear its area |
| `/listarenasquake` | List arenas and their spawns |

The template is saved in 64-block slices using native Bedrock structures, then loaded automatically when placing. An arena with a running match cannot be removed.

### Matches

| Command | Description | Access |
|---|---|---|
| `/quake join <arena>` | Join a **running** match on the arena (does not create one) | OP |
| `/quake stop <arena>` | Stop the running match (or the first active match if no arena is given) | OP |
| `/quake list` | List arenas and their state | Everyone |

Matches are launched through the Endstone-MiniGame matchmaking (see below), not by a manual command.

## Match flow

- 5-second countdown with teleportation to the spawns.
- First player to 25 kills wins, or the match ends after 10 minutes.
- Alert when the leader is 5 kills away from victory.
- Automatic respawn after elimination with 3 seconds of invincibility.
- Per-arena sidebar scoreboard showing kills.
- Automatic cleanup of tags, weapon and scoreboard at the end of the match.

## Player safety

- If a player disconnects mid-match, they are removed from the match immediately.
- Their Quake weapon and invincibility tag are removed so nothing is left in their inventory.
- On reconnection, any leftover Quake item is removed if they are not in a match.
- If a player leaves and the match becomes empty, it ends automatically.

## Weapon

The weapon is a `minecraft:iron_spear` named **Quake**, given automatically to the player.

- Right-click to fire a ray with a 60-block range.
- 1.2-second cooldown with a reload bar in the action bar.
- Headshot when the ray hits the head (above 1.55 blocks).
- Different particles and sounds for normal kills and headshots.
- The ray is blocked by solid blocks.

## Configuration files

Data is stored in `plugins/quake/`:

| File | Content |
|---|---|
| `template/template.json` | Arena template: min position, size, relative spawns, dimension |
| `arenas.json` | Placement base, spacing and placed arenas |

Structure of `arenas.json`:

```json
{
  "base": [-100000, 0],
  "spacing": 1000,
  "arenas": {
    "name": {
      "slot": 0,
      "origin": [0, 0, 0],
      "size": [64, 32, 64],
      "spawns": [[0, 0, 0, 0]],
      "dimension": "overworld",
      "ready": true
    }
  }
}
```

## Endstone-MiniGame integration

The plugin exposes the API expected by Endstone-MiniGame:

```python
def mm_list_arenas(self) -> list: ...
def mm_start_game(self, players, arena_id) -> bool: ...
def mm_remove_player(self, player) -> None: ...
```

Matchmaking does not manage arenas: it queries the Quake plugin, which returns the list of free arenas and starts matches through `mm_start_game`.

### Exact commands

```text
/mm sethub
/mm create quake quake
/mm setlobby quake
/mm set quake min_players 2
/mm set quake max_players 16
/mm set quake countdown_seconds 15
```

The second argument of `/mm create` must be **exactly** `quake`, the key of the plugin loaded by Endstone. The first `quake` argument is the game identifier used by players.

Players then join with:

```text
/join quake
```

and leave with `/leave`.

### Setup order

1. Place at least one arena with `/placearenaquake <name>`.
2. Set the hub with `/mm sethub`.
3. Create the game with `/mm create quake quake`.
4. Set the lobby with `/mm setlobby quake`.
5. Adjust settings with `/mm set quake ...`.
6. Players use `/join quake`.

Check the link and available arenas with `/mm list`.

## Release

Pushing to `main` triggers the build and publishes the wheel through GitHub Actions.
