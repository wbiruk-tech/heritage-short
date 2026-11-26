# Architecture

`storyboard.json` is validated against `schema/storyboard.schema.json` and drives `script.py`, `keyframes.py`, `shots.py`, `music.py`, `narration.py`, and `assemble.py` with SHA-256 caching, retry handling, and `runs.jsonl` logging.