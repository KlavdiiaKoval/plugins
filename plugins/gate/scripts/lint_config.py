"""Recognize lint, type-check and gate config files, shared by the edit and Bash guards."""

from __future__ import annotations

from pathlib import Path

CONFIG_NAMES = {
    ".golangci.yml",
    ".golangci.yaml",
    ".golangci.toml",
    ".golangci.json",
    "ruff.toml",
    ".ruff.toml",
    "mypy.ini",
    ".mypy.ini",
}
TS_STRICT_KEYS = ("strict", "noImplicit", "noUnused", "noUnchecked", "noFallthrough", "skipLibCheck", "exactOptional")


def touches(pairs: list[tuple[str, str]], words: tuple[str, ...]) -> bool:
    """Report whether any word appears in the text the edit replaces or writes."""
    return any(w in b or w in a for b, a in pairs for w in words)


def is_config(path: Path, pairs: list[tuple[str, str]]) -> bool:
    """Report whether the edit changes lint, type-check or gate config."""
    name = path.name
    if name in CONFIG_NAMES or name.startswith((".eslintrc", "eslint.config.")):
        return True
    if name == "gate.sh" and path.parent.name == ".claude":
        return True
    if name.startswith("tsconfig") and name.endswith(".json"):
        return touches(pairs, TS_STRICT_KEYS)
    if name == "pyproject.toml":
        return touches(pairs, ("ruff", "mypy"))
    if name == "setup.cfg":
        return touches(pairs, ("mypy", "flake8"))
    if name == "package.json":
        return touches(pairs, ("eslintConfig",))
    return False
