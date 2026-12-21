# ADR 0002 — Rythme quotidien piloté par labels

- Date : 2026-12-21
- Statut : accepté

## Contexte

Le dépôt doit avancer sans surveillance, un ticket à la fois ; Clot passe une à trois fois par
jour pour fusionner et trancher. Un échec ne doit jamais rester silencieux.

## Décision

- Cinq labels décrivent l'état : `backlog`, `ready`, `in progress`, `review`, `blocked`.
- Une tâche planifiée lance chaque jour à 7 h (Paris) une session Claude (Sonnet) qui suit
  `.claude/rules/rythme.md` sur `main`. Une PR en `review` bloque le passage suivant.
- `tools/etat.py` donne l'état et sort en 1 si une PR attend en `review`.
- `.github/workflows/veille.yml`, indépendant de Claude, ouvre une issue `blocked` si rien n'a
  bougé depuis 2 jours sans PR en attente.

## Conséquences

- Au plus une PR ouverte par le rythme à la fois ; Clot reste le seul à fusionner.
- La procédure n'agit qu'une fois fusionnée sur `main` (sa première ligne le vérifie).
