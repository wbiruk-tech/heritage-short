import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

CACHE_DIR = BASE_DIR / "cache"
OUTPUTS_DIR = BASE_DIR / "outputs"
KEYFRAMES_DIR = OUTPUTS_DIR / "keyframes"
SHOTS_DIR = OUTPUTS_DIR / "shots"
AUDIO_DIR = OUTPUTS_DIR / "audio"
FINAL_DIR = OUTPUTS_DIR / "final"
RUNS_LOG = BASE_DIR / "runs.jsonl"
FAILURES_LOG = BASE_DIR / "FAILURES.md"


def ensure_dirs() -> None:
    for d in [
        CACHE_DIR,
        OUTPUTS_DIR,
        KEYFRAMES_DIR,
        SHOTS_DIR,
        AUDIO_DIR,
        FINAL_DIR,
        BASE_DIR / "assets" / "references",
        BASE_DIR / "assets" / "fonts",
        BASE_DIR / "report",
    ]:
        d.mkdir(parents=True, exist_ok=True)


def compute_hash(payload: Any) -> str:
    if isinstance(payload, (bytes, bytearray)):
        digest = hashlib.sha256(bytes(payload)).hexdigest()
    else:
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        digest = hashlib.sha256(serialized).hexdigest()
    return digest[:16]


def get_cache_meta_path(stage: str, item_id: str) -> Path:
    return CACHE_DIR / f"{stage}_{item_id}.json"


def is_cached(stage: str, item_id: str, input_hash: str, output_path: Path) -> bool:
    meta_path = get_cache_meta_path(stage, item_id)
    if not meta_path.exists() or not output_path.exists() or output_path.stat().st_size == 0:
        return False
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return meta.get("input_hash") == input_hash
    except Exception:
        return False


def save_cache_meta(stage: str, item_id: str, input_hash: str, output_path: Path) -> None:
    meta_path = get_cache_meta_path(stage, item_id)
    meta_path.write_text(
        json.dumps(
            {
                "stage": stage,
                "item_id": item_id,
                "input_hash": input_hash,
                "output_path": str(output_path.relative_to(BASE_DIR)),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def log_run(
    stage: str,
    model: str,
    status: str,
    latency_ms: int,
    shot_id: Optional[str] = None,
    seed: Optional[int] = None,
    parameters: Optional[Dict[str, Any]] = None,
    cost_usd: float = 0.0,
    gpu_seconds: float = 0.0,
    output_path: Optional[Path] = None,
    notes: str = "",
) -> None:
    ensure_dirs()
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "shot_id": shot_id,
        "model": model,
        "parameters": parameters or {},
        "seed": seed,
        "latency_ms": latency_ms,
        "gpu_seconds": gpu_seconds,
        "cost_usd": cost_usd,
        "status": status,
        "output_path": str(output_path.relative_to(BASE_DIR)) if output_path else None,
        "notes": notes,
    }
    with RUNS_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def record_failure(title: str, detail: str) -> None:
    ensure_dirs()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    entry = (
        f"\n### Auto-Logged Incident ({stamp}): {title}\n"
        f"- **Observed:** {detail}\n"
        f"- **Status:** Logged by pipeline retry/fallback handler\n"
    )
    with FAILURES_LOG.open("a", encoding="utf-8") as f:
        f.write(entry)


def run_with_retries(
    fn: Callable[[], Any],
    max_attempts: int = 3,
    base_delay_sec: float = 1.5,
    stage: str = "unknown",
    shot_id: Optional[str] = None,
) -> Any:
    last_err: Optional[Exception] = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last_err = exc
            if attempt < max_attempts:
                sleep_for = base_delay_sec * attempt
                print(
                    f"  [retry {attempt}/{max_attempts}] {stage} ({shot_id or 'global'}) "
                    f"failed: {exc}. Retrying in {sleep_for:.1f}s..."
                )
                time.sleep(sleep_for)
            else:
                print(
                    f"  [error] {stage} ({shot_id or 'global'}) failed after "
                    f"{max_attempts} attempts: {exc}"
                )
    assert last_err is not None
    raise last_err


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=True)