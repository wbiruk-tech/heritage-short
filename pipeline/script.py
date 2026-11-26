from typing import Any, Dict


def validate_script_lines(storyboard: Dict[str, Any]) -> None:
    print("[Stage 1] Script & narration lines check")
    for shot in storyboard["shots"]:
        if not shot.get("narration_source", "").strip() or not shot.get("narration_en", "").strip():
            raise ValueError(f"Shot {shot['id']} is missing narration_source or narration_en.")
    print(f"  [ok] Verified {len(storyboard['shots'])} narration + subtitle pairs.")