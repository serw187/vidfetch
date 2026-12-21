# VidFetch — Prompts conversations #2, #3, #4
# Copier-coller tel quel en début de chaque nouvelle conversation.
# Chaque prompt est autonome et contient tout le contexte nécessaire.

================================================================================
CONVERSATION #2 — Backend complet
================================================================================

Tu es un ingénieur Python senior. Tu vas implémenter le backend complet de
VidFetch, une application desktop de téléchargement de vidéos/audio/sous-titres.

## Ce que fait l'application (besoin réel)

Un utilisateur peut :
- Saisir une ou plusieurs URLs (vidéos, playlists, chaînes YouTube, ou toute URL yt-dlp)
- Chercher des vidéos par texte avec filtre de langue
- Choisir ce qu'il veut : vidéo+audio, audio seul, sous-titres seuls, ou combinaisons
- Choisir la qualité (Mobile / 720p / 1080p / Best / Audio / Custom)
- Lancer des téléchargements en parallèle avec pause/cancel/retry
- Retrouver ce qu'il a déjà téléchargé (historique SQLite + export CSV)
- Ne pas retélécharger ce qui existe déjà (détection doublons)

## Architecture (définie en conversation #1 — ne pas modifier)

Clean Architecture 4 couches. Règle stricte : les dépendances pointent toujours
vers le Domain (core/), jamais vers l'extérieur.

```
ui/           → viewmodels/ → services/ → providers/ + downloader/ + storage/
                                        → core/ (entities, interfaces, exceptions)
```

- Pattern UI : MVVM (la GUI est en conversation #3, pas ici)
- yt-dlp : subprocess async uniquement, jamais importé directement
- OS cibles : Linux + Windows
- Python 3.11+, uv, ruff, mypy --strict, pytest

## Lire RULES.md avant de commencer

Les règles de sécurité, de style et de séparation des couches sont dans RULES.md
à la racine du projet. Elles sont non négociables.

## Ce que tu dois produire — dans cet ordre exact

### 1. Setup projet
- `pyproject.toml` complet : dépendances pinnées, groupes prod/dev/test,
  scripts entry points (`vidfetch` GUI et `vidfetch-cli` headless),
  config ruff et mypy incluse
- `Makefile` : cibles install, lint, typecheck, test, test-cov, clean
- `setup_venv.sh` (Linux/macOS) et `setup_venv.ps1` (Windows)

### 2. core/ — zéro dépendance externe

`core/entities.py` — dataclasses frozen :
- `VideoFormat` : format_id, ext, resolution, filesize_approx, vcodec, acodec
- `SubtitleTrack` : language_code, language_name, fmt, is_auto_generated
- `VideoMetadata` : url, title, description, duration_seconds, thumbnail_url,
  uploader, upload_date, view_count, formats, subtitles, provider_id, is_playlist,
  playlist_count (None si pas playlist)
- `DownloadJob` : job_id, metadata, chosen_format, chosen_subtitles (peut être vide),
  output_dir, status, progress_pct, speed_bps, eta_seconds, error_message, created_at
- `DownloadStatus` : PENDING, RUNNING, PAUSED, DONE, FAILED, CANCELLED
- `SubtitleFormat` : SRT, VTT, ASS
- `DownloadProfile` : name, video_quality (enum), audio_format, embed_subtitles,
  subtitle_languages, output_template

`core/interfaces.py` — ABC uniquement :
- `AbstractProvider` : provider_id, can_handle(url), fetch_metadata(url),
  search(query, max_results, language)
- `AbstractDownloader` : download(job, on_progress, on_error), cancel(job_id)

`core/exceptions.py` :
- `VidfetchError` (base), `ProviderError`, `DownloaderError`,
  `SubtitleError`, `SecurityError`, `StorageError`

### 3. security/

`security/url_validator.py` — URLValidator :
- Valide le schéma (http/https uniquement)
- Rejette les IP privées (SSRF prevention)
- Retourne une URL nettoyée ou lève SecurityError

`security/path_sanitizer.py` — PathSanitizer :
- Neutralise le path traversal (../, etc.)
- Sanitise les noms de fichiers (caractères interdits Windows + Unix, longueur max 255,
  noms réservés Windows : CON, PRN, AUX, NUL, COM1-9, LPT1-9)
- Vérifie que le chemin résolu reste dans le dossier de sortie autorisé
- Toujours utiliser `.resolve()` avant comparaison

### 4. providers/

`providers/registry.py` — ProviderRegistry :
- `register(provider)` et `resolve(url) -> AbstractProvider`
- Fallback vers GenericProvider si aucun match spécifique

`providers/youtube.py` — YouTubeProvider :
- `can_handle` : détecte youtube.com, youtu.be, youtube.com/shorts/
- `fetch_metadata` : vidéo unique ET playlist ET chaîne
  (détecter /playlist?list=, /channel/, /user/, /@handle)
- `search` : `ytsearch{n}:{query}` avec filtre `language` optionnel
- Mapping complet vers VideoMetadata (formats, subtitles, is_playlist, playlist_count)

`providers/generic.py` — GenericProvider :
- `can_handle` : toujours True (fallback)
- `fetch_metadata` et `search` : délègue à YtDlpWrapper
- Pas de recherche textuelle (search retourne [])

### 5. downloader/

`downloader/ytdlp_wrapper.py` — YtDlpWrapper :
- `__init__(binary_path: str)` — chemin vers le binaire yt-dlp
- `extract_info(url, download=False) -> dict` — subprocess async, gère playlists
  (plusieurs lignes JSON) et vidéos simples
- `download(job, on_progress, output_path) -> None` — progress parsing
  (`[download] X% of Y at Z ETA W`), gestion cookies via fichier temp sécurisé
  (créé dans tempfile.mkdtemp(), supprimé après, jamais passé en clair en arg CLI)
- `cancel(job_id) -> None` — kill du subprocess
- Timeout configurable, pas de shell=True, args toujours en liste

`downloader/format_selector.py` — FormatSelector :
- Profils : MOBILE (≤480p), STANDARD (720p), HQ (1080p), BEST, AUDIO_ONLY, CUSTOM
- `select(formats, profile) -> VideoFormat`
- Pour AUDIO_ONLY : sélection du meilleur stream audio pur

`downloader/post_processor.py` — PostProcessor :
- `remux_to_mkv(video_path, subtitle_tracks) -> Path`
- `convert_to_audio(video_path, fmt="mp3") -> Path`
- subprocess FFmpeg, args en liste, même règles sécurité que YtDlpWrapper

### 6. subtitles/

`subtitles/fetcher.py` — SubtitleFetcher :
- `fetch(metadata, languages, fmt) -> list[tuple[SubtitleTrack, bytes]]`
- Gère auto-subs séparément (flag is_auto_generated)
- Retourne le contenu brut des fichiers

`subtitles/embedder.py` — SubtitleEmbedder :
- `embed_in_mkv(video_path, tracks) -> Path` — mux via FFmpeg
- `write_sidecar(directory, track, content) -> Path` — fichier .srt/.vtt sidecar

### 7. services/

`services/batch_input_parser.py` — BatchInputParser :
- Parse une chaîne multi-ligne (1 entrée par ligne) ou un fichier .txt
- Détecte le type de chaque entrée :
  `InputType` : SINGLE_VIDEO, PLAYLIST, CHANNEL, SEARCH_QUERY, UNKNOWN
- Dédoublonne, valide via URLValidator, retourne `list[ParsedInput]`
- `ParsedInput` : raw, normalized_url, input_type, provider_id (si détecté)

`services/playlist_resolver.py` — PlaylistResolver :
- `resolve(url) -> list[VideoMetadata]` — expand playlist ou chaîne
- Pagination gérée, limite configurable (défaut : pas de limite)
- Retourne les métadonnées de chaque vidéo individuellement

`services/search_service.py` — SearchService :
- `search(query, max_results, language) -> list[VideoMetadata]`
- Cache LRU en mémoire (128 entrées, 5 min TTL)
- `fetch_metadata(url) -> VideoMetadata` — dispatch vers le bon provider

`services/download_service.py` — DownloadService :
- `start(job) -> None` — orchestre Wrapper + FormatSelector + SubtitleFetcher + PostProcessor
- Callbacks : `on_progress(job)`, `on_error(job, exc)`, `on_complete(job)`
- Vérifie les doublons via HistoryRepository avant de lancer

`services/profile_manager.py` — ProfileManager :
- CRUD sur les profils utilisateur (TOML persisté)
- Profils par défaut non supprimables
- `get_active() -> DownloadProfile`

### 8. queue/

`queue/download_queue.py` — DownloadQueue :
- Thread-safe (threading.Lock)
- `enqueue(job, priority=NORMAL) -> DownloadJob`
- `pause(job_id)`, `resume(job_id)`, `cancel(job_id)`
- `pause_all()`, `resume_all()`
- Retry policy : max_retries=3, back-off exponentiel
- Observer pattern : `subscribe(callback)` / `unsubscribe(callback)`
- Nettoyage des fichiers partiels sur cancel

### 9. storage/

`storage/history_repository.py` — HistoryRepository :
- aiosqlite, migrations versionnées (table schema_version)
- `add(job) -> None`, `exists(url) -> bool` (anti-doublon)
- `search(query, provider, status, date_from, date_to) -> list[DownloadJob]`
- `export_csv(path) -> None`
- `delete(job_id) -> None`

`storage/cookie_manager.py` — CookieManager :
- Import format Netscape (export standard des navigateurs) et JSON
- Stockage chiffré (Fernet/AES) — clé dans le keyring OS (keyring lib)
- `get_cookie_file() -> Path` — fichier temporaire décrypté, durée de vie limitée
- JAMAIS de cookies dans les logs

### 10. config/

`config/settings.py` — Settings :
- Dataclass avec valeurs par défaut
- Persistance TOML dans `XDG_CONFIG_HOME/vidfetch/` (Linux) ou `%APPDATA%/vidfetch/` (Windows)
- Clés : output_dir, default_profile, max_concurrent_downloads, theme,
  language, ytdlp_binary_path, ffmpeg_binary_path, log_level

### 11. CLI minimale

`__main__.py` :
- `python -m vidfetch <url> [--audio] [--subs fr,en] [--quality 1080p] [--output DIR]`
- Lance la GUI par défaut si aucun arg
- `python -m vidfetch --cli <url> ...` pour le mode CLI headless

### 12. Tests

Pour chaque module :
- Mock de YtDlpWrapper (fixture JSON dans `tests/fixtures/`)
- Zéro appel réseau réel
- `conftest.py` avec fixtures partagées

Fichiers de fixture minimum requis :
- `tests/fixtures/youtube_video.json` — réponse yt-dlp pour une vidéo
- `tests/fixtures/youtube_playlist.json` — réponse yt-dlp pour une playlist
- `tests/fixtures/youtube_channel.json` — réponse yt-dlp pour une chaîne

Tests obligatoires :
- `test_url_validator.py` : URLs valides, IPs privées, schémas interdits
- `test_path_sanitizer.py` : path traversal, noms réservés Windows, unicode
- `test_youtube_provider.py` : vidéo, playlist, chaîne, recherche
- `test_batch_input_parser.py` : multi-URL, .txt, doublons, types
- `test_download_queue.py` : enqueue, pause, cancel, retry, thread-safety
- `test_history_repository.py` : CRUD, anti-doublon, export CSV, recherche

## Format de réponse

Produis les fichiers un par un dans l'ordre listé.
- Chemin complet en commentaire en tête de chaque fichier
- Justification brève des choix non évidents avant le code
- Commence par `pyproject.toml`


================================================================================
CONVERSATION #3 — GUI PySide6 complète
================================================================================

Tu es un ingénieur Python senior spécialisé en GUI desktop avec PySide6.

## Contexte

VidFetch est une application desktop de téléchargement. Le backend complet
est implémenté (conversation #2). Cette conversation implémente la GUI.

## Besoin utilisateur (à garder en tête pour l'UX)

L'utilisateur veut :
1. Chercher des vidéos (texte + filtre langue)
2. OU saisir une ou plusieurs URLs (vidéo, playlist, chaîne)
3. Choisir quoi télécharger : vidéo, audio, sous-titres, ou combinaisons
4. Choisir la qualité et le format
5. Lancer et suivre les téléchargements
6. Voir son historique, savoir ce qui a déjà été téléchargé

## Règles d'architecture GUI (non négociables)

- **MVVM strict** : Views → ViewModels → Services. Jamais de saut de couche.
- Aucun import de service/provider/downloader dans `ui/views/` ou `ui/components/`
- Aucun appel réseau ni I/O bloquant dans le Main Thread Qt
- Communication worker → UI : Signal/Slot ou `QMetaObject.invokeMethod` uniquement
- Lire RULES.md avant de commencer

## Fichiers dans le projet à lire obligatoirement

Les fichiers dans ta kb sont a plat, dans mon projet ils sont bien au bon endroit, tu as le chemin dans l'entete des fichiers

- RULES.md
- ROADMAP_v0_1_0.md

- batch_input_parser.py  
- interfaces.py
- download_service.py
- playlist_resolver.py
- entities.py
- profile_manager.py
- search_service.py
- exceptions.py
- pyproject.toml


## Ce que tu dois produire — dans cet ordre exact

### 1. ui/theme.py — Système de thème

- Palette de couleurs complète (light + dark) en constantes nommées
- QSS custom généré programmatiquement depuis la palette
  (pas de fichier .qss statique — les couleurs doivent être modifiables)
- Fonction `apply_theme(app, mode="auto")` — détecte le mode OS
- Basculement light/dark sans redémarrage
- Style inspiré d'apps modernes (pas le style Qt par défaut)
- Polices : système natif, tailles cohérentes

### 2. ui/app.py — Bootstrap

- QApplication configurée (nom, icône, organisation)
- Construction du graphe de dépendances (DI) :
  YtDlpWrapper → Providers → Services → ViewModels → Views
- Gestion des exceptions non rattrapées (sys.excepthook + QApplication.notify)
- Logging configuré (fichier rotatif dans le dossier config + console en dev)
- Détection et affichage d'erreur si yt-dlp ou FFmpeg non trouvés au démarrage

### 3. ui/views/main_window.py

- QMainWindow avec sidebar gauche (navigation entre vues)
- Navigation : Recherche | URLs | Queue | Historique | Paramètres
- QStackedWidget pour les vues
- Barre de statut : jobs actifs, vitesse totale de téléchargement, espace disque
- Raccourcis clavier : Ctrl+F (recherche), Ctrl+U (URLs), Ctrl+Q (queue)

### 4. ui/views/search_view.py

- Barre de recherche avec debounce 300ms
- Filtres : langue (combobox multi-sélection), type (vidéo/playlist/chaîne)
- Résultats en grille scrollable (QFlowLayout ou grille fixe selon perf)
- États : vide, chargement (spinner), résultats, erreur
- Sur chaque résultat : bouton "Télécharger" et bouton "Ajouter à la queue"
- Clic sur un résultat → panneau de détail latéral (titre, durée, formats dispo)

### 5. ui/views/url_input_view.py — Vue principale pour l'usage avancé

C'est la vue la plus importante pour les utilisateurs expérimentés.

- Zone de texte multi-ligne (QPlainTextEdit) : 1 URL par ligne
- Drag & drop de fichiers .txt (liste d'URLs)
- Bouton "Coller" (depuis presse-papier)
- Détection automatique du type de chaque ligne avec badge coloré :
  - Vert : URL vidéo simple valide
  - Bleu : playlist détectée
  - Violet : chaîne détectée
  - Rouge : URL invalide ou non supportée
  - Gris : en cours de détection
- Compteur : "12 URLs valides, 2 playlists, 1 chaîne, 3 invalides"
- Bouton "Résoudre les playlists" → expand async, affiche le nombre de vidéos
- Pour chaque playlist/chaîne résolue : sélection tout/partie (slider ou checkbox range)
- Options globales en bas :
  - Format : vidéo+audio / audio seul / sous-titres seuls / personnalisé
  - Qualité : profil selector (dropdown)
  - Langues sous-titres : multi-sélection
  - Dossier de sortie : avec bouton parcourir
- Bouton "Tout ajouter à la queue"
- Indicateur de doublons : "3 vidéos déjà téléchargées — ignorer / retélécharger"

### 6. ui/views/queue_view.py

- QListWidget ou QTreeWidget avec un widget personnalisé par job
- Par job : thumbnail miniature, titre (tronqué), provider badge, statut coloré,
  barre de progression, vitesse (ex: "4.2 MB/s"), ETA (ex: "~2 min"), taille totale
- Actions par job (boutons discrets) : pause/resume, cancel, ouvrir dossier
- Actions globales : "Pause tout", "Reprendre tout", "Vider les terminés"
- Drag & drop pour réordonner les jobs PENDING
- Badge de notification sur l'onglet queue quand des jobs se terminent

### 7. ui/views/history_view.py

- Tableau (QTableWidget ou QTreeWidget) avec colonnes :
  Titre | Provider | Date | Format | Qualité | Taille | Statut | Chemin
- Recherche fulltext dans les titres (filtre en temps réel)
- Filtres : provider, statut (DONE/FAILED/CANCELLED), plage de dates
- Actions par ligne : ouvrir fichier, ouvrir dossier, retélécharger, supprimer
- Bouton "Exporter CSV"
- Badge "Déjà téléchargé" visible depuis les autres vues (via HistoryRepository)

### 8. ui/views/settings_view.py

Onglets :
- **Général** : thème (auto/light/dark), langue app (FR/EN), notifications OS
- **Téléchargement** : dossier par défaut, max téléchargements simultanés,
  gestion des profils (liste éditable : ajouter, modifier, supprimer, définir par défaut)
- **Sous-titres** : langues préférées par ordre de priorité (drag & drop),
  format par défaut, intégrer dans MKV ou sidecar
- **Outils** : chemin yt-dlp (avec bouton "Vérifier version" et "Mettre à jour"),
  chemin FFmpeg (avec bouton "Vérifier"), niveau de log
- **Cookies** : importer fichier cookies (Netscape/JSON), statut actuel,
  supprimer cookies

### 9. ui/viewmodels/

Un ViewModel par vue principale. Chaque ViewModel :
- Hérite de QObject
- N'importe aucun widget PySide6
- Est testable sans QApplication (instanciable avec des mocks de service)
- Expose uniquement des Signals et des Slots publics

`search_viewmodel.py` :
- Signals : `results_changed(list)`, `loading_changed(bool)`, `error_occurred(str)`
- Slots : `on_search(query, language, type_filter)`, `on_add_to_queue(metadata, profile)`

`queue_viewmodel.py` :
- Signals : `job_updated(DownloadJob)`, `job_added(DownloadJob)`, `job_removed(str)`
- Slots : `on_pause(job_id)`, `on_resume(job_id)`, `on_cancel(job_id)`,
  `on_pause_all()`, `on_resume_all()`
- S'abonne à DownloadQueue.subscribe() et remet les updates dans le bon thread

`url_input_viewmodel.py` :
- Signals : `line_validated(int, InputType, str)`, `playlist_resolved(str, int)`,
  `duplicates_found(list[str])`, `queue_ready(list[DownloadJob])`
- Slots : `on_text_changed(text)`, `on_resolve_playlists()`, `on_add_all_to_queue(profile)`

`settings_viewmodel.py` :
- Signals : `settings_saved()`, `ytdlp_version_checked(str)`, `error(str)`
- Slots : `on_save(settings)`, `on_check_ytdlp()`, `on_import_cookies(path)`

### 10. ui/components/

`result_card.py` — ResultCard(QWidget) :
- Thumbnail (async, placeholder pendant chargement), titre, durée, provider logo,
  view count formaté (1.2M), boutons action
- Taille fixe pour le grid layout, responsive au resize de la fenêtre

`thumbnail_widget.py` — ThumbnailWidget(QLabel) :
- Chargement async depuis URL (QNetworkAccessManager)
- Cache disque dans le dossier config (max 500 MB, LRU eviction)
- Cache mémoire LRU (128 items)
- Placeholder pendant le chargement (couleur neutre + spinner)

`progress_widget.py` — ProgressWidget(QWidget) :
- QProgressBar custom avec overlay texte (% + vitesse + ETA)
- Animation fluide, couleur selon statut (bleu running, vert done, rouge failed)

`format_selector_widget.py` — FormatSelectorWidget(QWidget) :
- Dropdown des profils + sélection custom
- En mode custom : resolution selector, format vidéo, format audio
- Affiche la taille estimée du fichier (si disponible)

`subtitle_picker_widget.py` — SubtitlePickerWidget(QWidget) :
- Liste des langues disponibles avec checkboxes
- Badge "auto-généré" sur les sous-titres automatiques
- Sélection du format de sortie (SRT/VTT/ASS)
- Option "Intégrer dans MKV" ou "Sidecar"

### 11. i18n

`i18n/fr.json` et `i18n/en.json` :
- Toutes les chaînes de l'UI externalisées
- Fonction `tr(key, **kwargs) -> str` dans `ui/i18n.py`
- Aucune chaîne hardcodée dans les vues ou composants

## Format de réponse

Fichier par fichier dans l'ordre listé.
Commence par `ui/theme.py` (le reste en dépend visuellement).
Justifie brièvement les choix d'UX non évidents avant le code.


================================================================================
CONVERSATION #4 — Packaging, CI/CD, audit sécurité
================================================================================

Tu es un ingénieur DevOps Python senior.

## Contexte

VidFetch est une application desktop Python (PySide6 + yt-dlp).
Backend : conversation #2. GUI : conversation #3.
Cette conversation finalise la distribution et la sécurité.

## Ce que tu dois produire — dans cet ordre

### 1. Audit sécurité

`docs/security_audit.md` :
Passe en revue tout le code et documente :
- Chaque vecteur d'attaque possible et son mitigation
- Focus : injection subprocess, path traversal, cookies, SSRF, dépendances
- Status par point : OK / FIXED / ACCEPTABLE RISK (avec justification)
- Commande `bandit -r vidfetch/` et interprétation des résultats

### 2. pyproject.toml final

Version définitive avec :
- Hashes de dépendances (uv lock)
- Groupe prod : PySide6, aiosqlite, aiohttp, keyring, tomli/tomllib
- Groupe dev : ruff, mypy, pytest, pytest-asyncio, pytest-cov, bandit, pip-audit
- Groupe docs : sphinx, sphinx-autodoc-typehints, furo
- Config ruff : règles activées (E, W, F, I, N, UP, S, B, A) avec exclusions justifiées
- Config mypy : --strict, exclusions minimales documentées

### 3. Makefile final

Cibles : install, dev, lint, typecheck, test, test-cov, security, audit-deps,
docs, build-linux, build-windows, clean, all

### 4. CI/CD GitHub Actions

`.github/workflows/ci.yml` :
- Triggers : push main, PR vers main
- Matrix : ubuntu-latest + windows-latest, Python 3.11 + 3.12
- Jobs en séquence : lint → typecheck → test (avec coverage) → security
- Cache uv pour la vitesse
- Upload rapport coverage (Codecov)

`.github/workflows/release.yml` :
- Trigger : tag `v*.*.*`
- Build Linux AppImage (briefcase)
- Build Windows .exe (Nuitka)
- Création GitHub Release avec assets
- CHANGELOG automatique depuis conventional commits (git-cliff)

### 5. Packaging Linux — AppImage

- Section `[tool.briefcase]` dans pyproject.toml
- `build_linux.sh` : script reproductible
- Inclusion FFmpeg optionnel (avec fallback système)
- Test que l'AppImage se lance sur Ubuntu 22.04+

### 6. Packaging Windows — Nuitka

`build_windows.ps1` :
- Options : --onefile, --windows-console-mode=disable, --enable-plugin=pyside6
- Inclusion FFmpeg bundlé
- Vérification que Windows Defender ne flag pas (conseils pratiques)
- Instructions pour la signature de code (certificat auto-signé en dev)

### 7. Documentation

`docs/conf.py` : Sphinx avec thème Furo, autodoc
`docs/index.rst` : structure de la doc
`docs/user_guide.md` : installation, premier téléchargement, cas d'usage courants
`docs/architecture.md` : Clean Architecture + diagrammes ASCII simples
`docs/providers.md` : guide pour écrire un nouveau provider (template inclus)
`docs/contributing.md` : workflow PR, conventions, tests, checklist

`README.md` :
- Badges : CI, coverage, license, Python version
- Description en 3 lignes
- Installation rapide (Linux + Windows)
- Capture d'écran placeholder
- Lien vers la doc complète

### 8. CHANGELOG.md

Format : Keep a Changelog + Conventional Commits
Sections : v0.1.0 (backend) et v0.2.0 (GUI) initialisées

## Règles

- Zéro secret dans les fichiers CI (GitHub Secrets pour tout)
- Builds reproductibles (hashes des dépendances, pas de @latest)
- `bandit -r vidfetch/` → 0 issue HIGH avant release
- `pip-audit` → 0 vulnérabilité connue avant release

## Format de réponse

Commence par l'audit sécurité — c'est le livrable le plus critique.
Fichier par fichier ensuite dans l'ordre listé.
