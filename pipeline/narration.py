import base64
import io
import os
import time
import wave
from typing import Any, Dict

import requests

from pipeline.common import (
    AUDIO_DIR,
    compute_hash,
    is_cached,
    log_run,
    record_failure,
    run_with_retries,
    save_cache_meta,
)


def _call_gemini_tts(text: str, language: str) -> bytes:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts").strip()
    voice = os.getenv("GEMINI_TTS_VOICE", "Aoede").strip()
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    prompt = f"Read this {language} narration line calmly, warmly, and at a measured pace: {text}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice}
                }
            },
        },
    }
    resp = requests.post(url, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData")
            if inline and inline.get("data"):
                raw = base64.b64decode(inline["data"])
                if raw[:4] != b"RIFF":
                    buf = io.BytesIO()
                    with wave.open(buf, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(24000)
                        wf.writeframes(raw)
                    return buf.getvalue()
                return raw
    raise RuntimeError("No audio inlineData returned from Gemini TTS")


def _write_silent_placeholder_wav(path: Any, duration_sec: float, sample_rate: int = 24000) -> None:
    num_samples = int(duration_sec * sample_rate)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * num_samples)


def run_narration(storyboard: Dict[str, Any]) -> None:
    print("[Stage 6] Narration")
    lang = storyboard["language"]
    allow_fallback = os.getenv("ALLOW_LOCAL_FALLBACK", "true").lower() == "true"

    for shot in storyboard["shots"]:
        shot_id = shot["id"]
        line_text = shot["narration_source"]
        duration_sec = float(shot["duration_sec"])
        out_path = AUDIO_DIR / f"narration_{shot_id}.wav"

        input_payload = {
            "shot_id": shot_id,
            "text": line_text,
            "language": lang,
            "model": os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts"),
            "voice": os.getenv("GEMINI_TTS_VOICE", "Aoede"),
        }
        input_hash = compute_hash(input_payload)

        if is_cached("narration", shot_id, input_hash, out_path):
            print(f"  [cache hit] {shot_id} -> {out_path.name}")
            continue

        t0 = time.perf_counter()
        try:
            wav_bytes = run_with_retries(
                lambda: _call_gemini_tts(line_text, lang),
                max_attempts=3,
                stage="narration",
                shot_id=shot_id,
            )
            out_path.write_bytes(wav_bytes)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            save_cache_meta("narration", shot_id, input_hash, out_path)
            log_run(
                stage="narration",
                model=os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts"),
                status="ok",
                latency_ms=latency_ms,
                shot_id=shot_id,
                parameters={"language": lang, "voice": os.getenv("GEMINI_TTS_VOICE", "Aoede")},
                cost_usd=0.0,
                output_path=out_path,
                notes="Generated via Gemini TTS",
            )
            print(f"  [tts ok] {shot_id} -> {out_path.name} in {latency_ms} ms")
        except Exception as exc:
            if not allow_fallback:
                raise
            _write_silent_placeholder_wav(out_path, duration_sec)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            save_cache_meta("narration", shot_id, input_hash, out_path)
            record_failure(f"Gemini TTS fallback on {shot_id}", str(exc))
            log_run(
                stage="narration",
                model="silent-wav-placeholder",
                status="fallback",
                latency_ms=latency_ms,
                shot_id=shot_id,
                parameters={"language": lang, "duration_sec": duration_sec},
                cost_usd=0.0,
                output_path=out_path,
                notes=f"Fallback used: {exc}",
            )
            print(f"  [fallback] {shot_id} placeholder wav created in {latency_ms} ms")