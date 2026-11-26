# Narrative, Visual, Audio & Audience Design Log

## Story & Creative Intent
- **Title:** *Morning Steps to the Market*
- **Language & Subtitles:** Amharic narration source (`am`) with English subtitles (`en`) planned in `storyboard.json` and `outputs/final/subtitles.srt`.
- **Audience & Emotion:** Ethiopian family members and diaspora relatives; aimed at evoking warm nostalgia, quiet pride, and gratitude for everyday morning heritage.
- **Visual & Audio Direction:** Warm ochre/terracotta heritage aesthetic, silver-haired grandmother in a white cotton netela with woven market basket, gentle krar/acoustic background score ducked under narration, and an explicit AI disclosure notice.

## Honest Build Status for Current Review Rounds
Because external API keys were not configured yet and FFmpeg fell back to `base-video-only` on the subtitle/drawtext pass, current reviewers evaluated a build with **placeholder narration audio**, **local fallback visuals**, and **unburned subtitles** (alongside `narration_full.wav` / `mixed_audio.wav` for audio checks).

## Audience Testing — Round 1 (Audio / Radio Cut Check)
*Focus: Pacing, music-to-narration balance, and emotional tone using audio artifacts (`outputs/final/narration_full.wav`, `outputs/final/mixed_audio.wav`, `outputs/audio/score.wav`).*

1. **Reviewer 1 (Family / Heritage Listener):**
   - *Feedback:* Pacing feels calm and unhurried, matching a morning walk, though placeholder audio makes vocal warmth and Amharic cadence impossible to judge yet.
   - *Action Taken:* Keep the 72 BPM calm instrumental direction and plan to replace placeholder `.wav` files with real TTS narration in the next pass.
2. **Reviewer 2 (Technical Peer):**
   - *Feedback:* Music ducking and loudness normalization (`-14 LUFS`) kept the track from overpowering the narration track during testing.
   - *Action Taken:* Documented audio mix parameters in `assemble.py` and flagged real voice synthesis as a priority before final submission.
3. **Reviewer 3 (General Viewer):**
   - *Feedback:* Without spoken words or visual cues, the audio-only check is abstract—helpful for timing/ducking, but needs real narration and visuals to tell the story.
   - *Action Taken:* Noted in `DESIGN.md` and `report/technical-report.md` that Round 1 was an early technical/audio-timing check rather than a finished voice cut.

## Audience Testing — Round 2 (Near-Final 9:16 & 16:9 Cut Review)
*Focus: Framing, aspect ratios (`1080x1920` and `1920x1080`), duration (`74.5s`), and clarity of current limitations.*

1. **Reviewer 1 (Mobile / Vertical Viewer — `final_vertical_9x16.mp4`):**
   - *Feedback:* The `1080x1920` vertical file plays cleanly at `74.5s` with H.264/AAC compatibility, but missing burned-in English subtitles and placeholder audio limit storytelling impact.
   - *Action Taken:* Documented the FFmpeg `3221225477` subtitle filter fallback and `subtitles.srt` artifact in `FAILURES.md` and the technical report.
2. **Reviewer 2 (Desktop / Horizontal Viewer — `final_horizontal_16x9.mp4`):**
   - *Feedback:* The `1920x1080` horizontal export is properly padded/scaled at `74.5s`, and the modular per-shot structure makes targeted updates straightforward.
   - *Action Taken:* Verified single-shot cache regeneration on `shot_02` and planned a follow-up pass to fix subtitle burning and real media generation.
3. **Reviewer 3 (Project / Ethics Reviewer):**
   - *Feedback:* Transparently disclosing AI assistance and current fallback limitations builds trust; make sure the public post also enables the platform AI disclosure toggle.
   - *Action Taken:* Included `ai_disclosure_text` in `storyboard.json` and set an explicit checklist item to toggle platform AI disclosure ON when publishing.