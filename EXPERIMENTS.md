# Pipeline Experiments & Verification Logs

## Experiment 1: End-to-End Pipeline Execution & Output Inspection
- **Command:** `python -m pipeline.main`
- **Story:** *Morning Steps to the Market* (10 shots, Amharic narration source with English subtitle lines, `72.0s` total shot duration + `2.5s` `tpad` tail = `74.5s` export).
- **Result:** Completed all stages end-to-end and exported both `outputs/final/final_vertical_9x16.mp4` (`1080x1920`, `h264`/`aac`, `74.5s`) and `outputs/final/final_horizontal_16x9.mp4` (`1920x1080`, `h264`/`aac`, `74.5s`).
- **Observation:** Local fallback visuals, placeholder narration `.wav` files, and the `base-video-only` FFmpeg fallback were exercised cleanly without halting execution.

## Experiment 2: Single-Shot Cache Regeneration (`shot_02`)
- **Setup:** Modified `shot_02`'s `image_prompt` in `storyboard.json` (appending `, soft golden morning light`) while leaving `shot_01` and `shot_03`–`shot_10` unchanged, then ran `python -m pipeline.main`.
- **Result:**
  - `shot_01` and `shot_03`–`shot_10` reported `[cache hit]` in Stage 3 (Keyframes) and preserved their earlier file timestamps.
  - `shot_02` missed cache, executed retries/fallback, and updated `outputs/keyframes/shot_02.png` with a new timestamp.
- **Follow-Up Observation:** In Stage 4 (Moving shots), `shot_02.mp4` reported `[cache hit]` on that run; verifying downstream shot invalidation when a keyframe changes is a clear candidate for our next refinement pass.

## Experiment 3: Windows FFmpeg Filter Chain Isolation
- **Setup:** Compared `subtitles+disclosure` filter pass vs. `base-video-only` filter pass in `_export_aspect`.
- **Result:** `subtitles+disclosure` returned exit code `3221225477` on Windows, whereas `base-video-only` succeeded in ~14.3s for both aspect ratios.