# ADR 0001 — yt-dlp est une dépendance déclarée, pas un binaire du dépôt

- Date : 2026-12-21
- Statut : accepté

## Contexte

La v0.1.0 prévoyait de télécharger l'exécutable `yt-dlp` à la main (`curl … -o yt-dlp`) pour le
garder à côté du code. Un binaire dans le dépôt n'est ni versionné par `uv.lock`, ni mis à jour
par Dependabot, ni identique entre Linux et Windows.

## Décision

- `yt-dlp` figure dans `[project].dependencies` de `pyproject.toml` ; `uv sync` installe son
  exécutable dans le venv (`bin/yt-dlp` ou `Scripts/yt-dlp.exe`).
- `vidfetch.config.settings._default_ytdlp_binary()` choisit cet exécutable, puis celui du `PATH`.
  Le réglage `ytdlp_binary_path` permet toujours d'en imposer un autre.
- Le code ne fait jamais `import yt_dlp` : `YtDlpWrapper` lance l'exécutable en sous-processus
  (`vidfetch/RULES.md`, ARCHITECTURE.md).

## Conséquences

- Mise à jour de `yt-dlp` = mise à jour de `uv.lock`, testée par la CI.
- Le paquetage (v0.3.0) devra embarquer l'exécutable du venv.
