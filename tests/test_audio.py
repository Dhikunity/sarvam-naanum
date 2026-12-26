import io
import subprocess
import wave
from array import array

import pytest

from naanum.audio import BadAudio, beep, beginning, seconds, to_mp3, to_wav


def tone(length, path, *codec):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=d={length}", *codec, str(path)], check=True)
    return path.read_bytes()


@pytest.mark.parametrize("name,codec", [("a.webm", ["-c:a", "libopus"]), ("a.mp4", ["-c:a", "aac"]), ("a.wav", [])])
def test_phone_and_browser_recordings_become_16khz_mono(tmp_path, name, codec):
    wav = to_wav(tone(2, tmp_path / name, *codec))
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
    assert seconds(wav) == pytest.approx(2, abs=0.1)


@pytest.mark.parametrize("data", [b"", b"not audio", b"\x00" * 5000])
def test_unreadable_audio_is_refused(data):
    with pytest.raises(BadAudio):
        to_wav(data)


def test_an_upload_cannot_make_us_read_other_files(tmp_path):
    secret = tmp_path / "secret.wav"
    tone(1, secret)
    for playlist in (f"ffconcat version 1.0\nfile '{secret}'\n", f"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\n{secret}\n#EXT-X-ENDLIST\n"):
        with pytest.raises(BadAudio):
            to_wav(playlist.encode())


def test_a_very_long_recording_is_not_fully_decoded(tmp_path):
    assert 30 < seconds(to_wav(tone(300, tmp_path / "long.webm", "-c:a", "libopus"))) < 33


def test_kept_recordings_are_small_and_play_everywhere(tmp_path):
    wav = to_wav(tone(2, tmp_path / "a.wav"))
    mp3 = to_mp3(wav)
    assert len(mp3) < len(wav) and seconds(to_wav(mp3)) == pytest.approx(2, abs=0.1)


def samples(wav):
    with wave.open(io.BytesIO(wav)) as w:
        return array("h", w.readframes(w.getnframes()))


def test_beep_replaces_only_that_part_and_keeps_the_length(tmp_path):
    wav = to_wav(tone(2, tmp_path / "a.wav"))
    kept = bytes(wav)
    beeped = beep(wav, [(0.5, 1.0)])
    before, after = samples(wav), samples(beeped)
    assert len(before) == len(after) and wav == kept
    assert before[:8000] == after[:8000] and before[16000:] == after[16000:]
    # The voice under the beep is gone, not just covered: the same beep comes out whatever was said.
    silent = beep(to_wav(tone(2, tmp_path / "b.wav", "-af", "volume=0")), [(0.5, 1.0)])
    assert after[8000:16000] == samples(silent)[8000:16000] and max(after[8000:16000]) > 3000


def test_beeps_at_the_very_edges(tmp_path):
    wav = to_wav(tone(1, tmp_path / "a.wav"))
    assert len(samples(beep(wav, [(0.0, 0.2), (0.9, 99)]))) == len(samples(wav))


def test_a_recording_that_comes_with_a_picture_still_works_but_only_its_sound_is_opened(tmp_path, monkeypatch):
    film = tmp_path / "film.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=1:s=64x64", "-f", "lavfi", "-i", "sine=d=1", "-c:v", "mpeg4", "-c:a", "aac",
                    str(film)], check=True)
    assert seconds(to_wav(film.read_bytes())) == pytest.approx(1, abs=0.1)
    with pytest.raises(BadAudio):  # a kind of sound no phone records, so nobody needs us to open it
        to_wav(tone(1, tmp_path / "odd.mkv", "-c:a", "wmav2"))


def test_the_program_that_opens_recordings_is_not_given_our_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "a secret")
    monkeypatch.setenv("ADMIN_PASSWORD", "another secret")
    given, run = [], subprocess.run
    recording = tone(1, tmp_path / "a.wav")
    monkeypatch.setattr("naanum.audio.subprocess.run", lambda *a, **more: given.append(more.get("env")) or run(*a, **more))
    beginning(to_mp3(to_wav(recording)))
    assert len(given) == 3 and all(env is not None and set(env) <= {"PATH"} for env in given)
