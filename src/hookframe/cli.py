"""Hookframe command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from hookframe import __version__
from hookframe.assemble import assemble
from hookframe.ffmpeg_util import extract_frame, find_ffmpeg, probe


def cmd_doctor(_: argparse.Namespace) -> int:
    print(f"hookframe {__version__}")
    try:
        print(f"ffmpeg: {find_ffmpeg()}")
    except FileNotFoundError as exc:
        print(exc)
        return 1
    for name in ("torch", "chatterbox", "faster_whisper"):
        try:
            __import__(name)
            print(f"{name}: installed")
        except Exception:
            print(f"{name}: not installed (optional)")
    return 0


def cmd_probe(args: argparse.Namespace) -> int:
    print(json.dumps(probe(Path(args.path)), indent=2))
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    extract_frame(Path(args.video), Path(args.out), at=args.at)
    print(args.out)
    return 0


def cmd_revoice(args: argparse.Namespace) -> int:
    from hookframe.voice import revoice_clip

    out = Path(args.out)
    revoice_clip(Path(args.clip), Path(args.voice_ref), out, out.parent / "_voice_work")
    print(out)
    return 0


def cmd_speak(args: argparse.Namespace) -> int:
    from hookframe.voice import speak_lines

    lines = [line.strip() for line in Path(args.script).read_text(encoding="utf-8").splitlines() if line.strip()]
    out = Path(args.out)
    speak_lines(lines, Path(args.voice_ref), out, out.parent / "_speak_work")
    print(out)
    return 0


def cmd_music(args: argparse.Namespace) -> int:
    from hookframe.music import generate_bed

    generate_bed(
        Path(args.out),
        duration=args.duration,
        caption=args.caption,
        bpm=args.bpm,
        keyscale=args.key,
        seed=args.seed,
    )
    print(args.out)
    return 0


def cmd_assemble(args: argparse.Namespace) -> int:
    out = assemble(Path(args.config), Path(args.out) if args.out else None, keep_work=args.keep_work)
    print(out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hookframe", description="Build vertical creator promo reels.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="Check ffmpeg and optional model installs")
    doctor.set_defaults(func=cmd_doctor)

    probe_p = sub.add_parser("probe", help="Print media metadata")
    probe_p.add_argument("path")
    probe_p.set_defaults(func=cmd_probe)

    preview = sub.add_parser("preview", help="Extract a still frame")
    preview.add_argument("video")
    preview.add_argument("--at", type=float, default=1.0)
    preview.add_argument("--out", default="preview.jpg")
    preview.set_defaults(func=cmd_preview)

    revoice = sub.add_parser("revoice", help="Clone a voice onto a talking-head clip")
    revoice.add_argument("--clip", required=True)
    revoice.add_argument("--voice-ref", required=True)
    revoice.add_argument("--out", required=True)
    revoice.set_defaults(func=cmd_revoice)

    speak = sub.add_parser("speak", help="Generate body narration from a line-per-beat script")
    speak.add_argument("--script", required=True)
    speak.add_argument("--voice-ref", required=True)
    speak.add_argument("--out", required=True)
    speak.set_defaults(func=cmd_speak)

    music = sub.add_parser("music", help="Generate an instrumental bed with ACE-Step")
    music.add_argument("--out", required=True)
    music.add_argument("--duration", type=float, required=True)
    music.add_argument("--caption", default="modern upbeat creator reel instrumental, clean mix, no vocals")
    music.add_argument("--bpm", type=int, default=108)
    music.add_argument("--key", default="C major")
    music.add_argument("--seed", type=int, default=4242)
    music.set_defaults(func=cmd_music)

    assemble_p = sub.add_parser("assemble", help="Render a reel from a YAML recipe")
    assemble_p.add_argument("--config", required=True)
    assemble_p.add_argument("--out")
    assemble_p.add_argument("--keep-work", action="store_true", help="Keep the temporary _hookframe_work folder")
    assemble_p.set_defaults(func=cmd_assemble)
    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        code = args.func(args)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    raise SystemExit(code)
