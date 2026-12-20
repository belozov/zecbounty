# Demo video pipeline

Automated narrated demo of the simulated ZecBounty flow, rendered to `video-pipeline/final_demo.mp4` (1920×1080, H.264 + AAC).

| Stage | File | Output |
| --- | --- | --- |
| Script | `video-pipeline/narration.json` | 22 steps: caption for the lower third and one spoken line each, plus an outro line |
| Voice | `video-pipeline/tts.py` (API key) or `video-pipeline/fetch_audio.py` (takes made with the ElevenLabs connector) | `out/audio/<step>.mp3` and `out/audio/manifest.json` with exact durations |
| Recording | `frontend/video/pipeline.spec.ts` | `out/recording.webm` and `out/events.json` (step start/end, timestamps and x, y, w, h of every click, field and focused result) |
| Edit | `video-pipeline/remotion` | Gradient background, rounded browser frame with shadow, eased zoom and pan to the logged coordinates, cursor and click ripple, animated lower-third per step, 2 s intro and outro |

Each recorded step waits until its narration clip has finished (plus 0.35 s), so audio and picture stay in sync. The browser renders a 1440×810 CSS viewport at 4/3 device scale, so the video is 1920×1080 with readable text; event coordinates are stored in video pixels.

## Run (Windows PowerShell)

```powershell
# Voice with an API key (key stays local, ignored by Git):
notepad $env:USERPROFILE\ZecBounty\video-pipeline\.elevenlabs.key
powershell -ExecutionPolicy Bypass -File video-pipeline\run.ps1

# Voice already in out\audio (for example from fetch_audio.py):
powershell -ExecutionPolicy Bypass -File video-pipeline\run.ps1 -SkipTts
```

`run.ps1` starts the simulation site if needed, records with Playwright and Chrome, copies the media into `remotion/public` and renders. Remotion downloads its own headless Chrome on first use. Preview and tweak the edit with `npm run studio` in `video-pipeline/remotion`.

Every frame carries a "Simulation · test coins" label; narration states where testnet behaviour differs. ElevenLabs bills characters (about 1,900 for the current script). Remotion is free for individuals and small teams; check its license for larger companies.
