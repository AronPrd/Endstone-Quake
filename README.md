# Endstone-Quake

Plugin mini-jeu Quake pour serveur Endstone.

## Installation

Placez le fichier `endstone_quake-X.Y.Z-py3-none-any.whl` dans le dossier `plugins/` du serveur, puis redémarrez.

## Auto-update

Le plugin vérifie la dernière release stable GitHub :

- au démarrage ;
- à l'arrêt du serveur ;

Lorsqu'une version plus récente est disponible, le wheel est téléchargé dans `plugins/`, l'ancienne installation est supprimée, puis la nouvelle version est appliquée au redémarrage suivant. Les préreleases et versions bêta sont ignorées.

## Commandes

### Arènes

| Commande | Description | Permission |
|---|---|---|
| `/p1quake` | Définit le coin 1 du modèle d'arène | `quake.arena.admin` |
| `/p2quake` | Définit le coin 2 du modèle d'arène | `quake.arena.admin` |
| `/savearenaquake` | Sauvegarde le modèle (blocs + spawns) | `quake.arena.admin` |
| `/addspawnquake` | Ajoute un spawn au modèle à la position actuelle | `quake.arena.admin` |
| `/clearspawnsquake` | Supprime tous les spawns du modèle | `quake.arena.admin` |
| `/placearenaquake <nom>` | Place une arène devant le joueur | `quake.arena.admin` |
| `/cutarenaquake <nom>` | Retire une arène et vide sa zone | `quake.arena.admin` |
| `/listarenasquake` | Liste les arènes et leurs spawns | `quake.arena.admin` |
| `/arenabasequake` | Définit la zone de placement (x, z) | `quake.arena.admin` |

Le modèle est sauvegardé par tranches de 64 blocs via des structures natives Bedrock, puis rechargé automatiquement lors du placement. Les fichiers `.mcstructure` sont aussi copiés dans `plugins/quake/structures/mystructure/`. Une arène en cours de partie ne peut pas être retirée.

### Matchs

| Commande | Description | Permission |
|---|---|---|
| `/quake join <arène>` | Rejoint ou crée une partie sur l'arène (alias : `rejoindre`) | `quake.command.use` |
| `/quake leave` | Quitte la partie en cours (alias : `quitter`) | `quake.command.use` |
| `/quake list` | Liste les arènes et leur état (alias : `arenas`) | `quake.command.use` |
| `/quake start <arène>` | Lance la partie sur l'arène | `quake.command.admin` |
| `/quake stop <arène>` | Arrête la partie en cours | `quake.command.admin` |

## Permissions

| Permission | Défaut | Usage |
|---|---|---|
| `quake.command.use` | `true` | Commandes joueur : `/quake join`, `/quake leave`, `/quake list` |
| `quake.command.admin` | `op` | Administration des parties : `/quake start`, `/quake stop` |
| `quake.arena.admin` | `op` | Création, sauvegarde, placement et suppression des arènes |

Pour donner l'administration des arènes à un grade non-op :

```text
/luckperms grant <groupe> permission quake.arena.admin
```

## Déroulement d'une partie

- Compte à rebours de 5 secondes avec téléportation sur les spawns.
- Premier joueur à 25 kills remporte la partie, ou fin après 10 minutes.
- Alerte à 5 kills restants pour le joueur en tête.
- Respawn automatique après élimination avec 3 secondes d'invincibilité.
- Scoreboard latéral par arène affichant les kills.
- Nettoyage automatique des tags, de l'arme et du scoreboard en fin de partie.

## Arme

L'arme est un `minecraft:iron_spear` nommé **Quake**, donné automatiquement au joueur.

- Clic droit pour tirer un rayon d'une portée de 60 blocs.
- Cooldown de 1,2 seconde avec barre de reload dans l'action bar.
- Headshot si le rayon touche la tête (au-dessus de 1,55 bloc).
- Particules et sons différents pour les kills normaux et les headshots.
- Le rayon est bloqué par les blocs pleins.

## Fichiers de configuration

Les données sont stockées dans `plugins/quake/` :

| Fichier | Contenu |
|---|---|
| `template/template.json` | Modèle d'arène : position min, taille, spawns relatifs, dimension |
| `arenas.json` | Base de placement, espacement et arènes placées |
| `structures/mystructure/` | Copie des fichiers `.mcstructure` générés |

Structure de `arenas.json` :

```json
{
  "base": [-100000, 0],
  "spacing": 1000,
  "arenas": {
    "nom": {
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

## Intégration Endstone-MiniGame

Le plugin expose l'API attendue par Endstone-MiniGame :

```python
def mm_list_arenas(self) -> list: ...
def mm_start_game(self, players, arena_id) -> bool: ...
def mm_remove_player(self, player) -> None: ...
```

Le matchmaking ne gère aucune arène : il interroge le plugin Quake, qui lui renvoie la liste des arènes libres et lance les parties via `mm_start_game`.

### Commandes exactes

```text
/mm sethub
/mm create quake quake
/mm setlobby quake
/mm set quake min_players 2
/mm set quake max_players 16
/mm set quake countdown_seconds 15
```

Le deuxième argument de `/mm create` doit être **exactement** `quake`, la clé du plugin chargée par Endstone. Le premier argument `quake` est l'identifiant du jeu utilisé par les joueurs.

Les joueurs rejoignent ensuite avec :

```text
/join quake
```

et quittent avec `/leave`.

### Ordre de mise en place

1. Placer au moins une arène avec `/placearenaquake <nom>`.
2. Définir le hub avec `/mm sethub`.
3. Créer le jeu avec `/mm create quake quake`.
4. Définir le lobby avec `/mm setlobby quake`.
5. Ajuster les paramètres avec `/mm set quake ...`.
6. Les joueurs utilisent `/join quake`.

Vérifier la liaison et les arènes disponibles avec `/mm list`.

## Licence

Ce projet est distribué sous la **ObiDev Studios Plugin License**.

- Utilisation non commerciale uniquement.
- Revente et redistribution payante interdites sans autorisation écrite.
- Attribution obligatoire à ObiDev Studios.

Le texte complet se trouve dans le fichier `LICENSE`.

## Release

Pousser sur `main` déclenche le build et la publication du wheel via GitHub Actions.
