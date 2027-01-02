import sys
import types

from hookframe.captions import clear_whisper_cache, group_phrases, transcribe_words
from hookframe.compositor import ease_in_out


def test_group_phrases_keeps_short_chunks():
    words = [
        {"word": "Stop", "start": 0.0, "end": 0.2},
        {"word": "guessing", "start": 0.2, "end": 0.5},
        {"word": "your", "start": 0.5, "end": 0.7},
        {"word": "rate.", "start": 0.7, "end": 1.0},
    ]
    phrases = group_phrases(words)
    assert len(phrases) == 2
    assert [w["word"] for w in phrases[0]["words"]] == ["Stop", "guessing", "your"]
    assert phrases[1]["words"][0]["word"] == "rate."


def test_ease_in_out_endpoints():
    assert ease_in_out(0) == 0
    assert ease_in_out(1) == 1
    assert 0 < ease_in_out(0.5) < 1


def test_transcribe_words_loads_the_model_once(monkeypatch, tmp_path):
    loads = {"count": 0}

    class FakeWord:
        word = " hi "
        start = 0.0
        end = 0.4

    class FakeSegment:
        words = [FakeWord()]

    class FakeModel:
        def __init__(self, model_size, device, compute_type):
            loads["count"] += 1

        def transcribe(self, audio, word_timestamps=True):
            return [FakeSegment()], None

    fake_module = types.ModuleType("faster_whisper")
    fake_module.WhisperModel = FakeModel
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_module)
    monkeypatch.setattr("hookframe.captions.find_ffmpeg", lambda: "ffmpeg")

    class FakeResult:
        stdout = b"\x00\x00\x00\x00"

    monkeypatch.setattr("hookframe.captions.subprocess.run", lambda *args, **kwargs: FakeResult())

    clear_whisper_cache()
    first = tmp_path / "one.wav"
    second = tmp_path / "two.wav"
    first.write_bytes(b"a")
    second.write_bytes(b"b")
    words_one = transcribe_words(first)
    words_two = transcribe_words(second)
    clear_whisper_cache()

    assert loads["count"] == 1
    assert words_one == [{"word": "hi", "start": 0.0, "end": 0.4}]
    assert words_two == words_one
