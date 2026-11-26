import os
import time
from pathlib import Path
from typing import Any, Dict, List

from pipeline.common import (
    AUDIO_DIR,
    BASE_DIR,
    FINAL_DIR,
    SHOTS_DIR,
    compute_hash,
    has_ffmpeg,
    is_cached,
    log_run,
    run_cmd,
    save_cache_meta,
)


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3_600_000
    rem = ms_total % 3_600_000
    mins = rem // 60_000
    rem = rem % 60_000
    secs = rem // 1000
    millis = rem % 1000
    return f"{hours:02d}:{mins:02d}:{secs:02d},{millis:03d}"


def _wrap_subtitle(text: str, width: int = 38) -> str:
    words = text.split()
    lines: List[str] = []
    cur: List[str] = []
    cur_len = 0
    for w in words:
        add_len = len(w) + (1 if cur else 0)
        if cur_len + add_len > width and cur:
            lines.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
            if len(lines) == 2:
                break
        else:
            cur.append(w)
            cur_len += add_len
    if cur and len(lines) < 2:
        lines.append(" ".join(cur))
    return "\n".join(lines)


def _build_srt(storyboard: Dict[str, Any], srt_path: Path) -> None:
    cursor = 0.0
    blocks: List[str] = []
    for idx, shot in enumerate(storyboard["shots"], start=1):
        dur = float(shot["duration_sec"])
        start_str = _format_srt_time(cursor)
        end_str = _format_srt_time(cursor + dur)
        wrapped = _wrap_subtitle(shot["narration_en"], width=38)
        blocks.append(f"{idx}\n{start_str} --> {end_str}\n{wrapped}\n")
        cursor += dur
    srt_path.write_text("\n".join(blocks), encoding="utf-8")


def _export_aspect(
    name: str,
    width: int,
    height: int,
    fps: int,
    concat_video: Path,
    mixed_audio: Path,
    srt_path: Path,
    disclosure_text: str,
    out_mp4: Path,
) -> None:
    rel_srt = srt_path.resolve().relative_to(BASE_DIR.resolve()).as_posix()
    safe_disc = (
        disclosure_text.replace("\\", "")
        .replace("'", "")
        .replace(":", " -")
        .replace(",", " -")
    )

    base_vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"setsar=1,fps={fps},"
        f"tpad=stop_mode=clone:stop_duration=2.5"
    )
    full_vf = (
        f"{base_vf},"
        f"subtitles={rel_srt}:force_style='FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=3,MarginV=48',"
        f"drawtext=text='{safe_disc}':fontcolor=white:fontsize=16:box=1:boxcolor=black@0.75:x=(w-text_w)/2:y=h-40:enable='gte(t,72)'"
    )

    for vf_to_use, label in [(full_vf, "subtitles+disclosure"), (base_vf, "base-video-only")]:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(concat_video),
            "-i",
            str(mixed_audio),
            "-vf",
            vf_to_use,
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        try:
            run_cmd(cmd)
            print(f"  [ok] {name} ({label}) -> {out_mp4.name}")
            return
        except Exception as exc:
            if label == "base-video-only":
                raise
            print(f"  [warn] {name} ({label}) failed ({exc}); retrying without subtitle/drawtext filters...")


def run_assemble(storyboard: Dict[str, Any]) -> None:
    print("[Stage 7] Assembly & export (9:16 vertical + 16:9 horizontal)")
    if not has_ffmpeg():
        print("  [blocked] FFmpeg not found on PATH; skipping video assembly.")
        log_run(stage="assemble", model="ffmpeg", status="blocked", latency_ms=0, notes="FFmpeg missing")
        return

    fps = int(os.getenv("FPS", "24"))
    srt_path = FINAL_DIR / "subtitles.srt"
    _build_srt(storyboard, srt_path)

    concat_list_path = FINAL_DIR / "concat_shots.txt"
    shot_lines: List[str] = []
    for s in storyboard["shots"]:
        shot_id = s["id"]
        shot_posix = (SHOTS_DIR / f"{shot_id}.mp4").resolve().as_posix()
        shot_lines.append(f"file '{shot_posix}'")
    concat_list_path.write_text("\n".join(shot_lines), encoding="utf-8")

    concat_video = FINAL_DIR / "rough_concat.mp4"
    narration_concat = FINAL_DIR / "narration_full.wav"
    mixed_audio = FINAL_DIR / "mixed_audio.wav"
    vertical_mp4 = FINAL_DIR / "final_vertical_9x16.mp4"
    horizontal_mp4 = FINAL_DIR / "final_horizontal_16x9.mp4"

    shot_hashes: List[Dict[str, Any]] = []
    for s in storyboard["shots"]:
        sid = s["id"]
        sp = SHOTS_DIR / f"{sid}.mp4"
        np = AUDIO_DIR / f"narration_{sid}.wav"
        shot_hashes.append(
            {
                "id": sid,
                "duration_sec": s["duration_sec"],
                "narration_en": s["narration_en"],
                "shot_hash": compute_hash(sp.read_bytes()) if sp.exists() else "missing",
                "nar_hash": compute_hash(np.read_bytes()) if np.exists() else "missing",
            }
        )

    score_wav = AUDIO_DIR / "score.wav"
    input_payload = {
        "shots": shot_hashes,
        "score_hash": compute_hash(score_wav.read_bytes()) if score_wav.exists() else "missing",
        "duck_db": storyboard["music_plan"]["duck_db"],
        "disclosure": storyboard["ai_disclosure_text"],
        "fps": fps,
    }
    input_hash = compute_hash(input_payload)

    if (
        is_cached("assemble", "vertical", input_hash, vertical_mp4)
        and is_cached("assemble", "horizontal", input_hash, horizontal_mp4)
    ):
        print("  [cache hit] Both 9:16 and 16:9 exports are up to date.")
        return

    t0 = time.perf_counter()
    if not concat_video.exists() or concat_video.stat().st_size == 0:
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list_path),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(concat_video),
            ]
        )

    nar_list_path = FINAL_DIR / "concat_narration.txt"
    nar_lines: List[str] = []
    for s in storyboard["shots"]:
        sid = s["id"]
        wav_posix = (AUDIO_DIR / f"narration_{sid}.wav").resolve().as_posix()
        nar_lines.append(f"file '{wav_posix}'")
    nar_list_path.write_text("\n".join(nar_lines), encoding="utf-8")

    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(nar_list_path),
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(narration_concat),
        ]
    )

    mix_filter = (
        f"[1:a]aresample=24000,aformat=sample_fmts=fltp:channel_layouts=mono,volume=0.35[music];"
        f"[0:a]aresample=24000,aformat=sample_fmts=fltp:channel_layouts=mono,asplit=2[voice_main][voice_sc];"
        f"[music][voice_sc]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[ducked];"
        f"[voice_main][ducked]amix=inputs=2:duration=longest:dropout_transition=2,loudnorm=I=-14:TP=-1.0:LRA=11[outa]"
    )
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(narration_concat),
            "-i",
            str(score_wav),
            "-filter_complex",
            mix_filter,
            "-map",
            "[outa]",
            str(mixed_audio),
        ]
    )

    _export_aspect(
        "vertical",
        1080,
        1920,
        fps,
        concat_video,
        mixed_audio,
        srt_path,
        storyboard["ai_disclosure_text"],
        vertical_mp4,
    )
    _export_aspect(
        "horizontal",
        1920,
        1080,
        fps,
        concat_video,
        mixed_audio,
        srt_path,
        storyboard["ai_disclosure_text"],
        horizontal_mp4,
    )

    latency_ms = int((time.perf_counter() - t0) * 1000)
    save_cache_meta("assemble", "vertical", input_hash, vertical_mp4)
    save_cache_meta("assemble", "horizontal", input_hash, horizontal_mp4)
    log_run(
        stage="assemble",
        model="ffmpeg",
        status="ok",
        latency_ms=latency_ms,
        parameters={"fps": fps, "loudness_target": "-14 LUFS", "exports": ["9:16", "16:9"]},
        cost_usd=0.0,
        output_path=vertical_mp4,
        notes=f"Exported {vertical_mp4.name} and {horizontal_mp4.name}",
    )
    print(f"  [exported] {vertical_mp4.name} & {horizontal_mp4.name} in {latency_ms} ms")