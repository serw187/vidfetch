# CLAUDE.md — VidFetch

Application de bureau Python 3.11+ : recherche et téléchargement de vidéos, audio et sous-titres.
Interface PySide6 (MVVM), moteur `yt-dlp` en sous-processus, historique SQLite, réglages TOML.
Linux et Windows.

## À lire avant de coder

1. `ARCHITECTURE.md` : couches et appels permis (un test les vérifie).
2. `vidfetch/RULES.md` : sécurité, threading Qt, style. Il prime en cas de doute.
3. `ROADMAP.md` : versions et ce qui reste à faire.
4. `docs/adr/` : décisions prises ; en écrire une pour tout choix structurant.
5. `.claude/rules/` : procédures (le rythme quotidien est dans `rythme.md`).

## Commandes

- `make install` : `uv sync --all-extras` (jamais `pip`).
- `make lint` : `ruff check` + `ruff format --check`.
- `make typecheck` : `mypy --strict vidfetch/`.
- `make test` : `pytest tests/` ; aucun appel réseau réel dans les tests.
- `python tools/etat.py` : état des issues et PR par label (sort en 1 si une PR attend en `review`).

La CI (`.github/workflows/ci.yml`) lance ces trois cibles sous Ubuntu et Windows. Une PR n'est
prête que si elle est verte.

## Règles de travail

- `yt-dlp` est une dépendance déclarée dans `pyproject.toml` ; son exécutable est celui du venv.
  Ne jamais ajouter de binaire au dépôt ni `import yt_dlp` (ADR 0001).
- Une branche par issue, PR vers `main`, jamais de push sur `main`, jamais de fusion.
- Un ticket donne sa preuve attendue ; la description de la PR la fournit (sortie de commande,
  test, capture).
- Pas de `TODO` sans numéro d'issue.
- Un ticket marqué « Modèle : Opus » : la partie de jugement (conception, arbitrage, relecture)
  va à un sous-agent Opus ; l'exécution reste à la session.
