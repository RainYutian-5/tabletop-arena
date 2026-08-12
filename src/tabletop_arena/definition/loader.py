"""Load game definitions from YAML/JSON files or directories."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from tabletop_arena.definition.schema import GameDefinition
from tabletop_arena.definition.validator import validate_definition, ValidationReport


class DefinitionError(ValueError):
    pass


def load_definition(
    source: str | Path, *, strict: bool = True
) -> tuple[GameDefinition, ValidationReport]:
    """Load and validate a game definition.

    `source` is a path to a .yaml/.yml/.json file, or a raw YAML/JSON string.
    Returns (definition, report). With strict=True, raises on validation errors.
    """
    path: Path | None = None
    if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source and len(source) < 256):
        candidate = Path(source)
        if candidate.exists():
            path = candidate
    if path is not None:
        text = path.read_text(encoding="utf-8")
        fmt = path.suffix.lower()
    else:
        text = str(source)
        fmt = ".yaml"

    try:
        data = json.loads(text) if fmt == ".json" else yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise DefinitionError(f"cannot parse game definition: {exc}") from exc

    try:
        definition = GameDefinition.model_validate(data)
    except Exception as exc:
        raise DefinitionError(f"invalid game definition schema: {exc}") from exc

    report = validate_definition(definition)
    if strict and report.errors:
        raise DefinitionError("definition failed validation:\n" + "\n".join(report.errors))
    return definition, report


def load_directory(directory: str | Path) -> dict[str, GameDefinition]:
    """Load every valid game definition under a directory, keyed by game_id."""
    games: dict[str, GameDefinition] = {}
    for path in sorted(Path(directory).rglob("*")):
        if path.suffix.lower() not in {".yaml", ".yml", ".json"}:
            continue
        try:
            definition, report = load_definition(path, strict=True)
        except DefinitionError:
            continue
        games[definition.game_id] = definition
    return games
