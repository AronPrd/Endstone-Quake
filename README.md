# Endstone-Quake

Plugin mini-jeu Quake pour serveur Endstone.

## Installation

Placez le fichier `endstone_quake-X.Y.Z-py3-none-any.whl` dans le dossier `plugins/` du serveur, puis redemarrez.

## Auto-update

Le plugin verifie la derniere release stable GitHub :

- au demarrage ;
- a l'arret du serveur ;

Lorsqu'une version plus recente est disponible, le wheel est telecharge dans `plugins/`, l'ancienne installation est supprimee, puis la nouvelle version est appliquee au redemarrage suivant. Les prereleases et versions beta sont ignorees.

## Permissions

Le plugin n'utilise que deux permissions, basees sur les OP :

| Permission | Defaut | Usage |
|---|---|---|
| `quake.command.use` | `true` | Consulter les arenes : `/quake list` |
| `quake.command.admin` | `op` | Tout le reste : arenes, `/quake join`, `/quake stop` |

Seul `quake.command.use` est accorde aux joueurs normaux. Toutes les commandes d'administration (gestion des arenes, join, stop) passent par `quake.command.admin` et sont donc reservees aux OP.

## Commandes

### Arenes (OP)

| Commande | Description |
|---|---|
| `/p1quake` | Definit le coin 1 du modele d'arene |
| `/p2quake` | Definit le coin 2 du modele d'arene |
| `/savearenaquake` | Sauvegarde le modele (blocs + spawns) |
| `/addspawnquake` | Ajoute un spawn au modele a la position actuelle |
| `/clearspawnsquake` | Supprime tous les spawns du modele |
| `/placearenaquake <nom>` | Place une arene devant le joueur |
| `/cutarenaquake <nom>` | Retire une arene et vide sa zone |
| `/listarenasquake` | Liste les arenes et leurs spawns |

Le modele est sauvegarde par tranches de 64 blocs via des structures natives Bedrock, puis recharge automatiquement lors du placement. Une arene en cours de partie ne peut pas etre retiree.

### Matchs

| Commande | Description | Acces |
|---|---|---|
| `/quake join <arene>` | Rejoint une partie **en cours** sur l'arene (n'en cree pas) | OP |
| `/quake stop <arene>` | Arrete la partie en cours (ou la premiere partie active si aucune arene n'est precisee) | OP |
| `/quake list` | Liste les arenes et leur etat | Tous |

Le lancement d'une partie se fait via le matchmaking Endstone-MiniGame (voir plus bas), pas par une commande manuelle.

## Deroulement d'une partie

- Compte a rebours de 5 secondes avec teleportation sur les spawns.
- Premier joueur a 25 kills remporte la partie, ou fin apres 10 minutes.
- Alerte a 5 kills restants pour le joueur en tete.
- Respawn automatique apres elimination avec 3 secondes d'invincibilite.
- Scoreboard lateral par arene affichant les kills.
- Nettoyage automatique des tags, de l'arme et du scoreboard en fin de partie.

## Securite des joueurs

- Si un joueur se deconnecte en pleine partie, il est immediatement retire du match.
- Son arme Quake et son tag d'invincibilite lui sont retires pour ne rien laisser dans son inventaire.
- A sa reconnexion, tout objet residuel de Quake est retire s'il ne participe pas a une partie.
- Si un joueur quitte et que la partie se retrouve vide, elle est terminee automatiquement.

## Arme

L'arme est un `minecraft:iron_spear` nomme **Quake**, donne automatiquement au joueur.

- Clic droit pour tirer un rayon d'une portee de 60 blocs.
- Cooldown de 1,2 seconde avec barre de reload dans l'action bar.
- Headshot si le rayon touche la tete (au-dessus de 1,55 bloc).
- Particules et sons differents pour les kills normaux et les headshots.
- Le rayon est bloque par les blocs pleins.

## Fichiers de configuration

Les donnees sont stockees dans `plugins/quake/` :

| Fichier | Contenu |
|---|---|
| `template/template.json` | Modele d'arene : position min, taille, spawns relatifs, dimension |
| `arenas.json` | Base de placement, espacement et arenes placees |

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

## Integration Endstone-MiniGame

Le plugin expose l'API attendue par Endstone-MiniGame :

```python
def mm_list_arenas(self) -> list: ...
def mm_start_game(self, players, arena_id) -> bool: ...
def mm_remove_player(self, player) -> None: ...
```

Le matchmaking ne gere aucune arene : il interroge le plugin Quake, qui lui renvoie la liste des arenes libres et lance les parties via `mm_start_game`.

### Commandes exactes

```text
/mm sethub
/mm create quake quake
/mm setlobby quake
/mm set quake min_players 2
/mm set quake max_players 16
/mm set quake countdown_seconds 15
```

Le deuxieme argument de `/mm create` doit etre **exactement** `quake`, la cle du plugin chargee par Endstone. Le premier argument `quake` est l'identifiant du jeu utilise par les joueurs.

Les joueurs rejoignent ensuite avec :

```text
/join quake
```

et quittent avec `/leave`.

### Ordre de mise en place

1. Placer au moins une arene avec `/placearenaquake <nom>`.
2. Definir le hub avec `/mm sethub`.
3. Creer le jeu avec `/mm create quake quake`.
4. Definir le lobby avec `/mm setlobby quake`.
5. Ajuster les parametres avec `/mm set quake ...`.
6. Les joueurs utilisent `/join quake`.

Verifier la liaison et les arenes disponibles avec `/mm list`.

## Licence

Ce projet est distribue sous la **ObiDev Studios Plugin License**.

- Utilisation non commerciale uniquement.
- Revente et redistribution payante interdites sans autorisation ecrite.
- Attribution obligatoire a ObiDev Studios.

Le texte complet se trouve dans le fichier `LICENSE`.

## Release

Pousser sur `main` declenche le build et la publication du wheel via GitHub Actions.
