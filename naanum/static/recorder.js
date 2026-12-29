// One button that records. Hold it and let go, or tap once to start and once to stop.

/** The longest anyone may speak in one go. The texts say this number too. The server allows a little more. */
export const LONGEST_SECONDS = 25;

const TAP_MS = 300;
const TYPES = ['audio/webm;codecs=opus', 'audio/mp4'];

/**
 * onState gets {phase: 'idle' | 'starting' | 'recording', mode: 'hold' | 'tap', left: seconds}.
 * onError gets 'mic_blocked', 'mic_missing', or 'mic_ready' when the permission question ended the hold.
 * onStream gets the sound while it is being recorded, and null when that ends.
 * onCancel is called when a recording that had started comes to nothing.
 */
export function createRecorder({
  button, maxSeconds, onDone, onError, onState = () => {}, onCancel = () => {}, onStream = () => {},
  devices = globalThis.navigator?.mediaDevices, MediaRecorder = globalThis.MediaRecorder,
}) {
  let phase = 'idle', mode = 'hold', held = false, pressedAt = 0, attempt = 0;
  let recorder = null, stream = null, ticking = null, startedAt = 0, pointerUsed = false;

  const left = () => Math.ceil(maxSeconds - (phase === 'recording' ? Date.now() - startedAt : 0) / 1000);
  const show = () => onState({ phase, mode, left: left() });

  function press() {
    if (phase === 'recording') return finish();
    if (phase === 'starting') return cancel();
    phase = 'starting'; mode = 'hold'; held = true; pressedAt = Date.now();
    show();
    start(++attempt);
  }

  function release() {
    if (!held) return;
    held = false;
    if (phase === 'idle') return;
    if (Date.now() - pressedAt < TAP_MS) { mode = 'tap'; show(); }
    else if (phase === 'recording') finish();
    else { cancel(); onError('mic_ready'); }
  }

  async function start(mine) {
    let opened;
    try {
      if (!devices || !MediaRecorder) throw new Error('unsupported');
      opened = await devices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (mine !== attempt || phase !== 'starting') return switchOff(opened);
      const type = TYPES.find((option) => MediaRecorder.isTypeSupported(option));
      record(new MediaRecorder(opened, type ? { mimeType: type } : {}), opened);
    } catch (error) {
      if (opened) switchOff(opened);
      if (mine !== attempt) return;
      reset();
      onCancel();
      onError(error.name === 'NotAllowedError' ? 'mic_blocked' : 'mic_missing');
    }
  }

  function record(made, opened) {
    const parts = [];
    made.addEventListener('dataavailable', (event) => { if (event.data.size) parts.push(event.data); });
    made.addEventListener('stop', () => {
      switchOff(opened);
      if (recorder === made) reset(); // the phone stopped it, for example by taking the microphone away
      if (made.discarded) return;
      onDone(new Blob(parts, { type: made.mimeType }));
    });
    made.addEventListener('error', () => cancel());
    made.start();
    recorder = made; stream = opened;
    phase = 'recording'; startedAt = Date.now();
    ticking = setInterval(() => (left() <= 0 ? finish() : show()), 250);
    show();
    onStream(opened);
  }

  function finish() {
    const made = recorder;
    reset();
    if (made.state !== 'inactive') made.stop();
  }

  function cancel() {
    const made = recorder, opened = stream, started = phase !== 'idle';
    if (made) made.discarded = true;
    reset();
    if (made && made.state !== 'inactive') made.stop();
    else if (opened) switchOff(opened);
    if (started) onCancel();
  }

  function reset() {
    attempt += 1;
    clearInterval(ticking);
    if (stream) onStream(null);
    recorder = stream = null;
    phase = 'idle'; mode = 'hold';
    show();
  }

  const switchOff = (opened) => opened.getTracks().forEach((track) => track.stop());

  const isKey = (event) => event.key === ' ' || event.key === 'Enter';
  button.addEventListener('pointerdown', (event) => {
    if (event.button !== 0) return;
    pointerUsed = true;
    button.setPointerCapture?.(event.pointerId);
    press();
  });
  button.addEventListener('pointerup', release);
  button.addEventListener('pointercancel', release);
  button.addEventListener('contextmenu', (event) => event.preventDefault());
  button.addEventListener('keydown', (event) => {
    if (!isKey(event)) return;
    event.preventDefault();
    if (!event.repeat) press();
  });
  button.addEventListener('keyup', (event) => {
    if (!isKey(event)) return;
    event.preventDefault();
    release();
  });
  button.addEventListener('blur', release);
  // Screen readers send a click with no press before it. Treat it as a tap.
  button.addEventListener('click', () => {
    if (pointerUsed) { pointerUsed = false; return; }
    press();
    release();
  });

  return { cancel, stop() { if (phase === 'recording') finish(); } };
}
