 # Pipeline Failures, Retries, and Graceful Fallbacks

## 1. Missing `python-dotenv` in Virtual Environment
- **Stage:** Startup / `pipeline.common` import (`from dotenv import load_dotenv`)
- **Symptom:** `ModuleNotFoundError: No module named 'dotenv'` when running `python -m pipeline.main`.
- **Root Cause:** Project dependencies were not yet installed inside the active `.venv` environment after environment setup.
- **Resolution:** Ran `pip install -r requirements.txt` inside `.venv`, installing `python-dotenv`, `jsonschema`, `requests`, and `pillow`.

## 2. Non-JSON Payload Passed to `compute_hash`
- **Stage:** Stage 3 (`pipeline/keyframes.py`) -> `pipeline/common.py`
- **Symptom:** `TypeError: Object of type bytes is not JSON serializable` when hashing reference/image bytes via `ref_path.read_bytes()`.
- **Root Cause:** `compute_hash` called `json.dumps(...)` unconditionally without checking for `bytes` or `bytearray` inputs.
- **Resolution:** Updated `compute_hash` in `pipeline/common.py` to hash raw `bytes`/`bytearray` directly with SHA-256 while JSON-serializing structured objects.

## 3. Missing External API Keys (Cloudflare & Gemini)
- **Stages:** Stage 3 (Keyframes) and Stage 6 (Narration)
- **Symptom:** Retry attempts failed with `Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN` and `Missing GEMINI_API_KEY`.
- **Fallback Behavior:** The `run_with_retries` wrapper executed up to 3 attempts with linear backoff (`1.5s`, `3.0s`) and then fell back to local keyframe rendering and placeholder `.wav` narration files rather than aborting the pipeline.
- **Current Limitation:** Final MP4 exports currently contain placeholder narration audio and local fallback visuals rather than cloud TTS voice and cloud-generated artwork.

## 4. FFmpeg Filter Crash (`3221225477` / `0xC0000005`) on Subtitle & Drawtext Pass
- **Stage:** Stage 7 (`pipeline/assemble.py` -> `_export_aspect`)
- **Symptom:** FFmpeg exited with status `3221225477` (`0xC0000005` access violation on Windows) when running the combined filter chain containing `subtitles` and `drawtext`.
- **Fallback Behavior:** `_export_aspect` catches the failure on `subtitles+disclosure` and automatically retries with `base-video-only` (`scale`, `pad`, `setsar`, `fps`, `tpad`), producing valid `74.5s` H.264/AAC MP4s (`1080x1920` and `1920x1080`).
- **Current Limitation:** Subtitles (`outputs/final/subtitles.srt`) and on-screen disclosure text are generated as artifacts, not yet burned into the exported MP4 frames.