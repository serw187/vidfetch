# Rythme quotidien — procédure d'un passage (VidFetch)

1. Si `.claude/rules/rythme.md` est absent de `origin/main` (`git fetch origin main && git cat-file -e origin/main:.claude/rules/rythme.md`), s'arrêter : la mise en place n'est pas fusionnée.
2. Partir de `origin/main` à jour. Lancer `python tools/etat.py`.
3. Code 1 (une PR attend en `review`) : s'arrêter sans rien écrire. Seule exception : si sa CI est rouge, la corriger d'abord, dans sa branche (pas de rebase, pas de force push), puis s'arrêter.
4. Sinon, prendre l'issue `ready` la plus ancienne (plus petit numéro), retirer `ready`, poser `in progress`, et suivre `CLAUDE.md`.
5. Ticket marqué « Modèle : Opus » : confier sa partie de jugement (conception, arbitrage, relecture) à un sous-agent Opus ; la session exécute.
6. Fin normale : `make lint typecheck test` verts en local, PR vers `main` qui cite l'issue (`Closes #n`), label `review` sur la PR ; la description donne la preuve demandée par le ticket.
7. Échec (budget dépassé, CI rouge après deux corrections, prémisse du ticket fausse) : PR en brouillon si du code existe, label `blocked` sur l'issue (retirer `in progress`), et un commentaire d'une phrase qui dit ce que Clot doit trancher.
8. Aucune issue `ready` : passer en `ready` la plus ancienne issue `backlog` ; s'il n'y en a pas, créer l'issue du premier point non coché de `ROADMAP.md` (titre = le point, corps = critère de sortie et preuve attendue) avec le label `ready`. Puis s'arrêter.
9. Toujours : jamais de push sur `main`, jamais de fusion, une seule issue par passage.

API GitHub : REST seulement (`gh api`), GraphQL est refusé. Labels : `gh api -X POST repos/{owner}/{repo}/issues/{n}/labels -f "labels[]=review"` ; retrait : `gh api -X DELETE "repos/{owner}/{repo}/issues/{n}/labels/in%20progress"`.
