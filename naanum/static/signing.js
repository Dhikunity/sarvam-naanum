// The person who signs, with the words and buttons that belong to them. Used beside a voice and on the page to try it.

import { htmlLang } from './languages.js';
import { createSigner } from './signer.js';
import { createTimeline, loadSigns } from './signs.js';

const PLAY = 'M8 5v14l11.5-7z', PAUSE = 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z', AGAIN = 'M5 12a7 7 0 1 0 2.4-5.3M5 4v4h4';
const SLOW = 0.6;
const SELF = new Set(['I']); // a sign and a letter

/** What stands under the person for one item: the reader's own word, or the name of the sign when nobody said it. */
export const under = ({ sign, spell, said }) => said || spell || (sign ?? '').toLowerCase();

const icon = (path, line) => {
  const button = document.createElement('button');
  button.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true"><path/></svg>`;
  button.querySelector('path').setAttribute('d', path);
  if (!line) button.querySelector('path').style.cssText = 'fill:currentColor;stroke:none';
  return button;
};

/** `say(key)` gives the page's texts. Add `element` to the page, then `show(sentences, language)`. */
export function createSigning({ say }) {
  const element = document.createElement('div'), canvas = document.createElement('canvas'), words = document.createElement('p'), does = document.createElement('div');
  const missing = document.createElement('p'), note = document.createElement('p'), pace = document.createElement('button');
  const play = icon(PLAY), again = icon(AGAIN, true);
  element.className = 'signing'; words.className = 'sign-words'; does.className = 'does'; missing.className = note.className = 'note'; pace.className = 'pace';
  does.append(play, again, pace);
  element.append(canvas, words, does, missing, note);
  let signer = null, making = null, library = null, line = null, time = 0, before = null, running = false, slow = false, turn = 0, shown = -1;

  /** The person and the signs, fetched together and only once. */
  async function gather() {
    making ??= createSigner(canvas).catch((problem) => { making = null; throw problem; });
    [signer, library] = await Promise.all([making, loadSigns()]);
    return signer !== null;
  }
  function paint() {
    const { frame, item } = line ? line.at(time) : { frame: library.rest, item: null };
    signer.draw(frame, turn);
    if (item !== null && item !== shown) {
      shown = item;
      [...words.children].forEach((word, i) => word.classList.toggle('now', i === item));
    }
  }
  function tick(at) {
    if (!running) return;
    if (!element.isConnected || document.hidden) return stop();
    time += Math.min(100, at - (before ?? at)) * (slow ? SLOW : 1);
    before = at;
    if (time >= line.length) { time = line.length; stop(); [...words.children].forEach((word) => word.classList.remove('now')); }
    paint();
    if (running) requestAnimationFrame(tick);
  }
  function start(from = time) {
    if (!line) return;
    time = from >= line.length ? 0 : from;
    shown = -1; before = null;
    if (!running) { running = true; requestAnimationFrame(tick); }
    draw();
  }
  function stop() { running = false; draw(); }

  function draw() {
    play.querySelector('path').setAttribute('d', running ? PAUSE : PLAY);
    play.setAttribute('aria-label', play.title = say(running ? 'pause' : 'sign_play'));
    again.setAttribute('aria-label', again.title = say('sign_again'));
    pace.textContent = say('sign_slower');
    pace.setAttribute('aria-pressed', slow);
    canvas.setAttribute('aria-label', say('sign_person'));
    missing.textContent = say('sign_missing');
    missing.hidden = !line?.items.some(({ signed }) => !signed);
    note.textContent = say('sign_trial');
    does.hidden = words.hidden = note.hidden = !line;
  }

  canvas.setAttribute('role', 'img');
  play.addEventListener('click', () => (running ? stop() : start()));
  again.addEventListener('click', () => start(0));
  pace.addEventListener('click', () => { slow = !slow; draw(); });
  let held = null; // a finger to the side turns the person, to see a hand from there
  canvas.addEventListener('pointerdown', (event) => { held = { x: event.clientX, turn, moved: false }; canvas.setPointerCapture(event.pointerId); });
  canvas.addEventListener('pointermove', (event) => {
    if (!held) return;
    const by = event.clientX - held.x;
    if (Math.abs(by) > 6) held.moved = true;
    if (held.moved) { turn = Math.max(-0.7, Math.min(0.7, held.turn - by / 160)); if (!running && library) paint(); }
  });
  canvas.addEventListener('pointerup', () => { if (held && !held.moved) (running ? stop() : start()); held = null; });
  canvas.addEventListener('pointercancel', () => { held = null; });

  return {
    element, draw, stop,
    /** The person, standing still. Nothing happens on a phone that can't show them: `show` says so when it matters. */
    async ready() {
      const here = await gather().catch(() => false);
      if (here && !line) paint();
    },
    /** One sign on its own, for whoever checks them. */
    async one(name) { await this.show([{ face: '', items: [name.length === 1 && /[A-Z]/.test(name) && !SELF.has(name) ? { spell: name, said: name } : { sign: name, said: name }] }], 'en-IN'); },
    /** Throws {code} when this phone can't draw in 3D or the signs don't arrive. */
    async show(sentences, language) {
      const here = await gather().catch(() => { throw { code: 'unavailable' }; });
      if (!here) throw { code: 'no_3d' };
      line = createTimeline(sentences, library);
      words.lang = htmlLang(language);
      words.replaceChildren(...line.items.map((item) => {
        const word = Object.assign(document.createElement('span'), { textContent: under(item) });
        if (!item.signed) word.className = 'unsigned';
        return word;
      }));
      turn = 0;
      draw();
      start(0);
    },
  };
}

/** One person for a whole list of voices. A second tap on the same voice puts them away. */
export function createVoiceSigning({ say, language, call, onStart, onProblem }) {
  let signing = null, open = null;
  const close = () => { signing?.stop(); signing?.element.remove(); open?.button.setAttribute('aria-pressed', 'false'); open = null; };
  return {
    close,
    draw: () => signing?.draw(),
    async toggle(voice, button, place) {
      const same = open?.button === button;
      close();
      if (same) return;
      onStart();
      const mine = open = { button };
      button.setAttribute('aria-pressed', 'true'); button.setAttribute('aria-busy', 'true');
      const reader = language();
      try {
        const { sentences } = await call(`/clips/${voice.clip.id}/signs?lang=${reader}`, { method: 'POST' });
        if (open !== mine) return;
        signing ??= createSigning({ say });
        signing.draw();
        place.after(signing.element);
        await signing.show(sentences, reader);
        signing.element.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      } catch (problem) { if (open === mine) { close(); onProblem(problem?.code ? problem : { code: 'unavailable' }); } } finally { button.removeAttribute('aria-busy'); }
    },
  };
}
