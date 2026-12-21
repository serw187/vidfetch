#!/usr/bin/env python3
"""État du rythme quotidien : issues et PR par label, puis CI des PR ouvertes.

Usage : python tools/etat.py [--repo owner/name]

Code de sortie : 1 si une PR ouverte porte le label ``review`` (elle attend
Clot, la session s'arrête), 0 sinon. Stdlib seule ; l'API REST passe par
``gh api`` (GraphQL est refusé dans les sessions cloud).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from typing import Any

LABELS = ("backlog", "ready", "in progress", "review", "blocked")

Fetch = Callable[[str], Any]


def gh_fetch(path: str) -> Any:
    """Appelle ``gh api <path>`` et renvoie le JSON décodé."""
    gh = shutil.which("gh")
    if gh is None:
        raise SystemExit("gh introuvable dans le PATH")
    out = subprocess.run(  # noqa: S603 — liste d'arguments, pas de shell
        [gh, "api", path], check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return json.loads(out.stdout)


def detect_repo() -> str:
    """Déduit ``owner/name`` de GITHUB_REPOSITORY ou du remote ``origin``."""
    env = os.environ.get("GITHUB_REPOSITORY")
    if env:
        return env
    git = shutil.which("git")
    if git is None:
        raise SystemExit("git introuvable ; passer --repo owner/name")
    url = subprocess.run(  # noqa: S603
        [git, "remote", "get-url", "origin"], check=True, capture_output=True, text=True
    ).stdout.strip()
    match = re.search(r"([^/:]+)/([^/]+?)(?:\.git)?/?$", url)
    if match is None:
        raise SystemExit(f"remote origin illisible : {url}")
    return f"{match.group(1)}/{match.group(2)}"


def ci_state(fetch: Fetch, repo: str, sha: str) -> str:
    """Résume les check runs d'un commit : verte, rouge, en cours ou aucune."""
    runs = fetch(f"repos/{repo}/commits/{sha}/check-runs?per_page=100").get("check_runs", [])
    if not runs:
        return "aucune"
    if any(r.get("status") != "completed" for r in runs):
        return "en cours"
    bad = {"failure", "timed_out", "cancelled", "action_required", "startup_failure"}
    if any(r.get("conclusion") in bad for r in runs):
        return "rouge"
    return "verte"


def collect(fetch: Fetch, repo: str) -> dict[str, Any]:
    """Rassemble les éléments ouverts par label et les PR ouvertes avec leur CI."""
    by_label: dict[str, list[dict[str, Any]]] = {}
    for label in LABELS:
        quoted = label.replace(" ", "%20")
        items = fetch(f"repos/{repo}/issues?state=open&labels={quoted}&per_page=100")
        by_label[label] = [
            {
                "number": it["number"],
                "title": it["title"],
                "url": it["html_url"],
                "kind": "PR" if "pull_request" in it else "issue",
            }
            for it in items
        ]
    pulls = []
    for pr in fetch(f"repos/{repo}/pulls?state=open&per_page=100"):
        labels = [lab["name"] for lab in pr.get("labels", [])]
        pulls.append(
            {
                "number": pr["number"],
                "title": pr["title"],
                "url": pr["html_url"],
                "draft": bool(pr.get("draft")),
                "labels": labels,
                "ci": ci_state(fetch, repo, pr["head"]["sha"]),
            }
        )
    return {"repo": repo, "by_label": by_label, "pulls": pulls}


def render(state: dict[str, Any]) -> str:
    """Met l'état en texte lisible."""
    lines = [f"# État de {state['repo']}", ""]
    for label, items in state["by_label"].items():
        lines.append(f"## {label} ({len(items)})")
        lines.extend(f"- {it['kind']} #{it['number']} {it['title']} — {it['url']}" for it in items)
        if not items:
            lines.append("- (rien)")
        lines.append("")
    lines.append(f"## PR ouvertes ({len(state['pulls'])})")
    for pr in state["pulls"]:
        flags = ", ".join(pr["labels"]) or "sans label"
        draft = " [brouillon]" if pr["draft"] else ""
        lines.append(
            f"- PR #{pr['number']} {pr['title']}{draft} — CI {pr['ci']} — {flags} — {pr['url']}"
        )
    if not state["pulls"]:
        lines.append("- (aucune)")
    return "\n".join(lines)


def waiting_review(state: dict[str, Any]) -> list[dict[str, Any]]:
    """PR ouvertes qui portent le label ``review``."""
    return [pr for pr in state["pulls"] if "review" in pr["labels"]]


def main(argv: list[str] | None = None, fetch: Fetch = gh_fetch) -> int:
    """Point d'entrée ; renvoie 1 si une PR attend en ``review``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", help="owner/name (défaut : remote origin)")
    args = parser.parse_args(argv)
    state = collect(fetch, args.repo or detect_repo())
    print(render(state))
    waiting = waiting_review(state)
    if waiting:
        nums = ", ".join(f"#{pr['number']} (CI {pr['ci']})" for pr in waiting)
        print(f"\nEn attente de Clot : {nums}")
        return 1
    print("\nAucune PR en attente de review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
