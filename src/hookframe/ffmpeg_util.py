"""ffmpeg helpers used across the Hookframe pipeline."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path


def find_ffmpeg() -> str:
    env = os.environ.get("HOOKFRAME_FFMPEG")
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise FileNotFoundError(
        "ffmpeg was not found. Install ffmpeg and make sure it is on PATH, "
        "or set HOOKFRAME_FFMPEG to the ffmpeg executable."
    )


def find_ffprobe() -> str:
    ffmpeg = Path(find_ffmpeg())
    probe = ffmpeg.with_name("ffprobe.exe" if ffmpeg.suffix.lower() == ".exe" else "ffprobe")
    if probe.exists():
        return str(probe)
    found = shutil.which("ffprobe")
    if found:
        return found
    raise FileNotFoundError("ffprobe was not found next to ffmpeg or on PATH.")


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(args, capture_output=True, text=True)
    if check and result.returncode:
        message = f"{Path(args[0]).name} exited with code {result.returncode}"
        tail = "\n".join(result.stderr.rstrip().splitlines()[-10:])
        raise RuntimeError(f"{message}: {tail}" if tail else message)
    return result


def probe(path: Path) -> dict:
    cmd = [
        find_ffprobe(),
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-of",
        "json",
        str(path),
    ]
    result = run(cmd)
    return json.loads(result.stdout)


def duration_seconds(path: Path) -> float:
    info = probe(path)
    return float(info["format"]["duration"])


def extract_audio(src: Path, dst: Path, sample_rate: int = 24000) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            find_ffmpeg(),
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            str(sample_rate),
            "-ac",
            "1",
            str(dst),
        ]
    )
    return dst


def extract_frame(src: Path, dst: Path, at: float = 1.0) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            find_ffmpeg(),
            "-y",
            "-loglevel",
            "error",
            "-ss",
            f"{at:.3f}",
            "-i",
            str(src),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(dst),
        ]
    )
    return dst
