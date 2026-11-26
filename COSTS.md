# Compute, Latency, and API Cost Summary

## Cost Accounting (Current Build)
- **External API Spend:** `$0.00 USD` — No Cloudflare or Gemini API keys were configured for this run, so cloud image generation and cloud TTS calls were not billed.
- **Hardware / Compute:** Local Windows 11 workstation execution inside `.venv` using CPU/FFmpeg encoding (`libx264` `-preset fast`, `aac` `192k`) and local fallback generators.

## Observed Stage Behavior & Timing Notes
- **Stage 1 (Script & Narration Check):** Verified all 10 narration and English subtitle pairs cleanly.
- **Stage 3 (Keyframes):** ~4.5s per shot on local fallback after retry backoff (`1.5s`, `3.0s`) when Cloudflare credentials were absent; instant `[cache hit]` on unchanged shots during re-runs.
- **Stage 4 (Moving Shots):** ~0.52s–0.64s per shot on initial FFmpeg Ken Burns render; `[cache hit]` on subsequent runs.
- **Stage 5 (Music Score):** ~6.2s initial generation (`candidate_01` -> `score.wav`); `[cache hit]` on subsequent runs.
- **Stage 6 (Narration):** ~4.5s per shot placeholder `.wav` fallback after retry backoff when `GEMINI_API_KEY` was absent; `[cache hit]` on subsequent runs.
- **Stage 7 (Assembly & Export):** ~14.3s total across vertical (`1080x1920`) and horizontal (`1920x1080`) exports after falling back from `subtitles+disclosure` (`3221225477`) to `base-video-only`.

*(Tip: Inspect `runs.jsonl` directly for exact per-event timestamps, `latency_ms` entries, and `status` fields to include exact counts in your technical report.)*