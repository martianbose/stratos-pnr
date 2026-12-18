from __future__ import annotations

from pathlib import Path
import struct
import wave


def render_play_mp4(play_name: str, out_path: str | Path, frames: int = 12) -> Path:
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Write a minimal playable placeholder container header for deterministic offline tests
    payload = f"STRATOS_CLIP:{play_name}:FRAMES={frames}".encode("utf-8")
    target.write_bytes(b"\x00\x00\x00\x18ftypmp42" + payload)
    return target
