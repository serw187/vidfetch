"""Tests de tools/etat.py avec une API GitHub simulée (aucun appel réseau)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

_PATH = Path(__file__).resolve().parents[2] / "tools" / "etat.py"
_spec = importlib.util.spec_from_file_location("etat", _PATH)
assert _spec is not None and _spec.loader is not None
etat = importlib.util.module_from_spec(_spec)
sys.modules["etat"] = etat
_spec.loader.exec_module(etat)

REPO = "o/r"


def _issue(number: int, title: str, pr: bool = False) -> dict[str, Any]:
    item: dict[str, Any] = {
        "number": number,
        "title": title,
        "html_url": f"https://github.com/o/r/issues/{number}",
    }
    if pr:
        item["pull_request"] = {}
    return item


def _fake(review_label: bool, conclusion: str = "success") -> Any:
    pr_labels = [{"name": "review"}] if review_label else []
    responses: dict[str, Any] = {
        "repos/o/r/issues?state=open&labels=backlog&per_page=100": [_issue(3, "Plus tard")],
        "repos/o/r/issues?state=open&labels=ready&per_page=100": [_issue(1, "Ticket prêt")],
        "repos/o/r/issues?state=open&labels=in%20progress&per_page=100": [],
        "repos/o/r/issues?state=open&labels=review&per_page=100": (
            [_issue(7, "Ma PR", pr=True)] if review_label else []
        ),
        "repos/o/r/issues?state=open&labels=blocked&per_page=100": [],
        "repos/o/r/pulls?state=open&per_page=100": [
            {
                "number": 7,
                "title": "Ma PR",
                "html_url": "https://github.com/o/r/pull/7",
                "draft": False,
                "labels": pr_labels,
                "head": {"sha": "abc"},
            }
        ],
        "repos/o/r/commits/abc/check-runs?per_page=100": {
            "check_runs": [{"status": "completed", "conclusion": conclusion}]
        },
    }
    return responses.__getitem__


def test_exit_1_when_pr_waits_in_review(capsys: Any) -> None:
    code = etat.main(["--repo", REPO], fetch=_fake(review_label=True))
    out = capsys.readouterr().out
    assert code == 1
    assert "## ready (1)" in out
    assert "issue #1 Ticket prêt — https://github.com/o/r/issues/1" in out
    assert "PR #7 Ma PR — CI verte — review — https://github.com/o/r/pull/7" in out
    assert "En attente de Clot : #7 (CI verte)" in out


def test_exit_0_without_review(capsys: Any) -> None:
    code = etat.main(["--repo", REPO], fetch=_fake(review_label=False, conclusion="failure"))
    out = capsys.readouterr().out
    assert code == 0
    assert "CI rouge" in out
    assert "## review (0)" in out


def test_ci_state_variants() -> None:
    def fetch_with(runs: list[dict[str, str]]) -> Any:
        return lambda _path: {"check_runs": runs}

    assert etat.ci_state(fetch_with([]), REPO, "x") == "aucune"
    assert etat.ci_state(fetch_with([{"status": "in_progress"}]), REPO, "x") == "en cours"
    assert (
        etat.ci_state(
            fetch_with(
                [
                    {"status": "completed", "conclusion": "success"},
                    {"status": "completed", "conclusion": "skipped"},
                ]
            ),
            REPO,
            "x",
        )
        == "verte"
    )
