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

Les commandes du jeu seront ajoutées avec le code des arènes et des matchs.

## Intégration matchmaking

Le plugin expose l'API attendue par Endstone-MiniGame :

```python
def mm_list_arenas(self) -> list: ...
def mm_start_game(self, players, arena_id) -> bool: ...
def mm_remove_player(self, player) -> None: ...
```

Il peut donc être relié à un jeu via `/mm create quake Quake` dans le plugin de matchmaking.

## Release

Pousser sur `main` déclenche le build et la publication du wheel via GitHub Actions.
