"""Download ElevenLabs takes produced through the ElevenLabs connector and write
out/audio/manifest.json (same format as tts.py) so run.ps1 -SkipTts can record and render."""
import json
import sys
from pathlib import Path

import httpx
from mutagen.mp3 import MP3

HERE = Path(__file__).resolve().parent
OUT = HERE / "out" / "audio"


def main():
    urls = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for cid, url in urls.items():
        if not url.startswith("https://elevenlabsusercontent.com/"):
            sys.exit(f"unexpected host for {cid}")
        r = httpx.get(url, timeout=60, follow_redirects=False)
        r.raise_for_status()
        (OUT / f"{cid}.mp3").write_bytes(r.content)
    spec = json.loads((HERE / "narration.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in spec["steps"]] + ["outro"]
    clips = {}
    for cid in ids:
        p = OUT / f"{cid}.mp3"
        if not p.exists():
            sys.exit(f"missing clip {cid}")
        clips[cid] = {"file": f"audio/{cid}.mp3", "duration": round(MP3(p).info.length, 3)}
    manifest = {"engine": "ElevenLabs eleven_multilingual_v2, voice Daniel (onwK4e9ZLuTAKqWW03F9), via ElevenLabs connector", "clips": clips}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(len(clips), "clips,", round(sum(c["duration"] for c in clips.values()), 1), "s speech")


if __name__ == "__main__":
    main()
