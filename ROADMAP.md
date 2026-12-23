# ROADMAP.md — VidFetch

Versioning sémantique : `MAJOR.MINOR.PATCH`

---

## v0.1.0 — Backend (Conversation #2)

**Objectif : tout le backend tourne, testable en CLI minimale**

- [x] `pyproject.toml` + setup venv uv + Makefile
- [x] `core/` : entities, interfaces, exceptions
- [x] `security/` : PathSanitizer, URLValidator
- [x] `providers/youtube.py` : vidéo, playlist, chaîne, recherche par langue
- [ ] `providers/generic.py` : fallback toute URL yt-dlp — manque : aucun test
- [ ] `downloader/ytdlp_wrapper.py` : subprocess async, progress, cookies — manque : tests du sous-processus (couverture 21 %)
- [x] `downloader/format_selector.py` : Mobile / 720p / 1080p / Best / Audio / Custom
- [ ] `downloader/post_processor.py` : FFmpeg remux + conversion audio — manque : aucun test
- [ ] `subtitles/fetcher.py` : multilingue, auto-subs, SRT/VTT/ASS — manque : aucun test
- [ ] `subtitles/embedder.py` : MKV + sidecar — manque : aucun test
- [x] `services/batch_input_parser.py` : multi-URL, .txt, détection type
- [x] `services/playlist_resolver.py` : playlists + chaînes complètes
- [x] `services/search_service.py` : recherche avec filtre langue
- [ ] `services/download_service.py` : orchestrateur principal — manque : aucun test
- [x] `queue/download_queue.py` : pause/cancel/retry, priorités
- [x] `storage/history_repository.py` : SQLite async
- [ ] `storage/cookie_manager.py` : import Netscape/JSON, stockage chiffré — manque : aucun test
- [x] `services/profile_manager.py` : profils TOML
- [ ] `__main__.py` : CLI minimale (`python -m vidfetch <url>`) — manque : aucun test (couverture 0 %)
- [ ] Tests unitaires > 80%, zéro appel réseau réel — manque : couverture mesurée 70 %

Note : `yt-dlp` est une dépendance déclarée de `pyproject.toml`, plus un binaire copié à la main (ADR 0001).

**Critères de sortie :**

- `pytest` passe sans erreur
- Téléchargement YouTube 1080p + sous-titres FR via CLI
- Playlist complète téléchargée
- Historique SQLite + CSV fonctionnel

---

## v0.2.0 — GUI PySide6 (Conversation #3)

**Objectif : application utilisable au quotidien sans terminal**

- [x] `ui/theme.py` : light/dark, QSS centralisé
- [ ] `ui/app.py` : bootstrap, DI, gestion exceptions globales — manque : aucun test du bootstrap (couverture 23 %)
- [x] `ui/views/main_window.py` : navigation latérale, layout
- [ ] `ui/views/search_view.py` : recherche, filtres langue/type, résultats en grille — manque : test de la grille de résultats et des filtres dans la vue
- [ ] `ui/views/url_input_view.py` : multi-URL, batch, drag & drop, détection type, résolution playlist — manque : tests du glisser-déposer et de la résolution de playlist dans la vue
- [ ] `ui/views/queue_view.py` : jobs, progress, vitesse, ETA, pause/cancel — manque : test de la vitesse/ETA affichées (l'ajout d'un job et pause/reprise/annulation via le viewmodel sont prouvés)
- [ ] `ui/views/history_view.py` : filtrable, export CSV, badge doublon — manque : aucun test (couverture 47 %)
- [ ] `ui/views/settings_view.py` : profils, dossier, langue, cookies, FFmpeg — manque : tests des actions (seule la construction est prouvée)
- [ ] `ui/viewmodels/` : MVVM complet, testable sans QApplication — manque : tests de `settings_viewmodel` (queue, url_input et search sont testés sans QApplication)
- [ ] `ui/components/` : ResultCard, ThumbnailWidget (async + cache), ProgressWidget, FormatSelectorWidget, SubtitlePickerWidget — manque : test du cache et du chargement asynchrone des vignettes ; interactions de FormatSelector/SubtitlePicker
- [ ] Détection et signalement des doublons avant téléchargement — manque : aucun test du flux UI (le dépôt anti-doublon est testé dans `test_history_repository.py`)
- [x] i18n FR + EN

**Critères de sortie :**

- Lance sur Linux et Windows
- Chercher → choisir qualité/langue/format → télécharger sans terminal
- Playlists et chaînes explorables et téléchargeables en tout ou partie
- Doublons détectés et signalés

---

## v0.2.1 Export csv

**La v0.1.0 à jugé (à tort) optionnel l'export csv, donc il faut le mettre en place**

- [] `storage/history_repository.py` : export CSV
- [] user devrait pouvoir choisir ou il stocke sa DB et son csv

---

## v0.3.0 — Hardening + packaging (Conversation #4)

**Objectif : distribuable, zéro faille connue**

- [ ] `ruff check` + `mypy --strict` + `bandit` → 0 erreur HIGH
- [ ] Couverture tests > 90%
- [ ] CI/CD GitHub Actions : lint → typecheck → test → build
- [ ] Packaging Linux : AppImage (briefcase)
- [ ] Packaging Windows : .exe (Nuitka)
- [ ] Docs Sphinx : guide utilisateur + contributeur
- [ ] Audit sécurité documenté
- [ ] `CHANGELOG.md`

---

## v1.0.0 — Release publique

- README + screenshots
- `CONTRIBUTING.md` + `CODE_OF_CONDUCT.md`
- Provider Vimeo complet
- Provider Dailymotion
- Notifications système
- Tests E2E

---

## Backlog post-v1

- Twitch VODs, PeerTube, SoundCloud
- Extension navigateur
- Intégration MPV
- Transcription Whisper locale
- API REST headless
- Android (BeeWare — backend réutilisable tel quel)

---

## Dépendances clés

| Dépendance  | Usage           | Politique                                |
| ----------- | --------------- | ---------------------------------------- |
| `yt-dlp`    | Moteur DL       | Dépendance déclarée (`uv.lock`), exécutable du venv — ADR 0001 |
| `PySide6`   | GUI             | Update manuelle après test               |
| `aiosqlite` | Historique      | Patch auto Dependabot                    |
| `aiohttp`   | Réseau          | Patch auto Dependabot                    |
| `FFmpeg`    | Post-traitement | Binaire système, documenté README        |
| `ruff`      | Linting         | Toujours dernière stable                 |
| `mypy`      | Types           | Version pinnée                           |
