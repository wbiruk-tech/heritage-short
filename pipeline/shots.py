import os
import time
from typing import Any, Dict

from pipeline.common import (
    KEYFRAMES_DIR,
    SHOTS_DIR,
    compute_hash,
    has_ffmpeg,
    is_cached,
    log_run,
    run_cmd,
    save_cache_meta,
)


def run_shots(storyboard: Dict[str, Any]) -> None:
    print("[Stage 4] Moving shots (FFmpeg Ken Burns on local 4GB-VRAM safe path)")
    fps = int(os.getenv("FPS", "24"))
    ffmpeg_ok = has_ffmpeg()

    for shot in storyboard["shots"]:
        shot_id = shot["id"]
        duration = float(shot["duration_sec"])
        kf_path = KEYFRAMES_DIR / f"{shot_id}.png"
        out_path = SHOTS_DIR / f"{shot_id}.mp4"

        input_payload = {
            "shot_id": shot_id,
            "duration_sec": duration,
            "motion_prompt": shot["motion_prompt"],
            "seed": shot["seed"],
            "fps": fps,
            "kf_hash": compute_hash(kf_path.read_bytes()) if kf_path.exists() else "missing",
        }
        input_hash = compute_hash(input_payload)

        if is_cached("shots", shot_id, input_hash, out_path):
            print(f"  [cache hit] {shot_id} -> {out_path.name}")
            continue

        if not ffmpeg_ok:
            log_run(
                stage="shots",
                model="ffmpeg-ken-burns",
                status="blocked",
                latency_ms=0,
                shot_id=shot_id,
                seed=shot["seed"],
                notes="FFmpeg not found on PATH",
            )
            print(f"  [blocked] FFmpeg not installed; cannot render {out_path.name}")
            continue

        total_frames = max(1, int(round(duration * fps)))
        vf_chain = (
            f"scale=1920:1080,"
            f"zoompan=z='min(zoom+0.0008,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s=1280x720:fps={fps},"
            f"format=yuv420p"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(kf_path),
            "-vf",
            vf_chain,
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            str(out_path),
        ]

        t0 = time.perf_counter()
        run_cmd(cmd)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        save_cache_meta("shots", shot_id, input_hash, out_path)
        log_run(
            stage="shots",
            model="ffmpeg-ken-burns",
            status="ok",
            latency_ms=latency_ms,
            shot_id=shot_id,
            seed=shot["seed"],
            parameters={"duration_sec": duration, "fps": fps, "resolution": "1280x720"},
            cost_usd=0.0,
            gpu_seconds=0.0,
            output_path=out_path,
            notes="Deterministic Ken Burns fallback (avoids 4GB VRAM OOM)",
        )
        print(f"  [rendered] {shot_id} -> {out_path.name} in {latency_ms} ms")