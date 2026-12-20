"""Stage 2a: synthesize one ElevenLabs narration clip per step and record its exact duration.

Needs ELEVENLABS_API_KEY in the environment or video-pipeline/.elevenlabs.key (never commit or paste it).
Optional: ELEVENLABS_VOICE_ID (default George), ELEVENLABS_MODEL (default eleven_multilingual_v2).
Writes out/audio/<id>.mp3 and out/audio/manifest.json. Existing clips are reused, so a rerun
spends no credits unless narration.json text changed (the text hash is part of the filename check).
"""

import hashlib
import json
import os
import sys
from pathlib import Path

import httpx
from mutagen.mp3 import MP3

HERE = Path(__file__).resolve().parent
OUT = HERE / "out" / "audio"
API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzb"  # "George", a premade ElevenLabs voice
DEFAULT_MODEL = "eleven_multilingual_v2"


def clips(spec):
    yield from ((s["id"], s["voice"]) for s in spec["steps"])
    yield "outro", spec["outro_voice"]


def main():
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    keyfile = HERE / ".elevenlabs.key"  # local only, ignored by Git
    if not key and keyfile.exists():
        key = keyfile.read_text(encoding="utf-8").strip()
    if not key:
        sys.exit(f"No ElevenLabs key. Put it in {keyfile} (one line) or set ELEVENLABS_API_KEY, then rerun.")
    voice = os.environ.get("ELEVENLABS_VOICE_ID", DEFAULT_VOICE).strip()
    model = os.environ.get("ELEVENLABS_MODEL", DEFAULT_MODEL).strip()
    spec = json.loads((HERE / "narration.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    old = {}
    mpath = OUT / "manifest.json"
    if mpath.exists():
        old = json.loads(mpath.read_text(encoding="utf-8")).get("clips", {})

    manifest = {"engine": f"ElevenLabs {model} voice {voice}", "clips": {}}
    chars = 0
    with httpx.Client(timeout=90, headers={"xi-api-key": key}) as http:
        items = list(clips(spec))
        for i, (cid, text) in enumerate(items):
            digest = hashlib.sha256(f"{voice}|{model}|{text}".encode()).hexdigest()[:16]
            path = OUT / f"{cid}.mp3"
            if not (path.exists() and old.get(cid, {}).get("hash") == digest):
                body = {
                    "text": text,
                    "model_id": model,
                    "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.25, "use_speaker_boost": True},
                    # Neighbouring lines keep intonation continuous across separate clips.
                    "previous_text": items[i - 1][1] if i else None,
                    "next_text": items[i + 1][1] if i + 1 < len(items) else None,
                }
                r = http.post(API.format(voice=voice), params={"output_format": "mp3_44100_128"}, json=body)
                if r.status_code != 200:
                    detail = r.text[:300].replace(key, "***")
                    sys.exit(f"ElevenLabs refused clip {cid}: HTTP {r.status_code} {detail}")
                path.write_bytes(r.content)
                chars += len(text)
                print("generated", cid, flush=True)
            manifest["clips"][cid] = {
                "file": "audio/" + path.name,
                "duration": round(MP3(path).info.length, 3),
                "hash": digest,
            }
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    total = sum(c["duration"] for c in manifest["clips"].values())
    print(f"{manifest['engine']}: {len(manifest['clips'])} clips, {total:.1f}s speech, {chars} new characters billed")


if __name__ == "__main__":
    main()
