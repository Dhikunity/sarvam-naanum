import io
import subprocess
import wave

import pytest

from naanum.audio import BadAudio, seconds, to_mp3, to_wav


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
