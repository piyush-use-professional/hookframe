"""Word timelines and karaoke caption drawing."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from hookframe.ffmpeg_util import find_ffmpeg

PACKAGE_FONTS = Path(__file__).resolve().parent / "fonts"


def font_path(name: str) -> str:
    candidate = PACKAGE_FONTS / name
    if candidate.exists():
        return str(candidate)
    fallback = Path("C:/Windows/Fonts/segoeuib.ttf")
    if fallback.exists():
        return str(fallback)
    return ""


def load_font(name: str, size: int) -> ImageFont.ImageFont:
    path = font_path(name)
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def group_phrases(words: list[dict], max_words: int = 3) -> list[dict]:
    phrases: list[dict] = []
    buf: list[dict] = []
    for word in words:
        buf.append(word)
        ends = str(word["word"]).endswith((".", ",", "?", "!"))
        long_word = len(str(word["word"])) >= 14
        if len(buf) >= max_words or long_word or (ends and len(buf) >= 2):
            phrases.append({"start": buf[0]["start"], "end": buf[-1]["end"], "words": buf})
            buf = []
    if buf:
        phrases.append({"start": buf[0]["start"], "end": buf[-1]["end"], "words": buf})
    for i in range(len(phrases) - 1):
        gap = phrases[i + 1]["start"] - phrases[i]["end"]
        if gap < 0.25:
            phrases[i]["end"] = phrases[i + 1]["start"] - 0.01
    return phrases


_WHISPER_MODELS: dict[tuple[str, str, str], object] = {}


def clear_whisper_cache() -> None:
    """Drop cached Whisper models. Tests use this between cases."""
    _WHISPER_MODELS.clear()


def _whisper_model(model_size: str):
    try:
        import torch  # optional; loads CUDA DLLs before faster-whisper
    except ImportError:
        torch = None
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            'Captions need faster-whisper. Run: pip install -e ".[transcribe]", '
            "or set captions: false in the recipe."
        ) from exc

    device = "cuda" if torch is not None and torch.cuda.is_available() else "cpu"
    compute = "float16" if device == "cuda" else "int8"
    key = (model_size, device, compute)
    model = _WHISPER_MODELS.get(key)
    if model is None:
        model = WhisperModel(model_size, device=device, compute_type=compute)
        _WHISPER_MODELS[key] = model
    return model


def transcribe_words(audio_path: Path, model_size: str = "small") -> list[dict]:
    model = _whisper_model(model_size)
    # Decode with ffmpeg so transcription does not depend on the installed PyAV version.
    pcm = subprocess.run(
        [find_ffmpeg(), "-loglevel", "error", "-i", str(audio_path), "-f", "f32le", "-ac", "1", "-ar", "16000", "pipe:1"],
        check=True,
        capture_output=True,
    ).stdout
    segments, _ = model.transcribe(np.frombuffer(pcm, dtype=np.float32), word_timestamps=True)
    words: list[dict] = []
    for segment in segments:
        for word in segment.words or []:
            words.append(
                {
                    "word": word.word.strip(),
                    "start": round(float(word.start), 3),
                    "end": round(float(word.end), 3),
                }
            )
    return words


def load_words(path: Path, start: float, duration: float) -> list[dict]:
    """Read a saved word timeline and return the slice for one segment."""
    words = json.loads(path.read_text(encoding="utf-8"))
    end = start + duration
    return [
        {
            "word": str(word["word"]),
            "start": float(word["start"]) - start,
            "end": min(float(word["end"]), end) - start,
        }
        for word in words
        if start <= float(word["start"]) < end
    ]


def draw_karaoke_caption(
    canvas: Image.Image,
    phrases: list[dict],
    t: float,
    accent: tuple[int, int, int] = (242, 84, 45),
    y: int = 1265,
) -> None:
    active = None
    for phrase in phrases:
        if phrase["start"] - 0.04 <= t <= phrase["end"] + 0.05:
            active = phrase
            break
    if not active:
        return

    width, height = canvas.size
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    words = active["words"]
    font = load_font("Poppins-ExtraBold.ttf", 56)
    space = 18
    widths = [draw.textbbox((0, 0), w["word"], font=font)[2] for w in words]
    total = sum(widths) + space * (len(words) - 1)
    if total > 920:
        font = load_font("Poppins-ExtraBold.ttf", 46)
        widths = [draw.textbbox((0, 0), w["word"], font=font)[2] for w in words]
        total = sum(widths) + space * (len(words) - 1)

    pad_x, pill_h = 34, 92
    pill_w = total + pad_x * 2
    x0 = (width - pill_w) // 2
    y0 = y
    draw.rounded_rectangle([x0 + 3, y0 + 8, x0 + pill_w + 3, y0 + pill_h + 8], radius=26, fill=(0, 0, 0, 95))
    draw.rounded_rectangle([x0, y0, x0 + pill_w, y0 + pill_h], radius=26, fill=(16, 20, 32, 222))

    cursor = x0 + pad_x
    for idx, word in enumerate(words):
        is_active = word["start"] - 0.03 <= t <= word["end"] + 0.06
        if is_active:
            draw.rounded_rectangle(
                [cursor - 10, y0 + 10, cursor + widths[idx] + 10, y0 + pill_h - 10],
                radius=14,
                fill=(*accent, 245),
            )
            draw.text((cursor, y0 + 12), word["word"], font=font, fill=(255, 255, 255, 255))
        else:
            draw.text((cursor, y0 + 12), word["word"], font=font, fill=(235, 238, 245, 245))
        cursor += widths[idx] + space

    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB"))
