import base64
import os
import random
import time
from pathlib import Path
from typing import Any, Dict

import requests
from PIL import Image, ImageDraw

from pipeline.common import (
    BASE_DIR,
    KEYFRAMES_DIR,
    compute_hash,
    is_cached,
    log_run,
    record_failure,
    run_with_retries,
    save_cache_meta,
)


def _generate_reference_sheet(storyboard: Dict[str, Any]) -> Path:
    ref_cfg = storyboard["character_reference"]
    ref_path = BASE_DIR / ref_cfg["image_path"]
    ref_path.parent.mkdir(parents=True, exist_ok=True)
    if ref_path.exists() and ref_path.stat().st_size > 0:
        return ref_path

    img = Image.new("RGB", (1024, 512), color=(216, 184, 138))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 480, 472], fill=(238, 228, 208), outline=(110, 75, 45), width=3)
    draw.ellipse([190, 110, 330, 250], fill=(128, 86, 56))
    draw.pieslice([130, 240, 390, 460], start=180, end=360, fill=(248, 246, 240))
    draw.text((65, 430), f"REF: {ref_cfg['id']}", fill=(40, 30, 20))

    palette = [(184, 115, 51), (138, 154, 112), (92, 64, 51), (235, 198, 120)]
    for idx, col in enumerate(palette):
        x0 = 530 + idx * 115
        draw.rectangle([x0, 90, x0 + 100, 360], fill=col)
    draw.text((530, 390), "STYLE PALETTE LOCK", fill=(40, 30, 20))
    img.save(ref_path, format="PNG")
    return ref_path


def _call_cloudflare_flux(prompt: str, seed: int) -> bytes:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    model = os.getenv("CLOUDFLARE_FLUX_MODEL", "@cf/black-forest-labs/flux-1-schnell").strip()

    if not account_id or not api_token:
        raise RuntimeError("Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN")

    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    headers = {"Authorization": f"Bearer {api_token}", "Content-Type": "application/json"}
    resp = requests.post(url, headers=headers, json={"prompt": prompt, "seed": seed, "num_steps": 4}, timeout=90)
    resp.raise_for_status()

    content_type = resp.headers.get("Content-Type", "")
    if "image" in content_type:
        return resp.content

    data = resp.json()
    result = data.get("result", {})
    if isinstance(result, dict) and "image" in result:
        return base64.b64decode(result["image"])
    raise RuntimeError(f"Unexpected Cloudflare response format: {list(data.keys())}")


def _render_fallback_keyframe(out_path: Path, shot: Dict[str, Any], style_block: str) -> None:
    rng = random.Random(shot["seed"])
    base_palettes = [
        ((38, 48, 68), (226, 158, 86)),
        ((52, 68, 54), (232, 184, 102)),
        ((76, 48, 38), (240, 178, 92)),
        ((44, 58, 74), (218, 166, 98)),
    ]
    bg, accent = base_palettes[shot["seed"] % len(base_palettes)]
    img = Image.new("RGB", (1280, 720), color=bg)
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 430, 1280, 720], fill=accent)
    draw.ellipse([540, 190, 740, 390], fill=(246, 226, 178))
    draw.polygon([(460, 620), (640, 310), (820, 620)], fill=(244, 240, 232))

    for _ in range(18):
        x = rng.randint(320, 960)
        y = rng.randint(120, 600)
        r = rng.randint(8, 28)
        draw.ellipse([x - r, y - r, x + r, y + r], outline=accent, width=2)

    draw.text((340, 650), f"{shot['id']} ({shot['duration_sec']}s) - {shot['purpose'][:65]}", fill=(255, 250, 240))
    img.save(out_path, format="PNG")


def run_keyframes(storyboard: Dict[str, Any]) -> None:
    print("[Stage 3] Keyframes")
    ref_path = _generate_reference_sheet(storyboard)
    style_block = storyboard["style_block"]
    char_desc = storyboard["character_reference"]["description"]
    allow_fallback = os.getenv("ALLOW_LOCAL_FALLBACK", "true").lower() == "true"

    for shot in storyboard["shots"]:
        shot_id = shot["id"]
        out_path = KEYFRAMES_DIR / f"{shot_id}.png"
        full_prompt = f"{shot['image_prompt']}. Character: {char_desc}. Style: {style_block}"
        input_payload = {
            "shot_id": shot_id,
            "prompt": full_prompt,
            "seed": shot["seed"],
            "ref_hash": compute_hash(ref_path.read_bytes()),
            "model": os.getenv("CLOUDFLARE_FLUX_MODEL", "@cf/black-forest-labs/flux-1-schnell"),
        }
        input_hash = compute_hash(input_payload)

        if is_cached("keyframes", shot_id, input_hash, out_path):
            print(f"  [cache hit] {shot_id} -> {out_path.name}")
            continue

        t0 = time.perf_counter()
        try:
            img_bytes = run_with_retries(
                lambda: _call_cloudflare_flux(full_prompt, shot["seed"]),
                max_attempts=3,
                stage="keyframes",
                shot_id=shot_id,
            )
            out_path.write_bytes(img_bytes)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            save_cache_meta("keyframes", shot_id, input_hash, out_path)
            log_run(
                stage="keyframes",
                model=os.getenv("CLOUDFLARE_FLUX_MODEL", "@cf/black-forest-labs/flux-1-schnell"),
                status="ok",
                latency_ms=latency_ms,
                shot_id=shot_id,
                seed=shot["seed"],
                parameters={"steps": 4, "width": 1280, "height": 720},
                cost_usd=0.0,
                output_path=out_path,
                notes="Generated via Cloudflare Workers AI",
            )
            print(f"  [generated] {shot_id} in {latency_ms} ms")
        except Exception as exc:
            if not allow_fallback:
                raise
            _render_fallback_keyframe(out_path, shot, style_block)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            save_cache_meta("keyframes", shot_id, input_hash, out_path)
            record_failure(f"Keyframe API fallback on {shot_id}", str(exc))
            log_run(
                stage="keyframes",
                model="pil-fallback-keyframe",
                status="fallback",
                latency_ms=latency_ms,
                shot_id=shot_id,
                seed=shot["seed"],
                parameters={"width": 1280, "height": 720},
                cost_usd=0.0,
                output_path=out_path,
                notes=f"Fallback used: {exc}",
            )
            print(f"  [fallback] {shot_id} rendered locally in {latency_ms} ms")