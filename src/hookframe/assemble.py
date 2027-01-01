"""Assemble a 9:16 reel from a YAML recipe."""

from __future__ import annotations

import math
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml
from PIL import Image

from hookframe.audio import micro_fade, mix_voice_and_music
from hookframe.captions import draw_karaoke_caption, group_phrases, load_words, transcribe_words
from hookframe.compositor import decode_video_frames, ease_in_out, ken_burns_frames, zoom_crop
from hookframe.ffmpeg_util import duration_seconds, extract_audio, find_ffmpeg, run


def load_recipe(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError("Recipe must be a mapping with a segments list.")
    for number, segment in enumerate(data["segments"], start=1):
        _validate_segment(segment, path.parent, number)
    data["_root"] = path.parent
    return data


def _validate_segment_file(root: Path, value: object, number: int, field: str) -> None:
    if not isinstance(value, str) or not value:
        raise ValueError(f"Segment {number} field '{field}' must be a file path.")
    path = root / value
    if not path.is_file():
        raise ValueError(f"Segment {number} field '{field}' must be an existing file: {value}")


def _validate_segment(segment: object, root: Path, number: int) -> None:
    if not isinstance(segment, dict):
        raise ValueError(f"Segment {number} must be a mapping.")

    kind = segment.get("type", "aroll")
    if kind not in ("aroll", "broll", "screens"):
        raise ValueError(f"Segment {number} field 'type' has unknown value: {kind!r}.")

    for field in ("start", "end", "duration"):
        if field not in segment:
            continue
        try:
            value = float(segment[field])
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Segment {number} field '{field}' must be a number.") from exc
        if not math.isfinite(value):
            raise ValueError(f"Segment {number} field '{field}' must be finite.")
        if field == "duration" and value <= 0:
            raise ValueError(f"Segment {number} field 'duration' must be positive.")
    if "end" in segment and float(segment["end"]) < float(segment.get("start", 0)):
        raise ValueError(f"Segment {number} field 'end' must not be before 'start'.")

    for field in ("video", "audio", "words"):
        value = segment.get(field)
        if value is not None:
            _validate_segment_file(root, value, number, field)

    if kind in ("aroll", "broll") and not segment.get("video"):
        raise ValueError(f"Segment {number} field 'video' is required for {kind} segments.")
    if not segment.get("audio") and not segment.get("video"):
        raise ValueError(f"Segment {number} needs an 'audio' file or a 'video' with sound.")

    if kind == "screens":
        images = segment.get("images")
        if not isinstance(images, list) or not images:
            raise ValueError(f"Segment {number} field 'images' must be a non-empty list.")
        for image_number, image in enumerate(images, start=1):
            _validate_segment_file(root, image, number, f"images[{image_number}]")


def _resolve(root: Path, value: str | None) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else (root / path)


def _segment_audio(segment: dict, root: Path, work: Path, index: int) -> tuple[Path, float]:
    audio = _resolve(root, segment.get("audio"))
    video = _resolve(root, segment.get("video"))
    start = float(segment.get("start", 0.0))
    if audio is None and video is not None:
        audio = work / f"seg_{index}_src.wav"
        extract_audio(video, audio, sample_rate=48000)
    if audio is None:
        raise ValueError(f"Segment {index} needs audio or a video with sound.")

    if "duration" in segment:
        duration = float(segment["duration"])
    elif "end" in segment:
        duration = float(segment["end"]) - start
    else:
        duration = duration_seconds(audio) - start

    sliced = work / f"seg_{index}.wav"

    run(
        [
            find_ffmpeg(),
            "-y",
            "-loglevel",
            "error",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{duration:.3f}",
            "-i",
            str(audio),
            "-ar",
            "48000",
            "-ac",
            "1",
            str(sliced),
        ]
    )
    return sliced, duration


def _segment_frames(segment: dict, root: Path, duration: float, width: int, height: int, fps: int) -> Iterator[Image.Image]:
    kind = segment.get("type", "aroll")
    start = float(segment.get("start", 0.0))
    if kind == "aroll":
        video = _resolve(root, segment.get("video"))
        if video is None:
            raise ValueError("aroll segments need a video path.")
        frames = decode_video_frames(video, start, duration, width, height, fps)
        push = float(segment.get("push_in", 0.0))
        count = max(1, int(round(duration * fps)))
        for i, frame in enumerate(frames):
            if push:
                p = 0.0 if count == 1 else i / (count - 1)
                frame = zoom_crop(frame, 1.0 + push * ease_in_out(p), 0.5, 0.42, width, height)
            yield frame
        return
    if kind == "broll":
        video = _resolve(root, segment.get("video"))
        if video is None:
            raise ValueError("broll segments need a video path.")
        yield from decode_video_frames(video, start, duration, width, height, fps)
        return
    if kind == "screens":
        images = segment.get("images") or []
        if not images:
            raise ValueError("screens segments need an images list.")
        paths = [_resolve(root, item) for item in images]
        slice_dur = duration / len(paths)
        target = max(1, int(round(duration * fps)))
        emitted = 0
        last = None
        for path in paths:
            for frame in ken_burns_frames(path, slice_dur, fps, width, height):
                if emitted == target:
                    return
                last = frame
                emitted += 1
                yield frame
        while emitted < target:
            emitted += 1
            yield last
        return
    raise ValueError(f"Unknown segment type: {kind}")


def assemble(recipe_path: Path, output: Path | None = None, *, keep_work: bool = False) -> Path:
    recipe = load_recipe(recipe_path)
    root: Path = recipe["_root"]
    width = int(recipe.get("width", 1080))
    height = int(recipe.get("height", 1920))
    fps = int(recipe.get("fps", 30))
    captions_on = bool(recipe.get("captions", True))
    out = output or _resolve(root, recipe.get("output", "out/reel.mp4"))
    assert out is not None
    out.parent.mkdir(parents=True, exist_ok=True)
    work = out.parent / "_hookframe_work"
    work.mkdir(parents=True, exist_ok=True)

    timeline: list[tuple[dict, float]] = []
    voice_parts = []
    words: list[dict] = []
    cursor = 0.0

    for index, segment in enumerate(recipe["segments"]):
        audio_path, duration = _segment_audio(segment, root, work, index)
        timeline.append((segment, duration))
        wav, sr = sf.read(audio_path, dtype="float32")
        voice_parts.append(micro_fade(wav, sr))
        if captions_on:
            saved = _resolve(root, segment.get("words"))
            if saved is not None:
                segment_words = load_words(saved, float(segment.get("start", 0.0)), duration)
            else:
                segment_words = transcribe_words(audio_path)
            for word in segment_words:
                words.append(
                    {
                        "word": word["word"],
                        "start": cursor + word["start"],
                        "end": cursor + word["end"],
                    }
                )
        cursor += duration

    voice = np.concatenate(voice_parts)
    voice_path = work / "voice.wav"
    sf.write(voice_path, voice, 48000)
    music = _resolve(root, recipe.get("music"))
    master = work / "master.wav"
    mix_voice_and_music(voice_path, music, master)

    phrases = group_phrases(words) if captions_on else []
    total_frames = max(1, int(round(cursor * fps)))

    cmd = [
        find_ffmpeg(),
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{width}x{height}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "pipe:0",
        "-i",
        str(master),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(fps),
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    sources = (frame for segment, duration in timeline for frame in _segment_frames(segment, root, duration, width, height, fps))
    last: Image.Image | None = None
    try:
        for i in range(total_frames):
            last = next(sources, last)
            if last is None:
                raise ValueError("Recipe produced no video frames.")
            frame = last.copy()
            if captions_on:
                draw_karaoke_caption(frame, phrases, i / fps)
            proc.stdin.write(frame.tobytes())
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    finally:
        sources.close()
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed while writing the reel")
    if not keep_work:
        shutil.rmtree(work, ignore_errors=True)
    return out
