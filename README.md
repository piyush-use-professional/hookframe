[![CI](https://github.com/piyush-use-professional/hookframe/actions/workflows/ci.yml/badge.svg)](https://github.com/piyush-use-professional/hookframe/actions/workflows/ci.yml)

# Hookframe

Hookframe turns a short talking-head clip into a vertical promo reel: hook, product proof, and a closing call to action.

The sample below is the original Mike reel for Zyntra's free brand-deal rate calculator. It shows the format Hookframe is built for. Its title cards and overlays are not part of Hookframe yet, so the included recipe renders a simpler cut of the same footage and voice.

![Mike original reel preview](examples/mike-brand-deal-rate/media/preview.gif)

**Watch the full original reel:** [mike-original-reel.mp4](examples/mike-brand-deal-rate/media/mike-original-reel.mp4) · [release download](https://github.com/piyush-use-professional/hookframe/releases/download/v0.1.0/mike-original-reel.mp4)

The source talking-head clip, before captions and product cuts, is here: [mike-gemini-talking-head.mp4](examples/mike-brand-deal-rate/media/mike-gemini-talking-head.mp4)

## What you get

A finished Hookframe reel is a 1080x1920, 30fps MP4 with:

- A talking-head hook and CTA, kept in lip sync with the presenter's voice
- Product B-roll from the real app or website
- Short karaoke captions in the safe zone above the bottom third
- Optional background music, ducked under speech

The Mike sample runs about 27 seconds. It opens on camera, cuts to the rate problem and the calculator result, then returns for the comment CTA.

## Install

You need Python 3.10+ and [ffmpeg](https://ffmpeg.org/) on your PATH.

```bash
git clone https://github.com/piyush-use-professional/hookframe.git
cd hookframe
python -m pip install -e .
hookframe doctor
```

Optional extras:

```bash
python -m pip install -e ".[voice,transcribe]"
```

Voice cloning uses Chatterbox. Captions use faster-whisper. Music generation uses a local ACE-Step 1.5 install pointed to by `HOOKFRAME_ACESTEP_ROOT`.

## Try the sample

The base install is enough to render the included sample:

```bash
hookframe assemble --config examples/mike-brand-deal-rate/reel.yaml
```

The result is written to `examples/mike-brand-deal-rate/out/mike-reel.mp4`.

## Make your own

1. Generate or film a 9:16 talking-head clip.
2. Save a clean voice reference WAV for the presenter.
3. Write the middle narration as one line per beat.
4. Capture the product UI.
5. Assemble from a recipe.

```bash
hookframe revoice --clip clips/talking-head.mp4 --voice-ref audio/voice.wav --out audio/talking-head-vc.wav
hookframe speak --script script.txt --voice-ref audio/voice.wav --out audio/body.wav
hookframe assemble --config reel.yaml
```

See [docs/pipeline.md](docs/pipeline.md) for the recipe format and the full six-step flow.

## Commands

| Command | What it does |
| --- | --- |
| `hookframe doctor` | Check ffmpeg and optional model installs |
| `hookframe probe <file>` | Print duration, size, and codecs |
| `hookframe preview <video>` | Extract a still frame |
| `hookframe revoice` | Put the presenter's voice on a talking-head clip |
| `hookframe speak` | Generate body narration in that same voice |
| `hookframe music` | Generate an instrumental bed with ACE-Step |
| `hookframe assemble` | Render the final 9:16 reel from YAML |

## Sample files

| File | What it is |
| --- | --- |
| `examples/mike-brand-deal-rate/media/mike-original-reel.mp4` | Finished Mike reel, the reference output |
| `examples/mike-brand-deal-rate/media/mike-gemini-talking-head.mp4` | Original 10-second talking-head source |
| `examples/mike-brand-deal-rate/media/preview.gif` | Short preview of the finished reel |
| `examples/mike-brand-deal-rate/media/calculator-screen.mp4` | Screen recording of the product |
| `examples/mike-brand-deal-rate/media/*-voice.m4a` | Voice tracks for the talking head and the narration |
| `examples/mike-brand-deal-rate/media/*-words.json` | Saved caption timings |
| `examples/mike-brand-deal-rate/script.txt` | Narration script, one line per beat |
| `examples/mike-brand-deal-rate/reel.yaml` | Recipe for the full hook, product, and CTA reel |

## Responsible use

Only clone a voice or use a person's likeness when it is yours or you have their permission. Label AI-generated presenters where the platform you post to requires it.

## Contributing

Bug reports, new recipes, and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. Poppins fonts are included under the SIL Open Font License.
