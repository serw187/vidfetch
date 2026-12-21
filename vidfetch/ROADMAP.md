# ROADMAP.md — VidFetch

Versioning sémantique : `MAJOR.MINOR.PATCH`

---

## v0.1.0 — Backend (Conversation #2)

**Objectif : tout le backend tourne, testable en CLI minimale**

- [x] `pyproject.toml` + setup venv uv + Makefile
- [x] `core/` : entities, interfaces, exceptions
- [x] `security/` : PathSanitizer, URLValidator
- [x] `providers/youtube.py` : vidéo, playlist, chaîne, recherche par langue
- [x] `providers/generic.py` : fallback toute URL yt-dlp
- [x] `downloader/ytdlp_wrapper.py` : subprocess async, progress, cookies
- [x] `downloader/format_selector.py` : Mobile / 720p / 1080p / Best / Audio / Custom
- [x] `downloader/post_processor.py` : FFmpeg remux + conversion audio
- [x] `subtitles/fetcher.py` : multilingue, auto-subs, SRT/VTT/ASS
- [x] `subtitles/embedder.py` : MKV + sidecar
- [x] `services/batch_input_parser.py` : multi-URL, .txt, détection type
- [x] `services/playlist_resolver.py` : playlists + chaînes complètes
- [x] `services/search_service.py` : recherche avec filtre langue
- [x] `services/download_service.py` : orchestrateur principal
- [x] `queue/download_queue.py` : pause/cancel/retry, priorités
- [x] `storage/history_repository.py` : SQLite async
- [x] `storage/cookie_manager.py` : import Netscape/JSON, stockage chiffré
- [x] `services/profile_manager.py` : profils TOML
- [x] `__main__.py` : CLI minimale (`python -m vidfetch <url>`)
- [x] Tests unitaires > 80%, zéro appel réseau réel

Note yt-dlp a été inclus dans le projet pour la portabilité via curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o yt-dlp
Il faudra maj certains trucs.

**Critères de sortie :**

- `pytest` passe sans erreur
- Téléchargement YouTube 1080p + sous-titres FR via CLI
- Playlist complète téléchargée
- Historique SQLite + CSV fonctionnel

---

## v0.2.0 — GUI PySide6 (Conversation #3)

**Objectif : application utilisable au quotidien sans terminal**

- [ ] `ui/theme.py` : light/dark, QSS centralisé
- [ ] `ui/app.py` : bootstrap, DI, gestion exceptions globales
- [ ] `ui/views/main_window.py` : navigation latérale, layout
- [ ] `ui/views/search_view.py` : recherche, filtres langue/type, résultats en grille
- [ ] `ui/views/url_input_view.py` : multi-URL, batch, drag & drop, détection type, résolution playlist
- [ ] `ui/views/queue_view.py` : jobs, progress, vitesse, ETA, pause/cancel
- [ ] `ui/views/history_view.py` : filtrable, export CSV, badge doublon
- [ ] `ui/views/settings_view.py` : profils, dossier, langue, cookies, FFmpeg
- [ ] `ui/viewmodels/` : MVVM complet, testable sans QApplication
- [ ] `ui/components/` : ResultCard, ThumbnailWidget (async + cache), ProgressWidget, FormatSelectorWidget, SubtitlePickerWidget
- [ ] Détection et signalement des doublons avant téléchargement
- [ ] i18n FR + EN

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
| `yt-dlp`    | Moteur DL       | Binaire dans le venv prévoir update auto |
| `PySide6`   | GUI             | Update manuelle après test               |
| `aiosqlite` | Historique      | Patch auto Dependabot                    |
| `aiohttp`   | Réseau          | Patch auto Dependabot                    |
| `FFmpeg`    | Post-traitement | Binaire système, documenté README        |
| `ruff`      | Linting         | Toujours dernière stable                 |
| `mypy`      | Types           | Version pinnée                           |

## Problème detectés post session 0.1.0

### resultat command make test-cov

uv run pytest tests/ --cov=vidfetch --cov-report=term-missing --cov-report=html
........................................................................ [ 48%]
........................................................................ [ 97%]
.... [100%]
=============================== warnings summary ===============================
tests/unit/test_download_queue.py: 151 warnings
tests/unit/test_history_repository.py: 21 warnings
<string>:13: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
================================ tests coverage ================================
**\*\***\_\_\_**\*\*** coverage: platform linux, python 3.14.3-final-0 **\*\***\_\_\_\_**\*\***

## Name Stmts Miss Cover Missing

vidfetch/**init**.py 1 0 100%
vidfetch/**main**.py 107 107 0% 9-190
vidfetch/core/entities.py 75 0 100%
vidfetch/core/exceptions.py 7 0 100%
vidfetch/core/interfaces.py 17 0 100%
vidfetch/downloader/ytdlp_wrapper.py 109 85 22% 45-55, 60-64, 76-79, 99-131, 156-187, 202-215, 223-229, 243-247
vidfetch/providers/youtube.py 77 3 96% 45, 66, 80
vidfetch/queue/download_queue.py 139 7 95% 161, 245-246, 276-279
vidfetch/security/path_sanitizer.py 37 1 97% 105
vidfetch/security/url_validator.py 39 3 92% 66-67, 83
vidfetch/services/batch_input_parser.py 69 1 99% 185
vidfetch/storage/history_repository.py 100 16 84% 96-97, 123-124, 135-136, 160-161, 163-164, 174-175, 185-186, 208-209

---

TOTAL 777 223 71%
Coverage HTML written to dir htmlcov
148 passed, 172 warnings in 0.37s

### resultat command make lint post 0.1.0

uv run ruff check vidfetch tests
warning: The following rules have been removed and ignoring them has no effect: - ANN101 - ANN102

F401 [*] `vidfetch.core.entities.DownloadProfile` imported but unused
--> tests/conftest.py:14:5
|
12 | from vidfetch.core.entities import (
13 | DownloadJob,
14 | DownloadProfile,
| ^^^^^^^^^^^^^^^
15 | DownloadStatus,
16 | SubtitleFormat,
|
help: Remove unused import

F401 [*] `vidfetch.core.entities.DownloadStatus` imported but unused
--> tests/conftest.py:15:5
|
13 | DownloadJob,
14 | DownloadProfile,
15 | DownloadStatus,
| ^^^^^^^^^^^^^^
16 | SubtitleFormat,
17 | SubtitleTrack,
|
help: Remove unused import

F401 [*] `vidfetch.core.entities.VideoQuality` imported but unused
--> tests/conftest.py:20:5
|
18 | VideoFormat,
19 | VideoMetadata,
20 | VideoQuality,
| ^^^^^^^^^^^^
21 | )
22 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
|
help: Remove unused import

E501 Line too long (106 > 100)
--> tests/conftest.py:94:101
|
93 | @pytest.fixture
94 | def sample_job(sample_metadata: VideoMetadata, sample_format: VideoFormat, tmp_path: Path) -> DownloadJob:
| ^^^^^^
95 | return DownloadJob(
96 | metadata=sample_metadata,
|

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> tests/unit/test_batch_input_parser.py:5:21
|
3 | from **future** import annotations
4 |
5 | from pathlib import Path
| ^^^^
6 |
7 | import pytest
|
help: Move into type-checking block

F401 [*] `vidfetch.services.batch_input_parser.ParsedInput` imported but unused
--> tests/unit/test_batch_input_parser.py:9:79
|
7 | import pytest
8 |
9 | from vidfetch.services.batch_input_parser import BatchInputParser, InputType, ParsedInput
| ^^^^^^^^^^^
|
help: Remove unused import: `vidfetch.services.batch_input_parser.ParsedInput`

I001 [*] Import block is un-sorted or un-formatted
--> tests/unit/test_download_queue.py:3:1
|
1 | # tests/unit/test_download_queue.py
2 | """Tests for DownloadQueue — enqueue, pause, cancel, retry, thread-safety."""
3 | / from **future** import annotations
4 | |
5 | | import threading
6 | | import time
7 | | from pathlib import Path
8 | | from unittest.mock import MagicMock
9 | |
10 | | import pytest
11 | |
12 | | from vidfetch.core.entities import DownloadJob, DownloadStatus, VideoFormat, VideoMetadata
13 | | from vidfetch.queue.download_queue import DownloadQueue, Priority
| |**************\*\*\*\***************\_**************\*\*\*\***************^
|
help: Organize imports

F401 [*] `time` imported but unused
--> tests/unit/test_download_queue.py:6:8
|
5 | import threading
6 | import time
| ^^^^
7 | from pathlib import Path
8 | from unittest.mock import MagicMock
|
help: Remove unused import: `time`

E501 Line too long (106 > 100)
--> tests/unit/test_download_queue.py:33:101
|
33 | def \_make_job(url: str = "https://youtube.com/watch?v=test", tmp_path: Path | None = None) -> DownloadJob:
| ^^^^^^
34 | fmt = VideoFormat(
35 | format_id="22", ext="mp4", resolution="720p",
|

S108 Probable insecure usage of temporary file or directory: "/tmp"
--> tests/unit/test_download_queue.py:41:37
|
39 | metadata=\_make_metadata(url),
40 | chosen_format=fmt,
41 | output_dir=tmp_path or Path("/tmp"),
| ^^^^^^
42 | )
|

I001 [*] Import block is un-sorted or un-formatted
--> tests/unit/test_history_repository.py:3:1
|
1 | # tests/unit/test_history_repository.py
2 | """Tests for HistoryRepository — CRUD, anti-duplicate, CSV export, search."""
3 | / from **future** import annotations
4 | |
5 | | from datetime import date, datetime
6 | | from pathlib import Path
7 | |
8 | | import pytest
9 | |
10 | | from vidfetch.core.entities import (
11 | | DownloadJob,
12 | | DownloadStatus,
13 | | VideoFormat,
14 | | VideoMetadata,
15 | | )
16 | | from vidfetch.storage.history_repository import HistoryRepository
| |**************\*\*\*\***************\_**************\*\*\*\***************^
|
help: Organize imports

F401 [*] `datetime.date` imported but unused
--> tests/unit/test_history_repository.py:5:22
|
3 | from **future** import annotations
4 |
5 | from datetime import date, datetime
| ^^^^
6 | from pathlib import Path
|
help: Remove unused import

F401 [*] `datetime.datetime` imported but unused
--> tests/unit/test_history_repository.py:5:28
|
3 | from **future** import annotations
4 |
5 | from datetime import date, datetime
| ^^^^^^^^
6 | from pathlib import Path
|
help: Remove unused import

S108 Probable insecure usage of temporary file or directory: "/tmp"
--> tests/unit/test_history_repository.py:42:37
|
40 | metadata=meta,
41 | chosen_format=fmt,
42 | output_dir=tmp_path or Path("/tmp"),
| ^^^^^^
43 | status=status,
44 | )
|

E501 Line too long (102 > 100)
--> tests/unit/test_history_repository.py:126:101
|
124 | class TestDelete:
125 | @pytest.mark.asyncio
126 | async def test_delete_removes_job(self, migrated_repo: HistoryRepository, tmp_path: Path) -> None:
| ^^
127 | job = \_make_job(tmp_path=tmp_path)
128 | await migrated_repo.add(job)
|

E501 Line too long (105 > 100)
--> tests/unit/test_history_repository.py:149:101
|
147 | ) -> None:
148 | for i in range(3):
149 | await migrated_repo.add(\_make_job(url=f"https://youtube.com/watch?v={i}", tmp_path=tmp_path))
| ^^^^^
150 | results = await migrated_repo.search()
151 | assert len(results) == 3
|

I001 [*] Import block is un-sorted or un-formatted
--> tests/unit/test_path_sanitizer.py:3:1
|
1 | # tests/unit/test_path_sanitizer.py
2 | """Tests for PathSanitizer — path traversal, reserved names, unicode."""
3 | / from **future** import annotations
4 | |
5 | | import pytest
6 | |
7 | | from vidfetch.core.exceptions import SecurityError
8 | | from vidfetch.security.path_sanitizer import PathSanitizer
| |************\*\*\*\*************\_\_************\*\*\*\*************^
|
help: Organize imports

S108 Probable insecure usage of temporary file or directory: "/tmp"
--> tests/unit/test_path_sanitizer.py:62:54
|
60 | def setup_method(self) -> None:
61 | from pathlib import Path
62 | self.sanitizer = PathSanitizer(base_dir=Path("/tmp"))
| ^^^^^^
63 |
64 | def test_clean_filename_unchanged(self) -> None:
|

F401 [*] `dataclasses.asdict` imported but unused
--> vidfetch/config/settings.py:13:25
|
11 | import os
12 | import sys
13 | from dataclasses import asdict, dataclass, field
| ^^^^^^
14 | from pathlib import Path
|
help: Remove unused import: `dataclasses.asdict`

UP037 [*] Remove quotes from type annotation
--> vidfetch/config/settings.py:73:22
|
72 | @classmethod
73 | def load(cls) -> "Settings":
| ^^^^^^^^^^
74 | """Load settings from TOML, falling back to defaults on first run.
|
help: Remove quotes

I001 [*] Import block is un-sorted or un-formatted
--> vidfetch/core/entities.py:3:1
|
1 | # vidfetch/core/entities.py
2 | """Immutable domain entities — zero external dependencies."""
3 | / from **future** import annotations
4 | |
5 | | import uuid
6 | | from dataclasses import dataclass, field
7 | | from datetime import datetime
8 | | from enum import Enum
9 | | from pathlib import Path
10 | | from typing import Optional
| |****\*\*\*\*****\_\_\_****\*\*\*\*****^
|
help: Organize imports

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> vidfetch/core/entities.py:9:21
|
7 | from datetime import datetime
8 | from enum import Enum
9 | from pathlib import Path
| ^^^^
10 | from typing import Optional
|
help: Move into type-checking block

UP042 Class DownloadStatus inherits from both `str` and `enum.Enum`
--> vidfetch/core/entities.py:18:7
|
18 | class DownloadStatus(str, Enum):
| ^^^^^^^^^^^^^^
19 | """Lifecycle states for a DownloadJob."""
|
help: Inherit from `enum.StrEnum`

UP042 Class SubtitleFormat inherits from both `str` and `enum.Enum`
--> vidfetch/core/entities.py:29:7
|
29 | class SubtitleFormat(str, Enum):
| ^^^^^^^^^^^^^^
30 | """Subtitle file formats supported by the application."""
|
help: Inherit from `enum.StrEnum`

UP042 Class VideoQuality inherits from both `str` and `enum.Enum`
--> vidfetch/core/entities.py:37:7
|
37 | class VideoQuality(str, Enum):
| ^^^^^^^^^^^^
38 | """Named quality presets for video downloads."""
|
help: Inherit from `enum.StrEnum`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:69:22
|
67 | ext: str
68 | resolution: str
69 | filesize_approx: Optional[int]
| ^^^^^^^^^^^^^
70 | vcodec: str
71 | acodec: str
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:113:18
|
111 | url: str
112 | title: str
113 | description: Optional[str]
| ^^^^^^^^^^^^^
114 | duration_seconds: Optional[int]
115 | thumbnail_url: Optional[str]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:114:23
|
112 | title: str
113 | description: Optional[str]
114 | duration_seconds: Optional[int]
| ^^^^^^^^^^^^^
115 | thumbnail_url: Optional[str]
116 | uploader: Optional[str]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:115:20
|
113 | description: Optional[str]
114 | duration_seconds: Optional[int]
115 | thumbnail_url: Optional[str]
| ^^^^^^^^^^^^^
116 | uploader: Optional[str]
117 | upload_date: Optional[str]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:116:15
|
114 | duration_seconds: Optional[int]
115 | thumbnail_url: Optional[str]
116 | uploader: Optional[str]
| ^^^^^^^^^^^^^
117 | upload_date: Optional[str]
118 | view_count: Optional[int]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:117:18
|
115 | thumbnail_url: Optional[str]
116 | uploader: Optional[str]
117 | upload_date: Optional[str]
| ^^^^^^^^^^^^^
118 | view_count: Optional[int]
119 | formats: tuple[VideoFormat, ...]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:118:17
|
116 | uploader: Optional[str]
117 | upload_date: Optional[str]
118 | view_count: Optional[int]
| ^^^^^^^^^^^^^
119 | formats: tuple[VideoFormat, ...]
120 | subtitles: tuple[SubtitleTrack, ...]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:123:21
|
121 | provider_id: str
122 | is_playlist: bool = False
123 | playlist_count: Optional[int] = None
| ^^^^^^^^^^^^^
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:141:19
|
139 | name: str
140 | video_quality: VideoQuality
141 | audio_format: Optional[str] = None
| ^^^^^^^^^^^^^
142 | embed_subtitles: bool = False
143 | subtitle_languages: tuple[str, ...] = ()
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:176:16
|
174 | status: DownloadStatus = DownloadStatus.PENDING
175 | progress_pct: float = 0.0
176 | speed_bps: Optional[float] = None
| ^^^^^^^^^^^^^^^
177 | eta_seconds: Optional[int] = None
178 | error_message: Optional[str] = None
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:177:18
|
175 | progress_pct: float = 0.0
176 | speed_bps: Optional[float] = None
177 | eta_seconds: Optional[int] = None
| ^^^^^^^^^^^^^
178 | error_message: Optional[str] = None
179 | job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/entities.py:178:20
|
176 | speed_bps: Optional[float] = None
177 | eta_seconds: Optional[int] = None
178 | error_message: Optional[str] = None
| ^^^^^^^^^^^^^
179 | job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
180 | created_at: datetime = field(default_factory=datetime.utcnow)
|
help: Convert to `X | None`

UP035 [*] Import from `collections.abc` instead: `Callable`
--> vidfetch/core/interfaces.py:6:1
|
5 | from abc import ABC, abstractmethod
6 | from typing import Callable, Optional
| ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
7 |
8 | from vidfetch.core.entities import DownloadJob, VideoMetadata
|
help: Import from `collections.abc`

TC001 Move application import `vidfetch.core.entities.DownloadJob` into a type-checking block
--> vidfetch/core/interfaces.py:8:36
|
6 | from typing import Callable, Optional
7 |
8 | from vidfetch.core.entities import DownloadJob, VideoMetadata
| ^^^^^^^^^^^
|
help: Move into type-checking block

TC001 Move application import `vidfetch.core.entities.VideoMetadata` into a type-checking block
--> vidfetch/core/interfaces.py:8:49
|
6 | from typing import Callable, Optional
7 |
8 | from vidfetch.core.entities import DownloadJob, VideoMetadata
| ^^^^^^^^^^^^^
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/core/interfaces.py:51:19
|
49 | query: str,
50 | max_results: int = 10,
51 | language: Optional[str] = None,
| ^^^^^^^^^^^^^
52 | ) -> list[VideoMetadata]:
53 | """Search for videos by text query.
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/downloader/format*selector.py:56:27
|
54 | formats: tuple[VideoFormat, ...],
55 | profile: VideoQuality,
56 | custom_format_id: Optional[str] = None,
| ^^^^^^^^^^^^^
57 | ) -> VideoFormat:
58 | """Choose the best format matching \_profile*.
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/downloader/format_selector.py:95:20
|
93 | self,
94 | formats: tuple[VideoFormat, ...],
95 | format_id: Optional[str],
| ^^^^^^^^^^^^^
96 | ) -> VideoFormat:
97 | if not format_id:
|
help: Convert to `X | None`

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> vidfetch/downloader/post_processor.py:11:21
|
9 | import logging
10 | from asyncio.subprocess import PIPE
11 | from pathlib import Path
| ^^^^
12 |
13 | from vidfetch.core.entities import SubtitleTrack
|
help: Move into type-checking block

TC001 Move application import `vidfetch.core.entities.SubtitleTrack` into a type-checking block
--> vidfetch/downloader/post_processor.py:13:36
|
11 | from pathlib import Path
12 |
13 | from vidfetch.core.entities import SubtitleTrack
| ^^^^^^^^^^^^^
14 | from vidfetch.core.exceptions import DownloaderError
|
help: Move into type-checking block

UP035 [*] Import from `collections.abc` instead: `Callable`
--> vidfetch/downloader/ytdlp_wrapper.py:17:1
|
15 | from asyncio.subprocess import PIPE
16 | from pathlib import Path
17 | from typing import Callable, Optional
| ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
18 |
19 | from vidfetch.core.entities import DownloadJob, DownloadStatus
|
help: Import from `collections.abc`

TC001 Move application import `vidfetch.core.entities.DownloadJob` into a type-checking block
--> vidfetch/downloader/ytdlp_wrapper.py:19:36
|
17 | from typing import Callable, Optional
18 |
19 | from vidfetch.core.entities import DownloadJob, DownloadStatus
| ^^^^^^^^^^^
20 | from vidfetch.core.exceptions import DownloaderError
|
help: Move into type-checking block

F401 [*] `vidfetch.core.entities.DownloadStatus` imported but unused
--> vidfetch/downloader/ytdlp_wrapper.py:19:49
|
17 | from typing import Callable, Optional
18 |
19 | from vidfetch.core.entities import DownloadJob, DownloadStatus
| ^^^^^^^^^^^^^^
20 | from vidfetch.core.exceptions import DownloaderError
|
help: Remove unused import: `vidfetch.core.entities.DownloadStatus`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/downloader/ytdlp_wrapper.py:43:33
|
43 | def \_parse_eta(eta_str: str) -> Optional[int]:
| ^^^^^^^^^^^^^
44 | """Convert yt-dlp ETA string (`HH:MM:SS` or `MM:SS`) to seconds."""
45 | parts = eta_str.split(":")
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/downloader/ytdlp_wrapper.py:58:44
|
58 | def \_parse_speed(speed: str, unit: str) -> Optional[float]:
| ^^^^^^^^^^^^^^^
59 | """Convert yt-dlp speed value + unit to bytes/second."""
60 | try:
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/downloader/ytdlp*wrapper.py:138:22
|
136 | on_progress: Callable[[DownloadJob], None],
137 | output_path: Path,
138 | cookie_file: Optional[Path] = None,
| ^^^^^^^^^^^^^^
139 | ) -> None:
140 | """Download the video described by \_job* to _output_path_.
|
help: Convert to `X | None`

TC001 Move application import `vidfetch.core.entities.VideoMetadata` into a type-checking block
--> vidfetch/providers/generic.py:8:36
|
6 | from typing import Optional
7 |
8 | from vidfetch.core.entities import VideoMetadata
| ^^^^^^^^^^^^^
9 | from vidfetch.core.exceptions import ProviderError
10 | from vidfetch.core.interfaces import AbstractProvider
|
help: Move into type-checking block

TC001 Move application import `vidfetch.downloader.ytdlp_wrapper.YtDlpWrapper` into a type-checking block
--> vidfetch/providers/generic.py:11:47
|
9 | from vidfetch.core.exceptions import ProviderError
10 | from vidfetch.core.interfaces import AbstractProvider
11 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
| ^^^^^^^^^^^^
12 | from vidfetch.providers.youtube import \_info_to_metadata # reuse mapper
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/providers/generic.py:60:19
|
58 | query: str, # noqa: ARG002
59 | max_results: int = 10, # noqa: ARG002
60 | language: Optional[str] = None, # noqa: ARG002
| ^^^^^^^^^^^^^
61 | ) -> list[VideoMetadata]:
62 | """Text search is not supported by the generic provider.
|
help: Convert to `X | None`

TC001 Move application import `vidfetch.core.interfaces.AbstractProvider` into a type-checking block
--> vidfetch/providers/registry.py:8:38
|
7 | from vidfetch.core.exceptions import ProviderError
8 | from vidfetch.core.interfaces import AbstractProvider
| ^^^^^^^^^^^^^^^^
9 |
10 | logger = logging.getLogger(**name**)
|
help: Move into type-checking block

TC001 Move application import `vidfetch.downloader.ytdlp_wrapper.YtDlpWrapper` into a type-checking block
--> vidfetch/providers/youtube.py:17:47
|
15 | from vidfetch.core.exceptions import ProviderError
16 | from vidfetch.core.interfaces import AbstractProvider
17 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
| ^^^^^^^^^^^^
18 |
19 | logger = logging.getLogger(**name**)
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/providers/youtube.py:172:19
|
170 | query: str,
171 | max_results: int = 10,
172 | language: Optional[str] = None,
| ^^^^^^^^^^^^^
173 | ) -> list[VideoMetadata]:
174 | """Search YouTube using yt-dlp's `ytsearch` pseudo-URL.
|
help: Convert to `X | None`

F401 [*] `pathlib.Path` imported but unused
--> vidfetch/queue/download_queue.py:10:21
|
8 | from collections.abc import Callable
9 | from enum import IntEnum
10 | from pathlib import Path
| ^^^^
11 | from typing import Optional
|
help: Remove unused import: `pathlib.Path`

F401 [*] `vidfetch.core.exceptions.DownloaderError` imported but unused
--> vidfetch/queue/download_queue.py:14:38
|
13 | from vidfetch.core.entities import DownloadJob, DownloadStatus
14 | from vidfetch.core.exceptions import DownloaderError
| ^^^^^^^^^^^^^^^
15 |
16 | logger = logging.getLogger(**name**)
|
help: Remove unused import: `vidfetch.core.exceptions.DownloaderError`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/queue/download_queue.py:194:29
|
192 | self.\_notify(entry.job)
193 |
194 | def next_ready(self) -> Optional[DownloadJob]:
| ^^^^^^^^^^^^^^^^^^^^^
195 | """Return the highest-priority PENDING job that is ready to run.
|
help: Convert to `X | None`

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> vidfetch/services/batch_input_parser.py:14:21
|
12 | from dataclasses import dataclass
13 | from enum import Enum
14 | from pathlib import Path
| ^^^^
15 | from typing import Optional
|
help: Move into type-checking block

UP042 Class InputType inherits from both `str` and `enum.Enum`
--> vidfetch/services/batch_input_parser.py:33:7
|
33 | class InputType(str, Enum):
| ^^^^^^^^^
34 | """Classification for a single parsed input entry."""
|
help: Inherit from `enum.StrEnum`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/batch_input_parser.py:55:21
|
54 | raw: str
55 | normalized_url: Optional[str]
| ^^^^^^^^^^^^^
56 | input_type: InputType
57 | provider_id: Optional[str]
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/batch_input_parser.py:57:18
|
55 | normalized_url: Optional[str]
56 | input_type: InputType
57 | provider_id: Optional[str]
| ^^^^^^^^^^^^^
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/batch_input_parser.py:67:35
|
65 | """
66 |
67 | def **init**(self, validator: Optional[URLValidator] = None) -> None:
| ^^^^^^^^^^^^^^^^^^^^^^
68 | self.\_validator = validator or URLValidator()
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/batch_input_parser.py:165:58
|
163 | )
164 |
165 | def \_detect_type(self, url: str) -> tuple[InputType, Optional[str]]:
| ^^^^^^^^^^^^^
166 | """Detect the semantic type and provider of a validated URL.
|
help: Convert to `X | None`

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> vidfetch/services/download_service.py:6:21
|
5 | import logging
6 | from pathlib import Path
| ^^^^
7 | from typing import Callable, Optional
|
help: Move into type-checking block

UP035 [*] Import from `collections.abc` instead: `Callable`
--> vidfetch/services/download_service.py:7:1
|
5 | import logging
6 | from pathlib import Path
7 | from typing import Callable, Optional
| ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
8 |
9 | from vidfetch.core.entities import DownloadJob, DownloadStatus
|
help: Import from `collections.abc`

TC001 Move application import `vidfetch.downloader.format_selector.FormatSelector` into a type-checking block
--> vidfetch/services/download_service.py:11:49
|
9 | from vidfetch.core.entities import DownloadJob, DownloadStatus
10 | from vidfetch.core.exceptions import DownloaderError, StorageError
11 | from vidfetch.downloader.format_selector import FormatSelector
| ^^^^^^^^^^^^^^
12 | from vidfetch.downloader.post_processor import PostProcessor
13 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
|
help: Move into type-checking block

TC001 Move application import `vidfetch.downloader.post_processor.PostProcessor` into a type-checking block
--> vidfetch/services/download_service.py:12:48
|
10 | from vidfetch.core.exceptions import DownloaderError, StorageError
11 | from vidfetch.downloader.format_selector import FormatSelector
12 | from vidfetch.downloader.post_processor import PostProcessor
| ^^^^^^^^^^^^^
13 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
14 | from vidfetch.subtitles.embedder import SubtitleEmbedder
|
help: Move into type-checking block

TC001 Move application import `vidfetch.downloader.ytdlp_wrapper.YtDlpWrapper` into a type-checking block
--> vidfetch/services/download_service.py:13:47
|
11 | from vidfetch.downloader.format_selector import FormatSelector
12 | from vidfetch.downloader.post_processor import PostProcessor
13 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
| ^^^^^^^^^^^^
14 | from vidfetch.subtitles.embedder import SubtitleEmbedder
15 | from vidfetch.subtitles.fetcher import SubtitleFetcher
|
help: Move into type-checking block

TC001 Move application import `vidfetch.subtitles.embedder.SubtitleEmbedder` into a type-checking block
--> vidfetch/services/download_service.py:14:41
|
12 | from vidfetch.downloader.post_processor import PostProcessor
13 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
14 | from vidfetch.subtitles.embedder import SubtitleEmbedder
| ^^^^^^^^^^^^^^^^
15 | from vidfetch.subtitles.fetcher import SubtitleFetcher
|
help: Move into type-checking block

TC001 Move application import `vidfetch.subtitles.fetcher.SubtitleFetcher` into a type-checking block
--> vidfetch/services/download_service.py:15:40
|
13 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper
14 | from vidfetch.subtitles.embedder import SubtitleEmbedder
15 | from vidfetch.subtitles.fetcher import SubtitleFetcher
| ^^^^^^^^^^^^^^^
16 |
17 | logger = logging.getLogger(**name**)
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/download_service.py:39:29
|
37 | subtitle_embedder: SubtitleEmbedder,
38 | post_processor: PostProcessor,
39 | history_repository: Optional[object] = None,
| ^^^^^^^^^^^^^^^^
40 | ) -> None:
41 | self.\_wrapper = wrapper
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/download*service.py:54:22
|
52 | on_error: Callable[[DownloadJob, Exception], None],
53 | on_complete: Callable[[DownloadJob], None],
54 | cookie_file: Optional[Path] = None,
| ^^^^^^^^^^^^^^
55 | ) -> None:
56 | """Run the full download pipeline for \_job*.
|
help: Convert to `X | None`

TC001 Move application import `vidfetch.core.entities.VideoMetadata` into a type-checking block
--> vidfetch/services/playlist_resolver.py:8:36
|
6 | from typing import Optional
7 |
8 | from vidfetch.core.entities import VideoMetadata
| ^^^^^^^^^^^^^
9 | from vidfetch.core.exceptions import ProviderError
10 | from vidfetch.providers.registry import ProviderRegistry
|
help: Move into type-checking block

TC001 Move application import `vidfetch.providers.registry.ProviderRegistry` into a type-checking block
--> vidfetch/services/playlist_resolver.py:10:41
|
8 | from vidfetch.core.entities import VideoMetadata
9 | from vidfetch.core.exceptions import ProviderError
10 | from vidfetch.providers.registry import ProviderRegistry
| ^^^^^^^^^^^^^^^^
11 |
12 | logger = logging.getLogger(**name**)
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/playlist_resolver.py:26:20
|
24 | self,
25 | registry: ProviderRegistry,
26 | max_items: Optional[int] = None,
| ^^^^^^^^^^^^^
27 | ) -> None:
28 | self.\_registry = registry
|
help: Convert to `X | None`

TC001 Move application import `vidfetch.downloader.ytdlp_wrapper.YtDlpWrapper` into a type-checking block
--> vidfetch/services/playlist_resolver.py:101:55
|
100 | # Re-extract with flat-playlist to get individual video URLs
101 | from vidfetch.downloader.ytdlp_wrapper import YtDlpWrapper # noqa: PLC0415
| ^^^^^^^^^^^^
102 |
103 | # Access the wrapper through the provider; both YouTube and Generic
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/playlist_resolver.py:105:18
|
103 | # Access the wrapper through the provider; both YouTube and Generic
104 | # expose it as `_wrapper`.
105 | wrapper: Optional[YtDlpWrapper] = getattr(provider, "\_wrapper", None)
| ^^^^^^^^^^^^^^^^^^^^^^
106 | if wrapper is None:
107 | logger.warning("Provider '%s' has no \_wrapper; cannot expand playlist.", provider)
|
help: Convert to `X | None`

E501 Line too long (101 > 100)
--> vidfetch/services/playlist_resolver.py:121:101
|
119 | for entry in entries_raw:
120 | if entry:
121 | results.append(\_info_to_metadata(entry, getattr(provider, "provider_id", "generic")))
| ^
122 | return results
|

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> vidfetch/services/profile_manager.py:6:21
|
5 | import logging
6 | from pathlib import Path
| ^^^^
7 | from typing import Optional
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/profile*manager.py:74:33
|
72 | return list(self.\_profiles.values())
73 |
74 | def get(self, name: str) -> Optional[DownloadProfile]:
| ^^^^^^^^^^^^^^^^^^^^^^^^^
75 | """Return the profile named \_name*, or `None` if not found.
|
help: Convert to `X | None`

TC001 Move application import `vidfetch.core.entities.VideoMetadata` into a type-checking block
--> vidfetch/services/search_service.py:9:36
|
7 | from typing import Optional
8 |
9 | from vidfetch.core.entities import VideoMetadata
| ^^^^^^^^^^^^^
10 | from vidfetch.core.exceptions import ProviderError
11 | from vidfetch.providers.registry import ProviderRegistry
|
help: Move into type-checking block

TC001 Move application import `vidfetch.providers.registry.ProviderRegistry` into a type-checking block
--> vidfetch/services/search_service.py:11:41
|
9 | from vidfetch.core.entities import VideoMetadata
10 | from vidfetch.core.exceptions import ProviderError
11 | from vidfetch.providers.registry import ProviderRegistry
| ^^^^^^^^^^^^^^^^
12 |
13 | logger = logging.getLogger(**name**)
|
help: Move into type-checking block

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/search_service.py:46:43
|
44 | self.\_youtube_provider_id = youtube_provider_id
45 | # Ordered dict used as LRU store: key -> \_CacheEntry
46 | self.\_cache: dict[tuple[str, int, Optional[str]], \_CacheEntry] = {}
| ^^^^^^^^^^^^^
47 |
48 | async def search(
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/search_service.py:52:19
|
50 | query: str,
51 | max_results: int = 10,
52 | language: Optional[str] = None,
| ^^^^^^^^^^^^^
53 | ) -> list[VideoMetadata]:
54 | """Search for videos, with LRU + TTL caching.
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/search_service.py:104:36
|
103 | def \_get_cached(
104 | self, key: tuple[str, int, Optional[str]]
| ^^^^^^^^^^^^^
105 | ) -> Optional[list[VideoMetadata]]:
106 | entry = self.\_cache.get(key)
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/search_service.py:105:10
|
103 | def \_get_cached(
104 | self, key: tuple[str, int, Optional[str]]
105 | ) -> Optional[list[VideoMetadata]]:
| ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
106 | entry = self.\_cache.get(key)
107 | if entry is None:
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/services/search_service.py:119:30
|
117 | def \_put_cached(
118 | self,
119 | key: tuple[str, int, Optional[str]],
| ^^^^^^^^^^^^^
120 | value: list[VideoMetadata],
121 | ) -> None:
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/cookie_manager.py:45:38
|
43 | """
44 |
45 | def **init**(self, storage_path: Optional[Path] = None) -> None:
| ^^^^^^^^^^^^^^
46 | """Initialise the manager.
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/cookie_manager.py:53:23
|
51 | """
52 | self.\_storage_path = storage_path or self.\_default_storage_path()
53 | self.\_fernet: Optional[Fernet] = None
| ^^^^^^^^^^^^^^^^
54 |
55 | # ------------------------------------------------------------------
|
help: Convert to `X | None`

UP035 [*] Import from `collections.abc` instead: `AsyncIterator`
--> vidfetch/storage/history_repository.py:14:1
|
12 | from datetime import date, datetime
13 | from pathlib import Path
14 | from typing import AsyncIterator, Optional
| ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
15 |
16 | import aiosqlite
|
help: Import from `collections.abc`

SIM117 [*] Use a single `with` statement with multiple contexts instead of nested `with` statements
--> vidfetch/storage/history*repository.py:129:13
|
127 | """Return True if a DONE record exists for \_url*."""
128 | try:
129 | / async with self.\_conn() as conn:
130 | | async with conn.execute(
131 | | "SELECT 1 FROM download_history WHERE url=? AND status=?",
132 | | (url, DownloadStatus.DONE.value),
133 | | ) as cur:
| |****\*\*\*\*****\_****\*\*\*\*****^
134 | return await cur.fetchone() is not None
135 | except aiosqlite.Error as exc:
|
help: Combine `with` statements

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/history_repository.py:140:16
|
138 | async def search(
139 | self,
140 | query: Optional[str] = None,
| ^^^^^^^^^^^^^
141 | provider: Optional[str] = None,
142 | status: Optional[DownloadStatus] = None,
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/history_repository.py:141:19
|
139 | self,
140 | query: Optional[str] = None,
141 | provider: Optional[str] = None,
| ^^^^^^^^^^^^^
142 | status: Optional[DownloadStatus] = None,
143 | date_from: Optional[date] = None,
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/history_repository.py:142:17
|
140 | query: Optional[str] = None,
141 | provider: Optional[str] = None,
142 | status: Optional[DownloadStatus] = None,
| ^^^^^^^^^^^^^^^^^^^^^^^^
143 | date_from: Optional[date] = None,
144 | date_to: Optional[date] = None,
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/history_repository.py:143:20
|
141 | provider: Optional[str] = None,
142 | status: Optional[DownloadStatus] = None,
143 | date_from: Optional[date] = None,
| ^^^^^^^^^^^^^^
144 | date_to: Optional[date] = None,
145 | ) -> list[DownloadJob]:
|
help: Convert to `X | None`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/storage/history_repository.py:144:18
|
142 | status: Optional[DownloadStatus] = None,
143 | date_from: Optional[date] = None,
144 | date_to: Optional[date] = None,
| ^^^^^^^^^^^^^^
145 | ) -> list[DownloadJob]:
146 | """Query the history with optional filters."""
|
help: Convert to `X | None`

S608 Possible SQL injection vector through string-based query construction
--> vidfetch/storage/history_repository.py:167:15
|
166 | where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
167 | sql = f"SELECT \* FROM download_history {where} ORDER BY created_at DESC"
| ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
168 |
169 | try:
|

SIM117 [*] Use a single `with` statement with multiple contexts instead of nested `with` statements
--> vidfetch/storage/history_repository.py:170:13
|
169 | try:
170 | / async with self.\_conn() as conn:
171 | | async with conn.execute(sql, params) as cur:
| |************\*\*\*\*************\_\_\_\_************\*\*\*\*************^
172 | rows = await cur.fetchall()
173 | return [self._row_to_job(r) for r in rows]
|
help: Combine `with` statements

TC003 Move standard library import `pathlib.Path` into a type-checking block
--> vidfetch/subtitles/embedder.py:8:21
|
6 | import logging
7 | from asyncio.subprocess import PIPE
8 | from pathlib import Path
| ^^^^
9 |
10 | from vidfetch.core.entities import SubtitleTrack
|
help: Move into type-checking block

TC001 Move application import `vidfetch.core.entities.SubtitleTrack` into a type-checking block
--> vidfetch/subtitles/embedder.py:10:36
|
8 | from pathlib import Path
9 |
10 | from vidfetch.core.entities import SubtitleTrack
| ^^^^^^^^^^^^^
11 | from vidfetch.core.exceptions import SubtitleError
|
help: Move into type-checking block

F401 [*] `vidfetch.core.exceptions.SubtitleError` imported but unused
--> vidfetch/subtitles/fetcher.py:15:38
|
14 | from vidfetch.core.entities import SubtitleFormat, SubtitleTrack, VideoMetadata
15 | from vidfetch.core.exceptions import SubtitleError
| ^^^^^^^^^^^^^
16 |
17 | logger = logging.getLogger(**name**)
|
help: Remove unused import: `vidfetch.core.exceptions.SubtitleError`

UP045 [*] Use `X | None` for type annotations
--> vidfetch/subtitles/fetcher.py:92:10
|
90 | metadata: VideoMetadata,
91 | track: SubtitleTrack,
92 | ) -> Optional[bytes]:
| ^^^^^^^^^^^^^^^
93 | """Fetch one subtitle track from the provider URL embedded in metadata.
|
help: Convert to `X | None`

Found 105 errors.
[*] 66 fixable with the `--fix` option (30 hidden fixes can be enabled with the `--unsafe-fixes` option).
make: \*\*\* [Makefile:8 : lint] Erreur 1

### resultat commande make typecheck post 0.1.0

uv run mypy --strict vidfetch/
vidfetch/services/profile_manager.py:17: error: Cannot find implementation or library stub for module named "tomli" [import-not-found]
vidfetch/services/profile_manager.py:17: note: Error code "import-not-found" not covered by "type: ignore" comment
vidfetch/services/profile_manager.py:192: error: Missing type parameters for generic type "dict" [type-arg]
vidfetch/config/settings.py:23: error: Cannot find implementation or library stub for module named "tomli" [import-not-found]
vidfetch/config/settings.py:23: note: Error code "import-not-found" not covered by "type: ignore" comment
vidfetch/config/settings.py:23: note: See https://mypy.readthedocs.io/en/stable/running_mypy.html#missing-imports
vidfetch/subtitles/fetcher.py:69: error: Incompatible types in assignment (expression has type "SubtitleTrack | None", variable has type "SubtitleTrack") [assignment]
vidfetch/services/download_service.py:78: error: Unused "type: ignore" comment [unused-ignore]
vidfetch/services/download_service.py:78: error: "object" has no attribute "exists" [attr-defined]
vidfetch/services/download_service.py:78: note: Error code "attr-defined" not covered by "type: ignore" comment
vidfetch/services/download_service.py:120: error: Unused "type: ignore" comment [unused-ignore]
vidfetch/services/download_service.py:120: error: "object" has no attribute "add" [attr-defined]
vidfetch/services/download_service.py:120: note: Error code "attr-defined" not covered by "type: ignore" comment
vidfetch/**main**.py:179: error: Unused "type: ignore" comment, use narrower [import-untyped] instead of [import] code [unused-ignore]
Found 9 errors in 5 files (checked 24 source files)
make: \*\*\* [Makefile:12 : typecheck] Erreur 1
