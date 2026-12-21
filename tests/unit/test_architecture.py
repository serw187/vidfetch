"""Vérifie les imports du paquet contre les tableaux de ARCHITECTURE.md."""

from __future__ import annotations

import ast
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_PKG = _ROOT / "vidfetch"
_DOC = _ROOT / "ARCHITECTURE.md"
_UI_LAYERS = ("views", "viewmodels", "components")


def _section(title: str) -> list[list[str]]:
    """Lignes du tableau Markdown placé sous ``## <title>`` (en-tête exclu)."""
    text = _DOC.read_text(encoding="utf-8")
    block = text.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in block.splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows[2:]]


def _names(cell: str) -> set[str]:
    return set(re.findall(r"`([^`]+)`", cell))


def _layer(module: str) -> str | None:
    parts = module.split(".")
    if parts[0] != "vidfetch" or len(parts) < 2:
        return None
    if parts[1] == "ui" and len(parts) > 2 and parts[2] in _UI_LAYERS:
        return f"ui/{parts[2]}"
    return parts[1]


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def _sources() -> list[tuple[Path, str]]:
    out = []
    for path in sorted(_PKG.rglob("*.py")):
        rel = path.relative_to(_ROOT)
        parts = rel.with_suffix("").parts
        if parts[-1] == "__init__":
            parts = parts[:-1]
        module = ".".join(parts)
        layer = _layer(module)
        if layer is not None:
            out.append((path, layer))
    return out


def test_every_layer_is_in_the_table() -> None:
    allowed = {row[0].strip("`") for row in _section("Appels permis")}
    missing = {layer for _, layer in _sources()} - allowed
    assert not missing, f"Couches absentes de ARCHITECTURE.md : {sorted(missing)}"


def test_imports_follow_architecture() -> None:
    allowed = {row[0].strip("`"): _names(row[1]) for row in _section("Appels permis")}
    libs = {row[0].strip("`"): _names(row[1]) for row in _section("Bibliothèques réservées")}
    known = {row[0].strip("`"): _names(row[1]) for row in _section("Écarts connus")}

    violations = []
    for path, layer in _sources():
        rel = path.relative_to(_ROOT).as_posix()
        permitted = allowed[layer] | {layer} | known.get(rel, set())
        for module in _imports(path):
            target = _layer(module)
            if target is not None and target not in permitted:
                violations.append(f"{rel} -> {target} ({module})")
            top = module.split(".")[0]
            if top in libs and layer not in libs[top]:
                violations.append(f"{rel} -> bibliothèque {top}")
    assert not violations, "Imports hors ARCHITECTURE.md :\n" + "\n".join(violations)


def test_known_gaps_are_still_real() -> None:
    """Un écart résorbé doit sortir du tableau, sinon il redeviendrait permis en silence."""
    known = {row[0].strip("`"): _names(row[1]) for row in _section("Écarts connus")}
    allowed = {row[0].strip("`"): _names(row[1]) for row in _section("Appels permis")}
    layers = {p.relative_to(_ROOT).as_posix(): layer for p, layer in _sources()}
    stale = []
    for rel, extra in known.items():
        path = _ROOT / rel
        assert path.exists(), f"Écart sur un fichier absent : {rel}"
        targets = {_layer(m) for m in _imports(path)}
        for name in extra:
            if name not in targets or name in allowed[layers[rel]]:
                stale.append(f"{rel} -> {name}")
    assert not stale, "Écarts résorbés à retirer de ARCHITECTURE.md :\n" + "\n".join(stale)
