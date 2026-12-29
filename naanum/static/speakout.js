// Hold the button, say what you feel, let go. While someone speaks the whole screen is theirs.
// The voice then goes to the page where it is posted. It doesn't leave the phone before that.

import { carry } from './held.js';
import { createKolam } from './motion.js';
import { createRecorder, LONGEST_SECONDS } from './recorder.js';

const INSIDE = `
  <p class="asked-about"></p>
  <div class="stage"><svg class="kolam" viewBox="-200 -200 400 400" aria-hidden="true"></svg><b class="count" aria-hidden="true"></b></div>
  <p class="now" role="status"></p>
  <p class="hint"></p>
  <p class="careful"></p>
  <div class="row"><button class="plain round cancel"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button><button class="plain round write"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 6.5h17v11h-17zM7.5 10.2h.01M12 10.2h.01M16.5 10.2h.01M8.5 14h7"/></svg></button></div>`;

/** `onStart` quiets the page. `onError` gets a reason the page can say. */
export function createSpeakOut({ say, onStart, onError }) {
  const screen = Object.assign(document.createElement('div'), { className: 'speaking', hidden: true, innerHTML: INSIDE });
  document.body.append(screen);
  const part = (name) => screen.querySelector(name);
  const pattern = createKolam(part('.kolam'), screen);
  let active = null; // {recorder, place} of the button in use
  const tell = (phase) => dispatchEvent(new CustomEvent('speaking', { detail: phase }));

  function show(button, { phase, mode, left }) {
    const open = phase !== 'idle', opening = open && screen.hidden, recording = phase === 'recording';
    screen.hidden = !open;
    screen.dataset.mode = mode;
    document.body.classList.toggle('speaking-now', open);
    button.classList.toggle('recording', open);
    if (opening) pattern.begin();
    if (!open) return;
    part('.asked-about').textContent = active.place().title;
    part('.count').textContent = recording ? left : '';
    if (part('.now').textContent !== say(recording ? 'speak_now' : 'starting')) part('.now').textContent = say(recording ? 'speak_now' : 'starting');
    part('.hint').textContent = say(mode === 'tap' ? 'tap_to_stop' : 'let_go');
    part('.careful').textContent = say('first_needed');
    for (const [name, text] of [['.cancel', 'discard'], ['.write', 'type_instead']]) { part(name).title = say(text); part(name).setAttribute('aria-label', say(text)); }
  }

  // Anywhere on the screen ends a recording that was started with one tap.
  screen.addEventListener('click', (event) => { if (!event.target.closest('button') && screen.dataset.mode === 'tap') active?.recorder.stop(); });
  part('.cancel').addEventListener('click', () => active?.recorder.cancel());
  part('.write').addEventListener('click', () => {
    const { href, onWrite } = active.place();
    active.recorder.cancel();
    if (onWrite) onWrite(); else location.assign(`${href}&write=1`);
  });

  return {
    cancel: () => active?.recorder.cancel(),
    isOpen: () => !screen.hidden,
    /** `place` says where the voice goes when someone uses this button: {title, href}, or {title, onBlob, onWrite} to stay on this page. */
    attach(button, place) {
      const recorder = createRecorder({
        button, maxSeconds: LONGEST_SECONDS,
        onState(state) {
          if (state.phase === 'starting' && button !== active?.button) active = { button, recorder, place };
          if (state.phase === 'starting') onStart();
          show(button, state);
          tell(state.phase);
        },
        onStream: (stream) => screen.dispatchEvent(new CustomEvent('voice', { detail: stream })),
        onCancel: () => tell('cancelled'),
        async onDone(blob) {
          const { href, onBlob } = place();
          if (onBlob) return onBlob(blob);
          try { await carry(blob); } catch { return onError('mic_missing'); }
          location.assign(`${href}&said=1`);
        },
        onError(code) { if (code === 'mic_ready' || place().onBlob) onError(code); else location.assign(`${place().href}&write=${code}`); },
      });
    },
  };
}
