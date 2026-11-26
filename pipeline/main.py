import argparse
from typing import List, Optional

from pipeline.assemble import run_assemble
from pipeline.common import ensure_dirs
from pipeline.keyframes import run_keyframes
from pipeline.music import run_music
from pipeline.narration import run_narration
from pipeline.script import validate_script_lines
from pipeline.shots import run_shots
from pipeline.validate import load_and_validate_storyboard

STAGES = {
    "validate": lambda sb: validate_script_lines(sb),
    "keyframes": run_keyframes,
    "shots": run_shots,
    "music": run_music,
    "narration": run_narration,
    "assemble": run_assemble,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Heritage Short pipeline.")
    parser.add_argument(
        "--stage",
        choices=["all", *STAGES.keys()],
        default="all",
        help="Run all stages or a single stage.",
    )
    args = parser.parse_args(argv)

    ensure_dirs()
    storyboard = load_and_validate_storyboard()

    if args.stage == "all":
        for name, fn in STAGES.items():
            fn(storyboard)
    else:
        STAGES[args.stage](storyboard)

    print("Pipeline run complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())