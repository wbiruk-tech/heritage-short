# Technical Report: *Morning Steps to the Market* (AI-Content Generation Pipeline)

## 1. Executive Summary
This project implements a modular, cache-aware Python media pipeline (`python -m pipeline.main`) in VS Code on Windows 11 to produce a short heritage story—*Morning Steps to the Market*—in both vertical (`9:16`, `1080x1920`) and horizontal (`16:9`, `1920x1080`) H.264/AAC MP4 formats (`74.5s` duration). The pipeline is designed for fault tolerance and incremental iteration: external API failures retry with backoff and fall back to local artifacts, input hashing caches unchanged stages, and FFmpeg exports complete even when subtitle/drawtext filters crash on Windows.

## 2. System Architecture & End-to-End Command
- **Entrypoint Command:** `python -m pipeline.main` (run inside `.venv` on Windows PowerShell).
- **Configuration & Schema:** `storyboard.json` defines the story metadata, style block, character reference, music plan, AI disclosure text, and 10 timed shots (`72.0s` total shot duration plus a `2.5s` `tpad` tail = `74.5s`).
- **Pipeline Modules (`pipeline/`):**
  - `common.py`: Loads `.env` via `python-dotenv`, manages directories, computes SHA-256 cache hashes for JSON payloads and raw `bytes`, reads/writes cache metadata in `cache/`, executes retries (`run_with_retries`), and logs runs to `runs.jsonl` and incidents to `FAILURES.md`.
  - `validate.py` & `script.py`: Validates storyboard structure and verifies all 10 narration and English subtitle pairs.
  - `keyframes.py` & `shots.py`: Generates per-shot keyframes and motion clips (`outputs/keyframes/*.png`, `outputs/shots/*.mp4`) with caching and local fallbacks.
  - `music.py` & `narration.py`: Produces the background score (`outputs/audio/score.wav`) and per-shot narration WAVs (`outputs/audio/narration_shot_XX.wav`).
  - `assemble.py`: Builds `outputs/final/subtitles.srt`, concatenates shots and narration, mixes narration with ducked music (`sidechaincompress` + `loudnorm` at `-14 LUFS`), and exports `final_vertical_9x16.mp4` and `final_horizontal_16x9.mp4`.

## 3. Key Technical Decisions & Trade-offs
1. **Hash-Based Per-Item Caching:** Each stage computes a hash of relevant inputs so editing one shot avoids re-running unrelated stages. When `shot_02`'s `image_prompt` was updated, `shot_01` and `shot_03`–`shot_10` hit cache in Stage 3 while `shot_02.png` regenerated.
2. **Retry + Local Fallback Resilience:** Missing `CLOUDFLARE_ACCOUNT_ID` / `CLOUDFLARE_API_TOKEN` or `GEMINI_API_KEY` triggers retries and falls back to local keyframe rendering and placeholder `.wav` narration files rather than crashing the run.
3. **Graceful FFmpeg Filter Fallback on Windows:** When the `subtitles` + `drawtext` filter pass exited with code `3221225477` (`0xC0000005`), `_export_aspect` fell back to `base-video-only` so both `74.5s` MP4 deliverables still exported cleanly.

## 4. Verification & Current Limitations (First Push)
- **Verified Outputs (`ffprobe`):**
  - `outputs/final/final_vertical_9x16.mp4`: `1080x1920`, `h264` video, `aac` audio, `74.500000s` duration.
  - `outputs/final/final_horizontal_16x9.mp4`: `1920x1080`, `h264` video, `aac` audio, `74.500000s` duration.
- **Honest Limitations in Current Build:** Because API keys were not set in `.env`, the current MP4s use local fallback visuals and placeholder narration audio rather than cloud AI artwork and spoken voice narration; in addition, burned-in subtitles/disclosure text were skipped on the fallback filter pass (`subtitles.srt` is generated in `outputs/final/`).

## 5. Next Steps Before Final Submission
1. Push the repository to a public GitHub repo (verifying `.env` is ignored and never committed) and export this report to PDF or DOCX.
2. Optionally configure API keys / refine FFmpeg subtitle rendering and push a second commit if time permits before **23:59 EAT**.
3. Record the `<=5`-minute walkthrough video, publish the post with platform AI disclosure ON, and complete the AI interview and assignment submissions.