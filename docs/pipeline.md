# Pipeline

Hookframe builds a vertical promo reel in six steps.

1. **Talking-head clip.** Generate a 9:16 clip of the presenter. A 10-second generator limit is fine: split the clip into a hook and a closing CTA.
2. **Voice lock.** Run `hookframe revoice` so the presenter's real voice sits on the generated mouth timing.
3. **Body narration.** Write the middle as short lines, then run `hookframe speak`. This covers the product demo after the generator's clip limit.
4. **Product B-roll.** Capture the app or site as a screen recording, or as tall screenshots that Hookframe can pan with a slow Ken Burns move.
5. **Music.** Optionally run `hookframe music` and duck the bed under the voice during assembly.
6. **Assemble.** `hookframe assemble --config reel.yaml` renders a constant 30fps 1080x1920 MP4. Captions stay above the bottom third so platform UI does not cover them. The temporary `_hookframe_work` folder next to the output file is removed after a successful render; pass `--keep-work` to keep it for debugging.

## Recipe shape

```yaml
output: out/reel.mp4
captions: true
music: audio/bed.wav
segments:
  - type: aroll
    video: clips/talking-head.mp4
    audio: audio/talking-head-vc.wav
    start: 0.40
    end: 5.20
    push_in: 0.06
  - type: screens
    images:
      - ui/hero.png
      - ui/result.png
    audio: audio/body.wav
  - type: aroll
    video: clips/talking-head.mp4
    audio: audio/talking-head-vc.wav
    start: 5.80
    end: 8.90
```

Segment types:

- `aroll` — talking-head video, optional push-in
- `broll` — screen recording
- `screens` — one or more tall UI captures, split evenly across the segment audio

Hookframe checks every segment before it starts rendering. File paths are relative
to the recipe unless absolute. Errors identify the segment (starting at 1) and the
field to correct. Use finite numbers for timings, a positive `duration`, and an
`end` no earlier than `start`.

If `audio` is omitted, Hookframe pulls sound from the segment video.

A segment can also set `words` to a JSON file of caption timings, as a list of `{"word", "start", "end"}` entries measured from the start of that segment's audio. Without `words`, Hookframe transcribes the audio with faster-whisper.
