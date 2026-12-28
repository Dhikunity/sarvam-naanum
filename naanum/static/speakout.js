// Hold the button, say what you feel, let go. While someone speaks the whole screen is theirs.
// The voice then goes to the page where it is posted. It doesn't leave the phone before that.

import { carry } from './held.js';
import { createKolam } from './motion.js';
import { createRecorder } from './recorder.js';

const INSIDE = `
  <p class="asked-about"></p>
  <div class="stage"><svg class="kolam" viewBox="-200 -200 400 400" aria-hidden="true"></svg><b class="count" aria-hidden="true"></b></div>
  <p class="now" role="status"></p>
  <p class="hint"></p>
  <p class="careful"></p>
  <div class="row"><button class="plain cancel"></button><button class="plain write"></button></div>`;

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
    part('.cancel').textContent = say('discard');
    part('.write').textContent = say('type_instead');
  }

  // Anywhere on the screen ends a recording that was started with one tap.
  screen.addEventListener('click', (event) => { if (!event.target.closest('button') && screen.dataset.mode === 'tap') active?.recorder.stop(); });
  part('.cancel').addEventListener('click', () => active?.recorder.cancel());
  part('.write').addEventListener('click', () => { const { href } = active.place(); active.recorder.cancel(); location.assign(`${href}&write=1`); });

  return {
    cancel: () => active?.recorder.cancel(),
    isOpen: () => !screen.hidden,
    /** `place` says where the voice goes when someone uses this button: {href, title}. */
    attach(button, place) {
      const recorder = createRecorder({
        button, maxSeconds: 28,
        onState(state) {
          if (state.phase === 'starting' && button !== active?.button) active = { button, recorder, place };
          if (state.phase === 'starting') onStart();
          show(button, state);
          tell(state.phase);
        },
        onStream: (stream) => screen.dispatchEvent(new CustomEvent('voice', { detail: stream })),
        onCancel: () => tell('cancelled'),
        async onDone(blob) {
          const { href } = place();
          try { await carry(blob); } catch { return onError('mic_missing'); }
          location.assign(`${href}&said=1`);
        },
        onError(code) { if (code === 'mic_ready') onError(code); else location.assign(`${place().href}&write=${code}`); },
      });
    },
  };
}
