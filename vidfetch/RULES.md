# RULES.md — VidFetch
# Règles pour Claude Sonnet (et tout assistant IA) travaillant sur ce projet.
# Ce fichier prime sur tout le reste en cas de doute.

---

## Contexte du projet

VidFetch est une application desktop open-source Python permettant de rechercher,
prévisualiser et télécharger des vidéos, de l'audio et des sous-titres depuis
YouTube et toute plateforme supportée par yt-dlp.

- **GUI** : PySide6 (priorité absolue)
- **Backend** : Python 3.11+, yt-dlp en subprocess isolé
- **Pattern UI** : MVVM strict
- **Gestionnaire de paquets** : uv (jamais pip direct)
- **Linter** : ruff
- **Type checker** : mypy --strict
- **Tests** : pytest + pytest-asyncio
- **OS cibles** : Linux + Windows

---

## Règles absolues — ne jamais enfreindre

### 1. Séparation des couches

```
ui/views/       → importe uniquement ui/viewmodels/ et ui/components/
ui/viewmodels/  → importe uniquement services/ et core/
services/       → importe uniquement providers/, downloader/, subtitles/, storage/, core/
providers/      → importe uniquement core/ et downloader/ytdlp_wrapper.py
core/           → stdlib uniquement, zéro dépendance externe
```

Toute violation = refus immédiat.

### 2. Sécurité — non négociable

- **subprocess** : toujours une liste d'args, jamais `shell=True`, jamais de f-string dans les args
- **Chemins** : toujours `pathlib.Path`, jamais `os.path`, toujours `.resolve()` avant usage
- **Cookies** : jamais loggés même en DEBUG, stockés chiffrés
- **Entrées utilisateur** : toutes les URLs et chemins passent par un validateur avant usage
- **yt-dlp** : jamais importé directement (`import yt_dlp`) — toujours via `YtDlpWrapper` en subprocess

### 3. Threading Qt

- Les workers ne touchent **jamais** aux widgets PySide6 directement
- Communication worker → UI : **uniquement** Signal/Slot ou `QMetaObject.invokeMethod`
- Tout appel réseau ou I/O bloquant : dans un `QRunnable` ou coroutine asyncio
- Jamais d'opération bloquante dans le Main Thread Qt

### 4. Qualité du code

- Type hints complets sur toutes les fonctions et méthodes publiques
- Docstrings Google style sur toutes les classes publiques
- `except Exception` nu interdit — toujours logger et traiter explicitement
- `print()` interdit en production — utiliser `logging`
- `TODO` sans numéro d'issue GitHub : interdit
- Fichiers > 300 lignes : à découper

---

## Conventions

### Nommage
- Classes : `PascalCase`
- Fonctions/méthodes/variables : `snake_case`
- Constantes : `UPPER_SNAKE_CASE`
- Privé : `_prefixe_underscore`
- Fichiers : `snake_case.py`
- Tests : `test_<nom_du_module>.py`

### Imports
- Toujours absolus : `from vidfetch.core.entities import VideoMetadata`
- Ordre : stdlib → third-party → local (ruff s'en charge)

---

## Structure des fichiers

```
vidfetch/
├── core/
│   ├── entities.py            # dataclasses immuables, zéro dep externe
│   ├── interfaces.py          # ABC uniquement
│   └── exceptions.py          # hiérarchie d'exceptions custom
├── providers/
│   ├── registry.py            # détection provider par URL
│   ├── youtube.py             # vidéos, playlists, chaînes, recherche
│   └── generic.py             # fallback toute URL yt-dlp
├── downloader/
│   ├── ytdlp_wrapper.py       # SEUL fichier qui sait que yt-dlp existe
│   ├── format_selector.py     # profils qualité
│   └── post_processor.py      # FFmpeg remux + conversion
├── subtitles/
│   ├── fetcher.py
│   └── embedder.py
├── services/
│   ├── search_service.py
│   ├── download_service.py
│   ├── batch_input_parser.py  # multi-URL, .txt, détection type
│   ├── playlist_resolver.py   # playlists + chaînes
│   └── profile_manager.py
├── queue/
│   └── download_queue.py      # thread-safe, pause/cancel/retry
├── storage/
│   ├── history_repository.py  # SQLite async + export CSV
│   └── cookie_manager.py
├── security/
│   ├── path_sanitizer.py
│   └── url_validator.py
├── ui/
│   ├── app.py
│   ├── theme.py
│   ├── views/
│   │   ├── main_window.py
│   │   ├── search_view.py
│   │   ├── url_input_view.py
│   │   ├── queue_view.py
│   │   ├── history_view.py
│   │   └── settings_view.py
│   ├── viewmodels/
│   │   ├── search_viewmodel.py
│   │   ├── queue_viewmodel.py
│   │   └── settings_viewmodel.py
│   └── components/
│       ├── result_card.py
│       ├── thumbnail_widget.py
│       ├── progress_widget.py
│       ├── format_selector_widget.py
│       └── subtitle_picker_widget.py
├── config/
│   └── settings.py            # TOML, XDG_CONFIG_HOME / AppData
└── __main__.py
tests/
├── conftest.py
├── fixtures/                  # JSON capturés de yt-dlp pour les mocks
├── unit/
└── integration/
```

---

## Patterns obligatoires

### Subprocess sécurisé
```python
# CORRECT
args = [str(self._binary), "--option", valeur]
proc = await asyncio.create_subprocess_exec(*args, stdout=PIPE, stderr=PIPE)

# INTERDIT — injection shell possible
proc = subprocess.run(f"yt-dlp --option {valeur}", shell=True)
```

### ViewModel
```python
class MonViewModel(QObject):
    data_changed = Signal(list)
    error_occurred = Signal(str)
    loading_changed = Signal(bool)

    def __init__(self, service: MonService) -> None:
        super().__init__()
        self._service = service
    # Zéro widget PySide6 ici — testable sans QApplication
```

### Gestion des erreurs
```python
try:
    result = await self._provider.fetch_metadata(url)
except ProviderError as exc:
    logger.error("fetch_metadata failed for %s: %s", url, exc)
    raise
except Exception as exc:
    logger.exception("Unexpected error for %s", url)
    raise VidfetchError(f"Unexpected: {exc}") from exc
```

---

## Ce que l'IA ne doit PAS faire

- Proposer `subprocess.run(shell=True, ...)`
- Importer `yt_dlp` directement hors de `ytdlp_wrapper.py`
- Mettre de la logique métier dans `ui/views/` ou `ui/components/`
- Utiliser `os.path` au lieu de `pathlib.Path`
- Utiliser `pickle` pour la sérialisation
- Créer des configs en XML
- Écrire du code sans type hints
- Accéder au filesystem sans valider le chemin avant

---

## Checklist avant de soumettre du code

- [ ] `ruff check .` → 0 erreur
- [ ] `mypy --strict vidfetch/` → 0 erreur
- [ ] `pytest` → 100% pass
- [ ] Aucun `shell=True` dans le diff
- [ ] Aucun import `yt_dlp` hors de `ytdlp_wrapper.py`
- [ ] Aucun import PySide6 hors de `ui/`
- [ ] Aucune logique métier dans `ui/views/` ou `ui/components/`
- [ ] Aucun chemin construit sans `.resolve()` et validation
