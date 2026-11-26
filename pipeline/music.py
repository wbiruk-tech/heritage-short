import math
import struct
import time
import wave
from typing import Any, Dict

from pipeline.common import (
    AUDIO_DIR,
    compute_hash,
    is_cached,
    log_run,
    save_cache_meta,
)


def _write_candidate_wav(path: Any, duration_sec: float, base_freq: float, tempo_bpm: int, sample_rate: int = 44100) -> None:
    num_samples = int(duration_sec * sample_rate)
    beat_period = 60.0 / max(40, tempo_bpm)
    with wave.open(str(path), "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)

        frames = bytearray()
        for i in range(num_samples):
            t = i / sample_rate
            beat_pos = (t % beat_period) / beat_period
            pluck_env = math.exp(-3.5 * beat_pos)
            chord_scale = [1.0, 1.125, 1.333, 1.5, 1.667][int(t / (beat_period * 4)) % 5]
            f1 = base_freq * chord_scale
            val = (
                0.08 * pluck_env * math.sin(2 * math.pi * f1 * t)
                + 0.04 * math.sin(2 * math.pi * (f1 * 0.5) * t)
            )
            clamped = max(-0.9, min(0.9, val))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wav_file.writeframes(bytes(frames))


def run_music(storyboard: Dict[str, Any]) -> None:
    print("[Stage 5] Music score")
    music_plan = storyboard["music_plan"]
    total_duration = sum(float(s["duration_sec"]) for s in storyboard["shots"]) + 3.0
    selected = music_plan["selected_candidate"]
    score_path = AUDIO_DIR / "score.wav"

    input_payload = {
        "caption": music_plan["caption"],
        "tempo_bpm": music_plan["tempo_bpm"],
        "selected_candidate": selected,
        "duration_sec": total_duration,
    }
    input_hash = compute_hash(input_payload)

    if is_cached("music", "score", input_hash, score_path):
        print(f"  [cache hit] score -> {score_path.name}")
        return

    t0 = time.perf_counter()
    cand_freqs = {"candidate_01": 146.83, "candidate_02": 164.81, "candidate_03": 130.81}
    for cand_name, freq in cand_freqs.items():
        cand_path = AUDIO_DIR / f"{cand_name}.wav"
        _write_candidate_wav(cand_path, total_duration, freq, int(music_plan["tempo_bpm"]))

    chosen_src = AUDIO_DIR / f"{selected}.wav"
    score_path.write_bytes(chosen_src.read_bytes())
    latency_ms = int((time.perf_counter() - t0) * 1000)
    save_cache_meta("music", "score", input_hash, score_path)
    log_run(
        stage="music",
        model="procedural-score-sketchbook (ACE-Step 1.5 alternative)",
        status="ok",
        latency_ms=latency_ms,
        parameters={"candidates": 3, "selected": selected, "tempo_bpm": music_plan["tempo_bpm"]},
        cost_usd=0.0,
        output_path=score_path,
        notes=f"Selected {selected} from 3 candidates; caption: {music_plan['caption']}",
    )
    print(f"  [score ready] {score_path.name} ({selected}) in {latency_ms} ms")