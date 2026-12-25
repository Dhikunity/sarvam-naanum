import io
import wave

from naanum.stories import Caption


def add(store, *, published=True, transcript="rude original ▇▇▇", **changes):
    fields = dict(nickname="Kavin", language="hi-IN", theme="exam", title_en="Failed", summary_en="Hid it", consent_at="2026-12-26")
    s = store.add_story(**(fields | changes))
    captions = {"hi-IN": Caption("उस ▇▇▇ ने", False, True), "en-IN": Caption("That man", True, False), "ta-IN": Caption("அந்த ஆள்", True, True)}
    store.add_clip(s.id, 1, b"sound-1", transcript, "gist", captions)
    store.add_clip(s.id, 2, b"sound-2", "rude original words", "gist", captions)
    if published:
        store.teller_approves(s.id, revision=store.get(s.id).revision)
        store.publish(s.id, revision=store.get(s.id).revision)
    return s


def wav(length=2.0):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(b"\x01\x00" * int(16000 * length))
    return out.getvalue()


FINE = {"fine": 0.96, "swearing": 0.01, "insult": 0.01, "hate": 0.01, "details": 0.01}


def rough_if(word, kind="insult"):
    """Scores for a fake filter that minds only this word."""
    return lambda text: FINE | {"fine": 0.05, kind: 0.92} if word in text else FINE


def rough_word(word, gentler="", what="insult", **more):
    """105B's answer when it finds one rough word. `more` holds answers to its other questions, such as the gist."""
    return {"found": [{"word": word, "what": what, "gentler": gentler}]} | more
