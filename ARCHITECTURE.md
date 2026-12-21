# ARCHITECTURE.md — VidFetch

Application de bureau Python : interface PySide6 (MVVM), moteur `yt-dlp` lancé en sous-processus
par `vidfetch/downloader/ytdlp_wrapper.py`, historique SQLite, réglages TOML.
Les règles détaillées sont dans `vidfetch/RULES.md`. Ce fichier fait foi pour les dépendances
entre couches : **`tests/unit/test_architecture.py` lit les tableaux ci-dessous** et échoue sur
tout import qui n'y figure pas.

## Appels permis

Une couche est un sous-paquet de `vidfetch/` (`ui/views`, `ui/viewmodels` et `ui/components`
sont des couches à part ; `ui` désigne le reste de `vidfetch/ui/` : `app.py`, `theme.py`,
`i18n.py`). Une couche peut toujours s'importer elle-même.

| Couche | Peut importer |
| --- | --- |
| `core` | — |
| `security` | `core` |
| `config` | `core` |
| `downloader` | `core` |
| `subtitles` | `core` |
| `queue` | `core` |
| `storage` | `core` |
| `providers` | `core`, `downloader` |
| `services` | `core`, `providers`, `downloader`, `subtitles`, `storage`, `security` |
| `ui/viewmodels` | `core`, `services` |
| `ui/components` | `core`, `ui` |
| `ui/views` | `ui/viewmodels`, `ui/components`, `ui` |
| `ui` | `core`, `config`, `downloader`, `providers`, `queue`, `services`, `storage`, `subtitles`, `security`, `ui/views`, `ui/viewmodels`, `ui/components` |
| `__main__` | `core`, `config`, `downloader`, `providers`, `queue`, `services`, `storage`, `subtitles`, `security`, `ui` |

## Bibliothèques réservées

| Bibliothèque | Permise dans |
| --- | --- |
| `PySide6` | `ui`, `ui/views`, `ui/viewmodels`, `ui/components` |
| `qasync` | `ui` |
| `yt_dlp` | — (jamais importé : `yt-dlp` est lancé en sous-processus) |

## Écarts connus

Imports présents dans le code au 21/12/2026 qui contredisent le tableau. Le test les tolère ;
il échoue si un écart nouveau apparaît. Retirer une ligne dès que l'écart est résorbé.

| Fichier | Importe en plus |
| --- | --- |
| `vidfetch/ui/components/thumbnail_widget.py` | `config` |
| `vidfetch/ui/viewmodels/queue_viewmodel.py` | `queue` |
| `vidfetch/ui/viewmodels/search_viewmodel.py` | `config`, `downloader`, `queue` |
| `vidfetch/ui/viewmodels/settings_viewmodel.py` | `config`, `storage` |
| `vidfetch/ui/viewmodels/url_input_viewmodel.py` | `downloader`, `queue` |
| `vidfetch/ui/views/history_view.py` | `core`, `storage` |
| `vidfetch/ui/views/main_window.py` | `config`, `core` |
| `vidfetch/ui/views/queue_view.py` | `core` |
| `vidfetch/ui/views/search_view.py` | `core` |
| `vidfetch/ui/views/settings_view.py` | `core` |
| `vidfetch/ui/views/url_input_view.py` | `config`, `core`, `services` |

## Décisions

Les choix structurants sont dans `docs/adr/`.
