import json
from pathlib import Path
from typing import Any, Dict

from jsonschema import Draft202012Validator

from pipeline.common import BASE_DIR


def load_and_validate_storyboard(
    storyboard_path: Path = BASE_DIR / "storyboard.json",
    schema_path: Path = BASE_DIR / "schema" / "storyboard.schema.json",
) -> Dict[str, Any]:
    if not storyboard_path.exists():
        raise FileNotFoundError(f"Missing storyboard file: {storyboard_path}")
    if not schema_path.exists():
        raise FileNotFoundError(f"Missing schema file: {schema_path}")

    storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(storyboard), key=lambda e: list(e.path))
    if errors:
        messages = [f"{'/'.join(str(p) for p in err.path) or '<root>'}: {err.message}" for err in errors]
        raise ValueError("Storyboard validation failed:\n  - " + "\n  - ".join(messages))

    total_sec = sum(shot["duration_sec"] for shot in storyboard["shots"])
    if not (60 <= total_sec <= 90):
        raise ValueError(f"Total storyboard duration is {total_sec}s; must be between 60 and 90 seconds.")

    ids = [shot["id"] for shot in storyboard["shots"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate shot IDs found in storyboard.json.")

    return storyboard