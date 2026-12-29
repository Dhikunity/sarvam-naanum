// What the listener's page and the storyteller's page have in common.

import { AUTOMATIC, WRITTEN, loadTexts, screenLanguage, t } from './i18n.js';
import { LANGUAGES, fillLanguages, nameOf, htmlLang } from './languages.js';
import { createRecorder, LONGEST_SECONDS } from './recorder.js';

const $ = (id) => document.getElementById(id);

/** English, until someone chooses another language or speaks one. */
export function firstLanguage() {
  try {
    const kept = localStorage.getItem('language');
    if (LANGUAGES.includes(kept)) return kept;
  } catch { /* storage can be switched off */ }
  return 'en-IN';
}

export function keepLanguage(language) {
  try { localStorage.setItem('language', language); } catch { /* storage can be switched off */ }
}

/** The private links to this person's own voices, only if they asked to keep them on this phone. */
export function keptVoices() {
  try { return JSON.parse(localStorage.getItem('voices')) ?? []; } catch { return []; }
}
export function keepVoice(voice) { storeVoices([voice, ...keptVoices().filter(({ key }) => key !== voice.key)]); }
export function forgetVoice(key) { if (keptVoices().some((voice) => voice.key === key)) storeVoices(keptVoices().filter((voice) => voice.key !== key)); }
function storeVoices(voices) {
  try { localStorage.setItem('voices', JSON.stringify(voices)); } catch { /* storage can be switched off */ }
}

/** Someone's own voices, about this question or any, that a person is still listening to. Nobody else can see these yet. */
export const stillWaiting = (mine, question = null) => mine.filter(({ answers, to, story }) => (!question || answers === question) && !to && story?.status === 'review');

/** On a phone the page scrolls. In the phone frame on a computer only the part between the logo and the icons does. */
export function scrollPage(top) {
  scrollTo(0, top);
  document.querySelector('main').scrollTop = top;
}

export const scrolled = () => Math.max(scrollY, document.querySelector('main').scrollTop);

/** Leaves for the page someone came from, or the feed when this one was opened by itself, for example from a notification. */
export function leavePage() { if (history.length > 1) history.back(); else location.assign('/'); }

const SKIES = { feed: '#ffffff', paper: '#ffffff', morning: '#e6f4f6', leaf: '#08796d', sun: '#ffc93d', plum: '#5a2a8c', rani: '#c4175f', 'small-hours': '#2a3680', night: '#1a2360' };
/** Colours the page, and the phone's own bar above it, to go with the screen. */
export function paint(sky) {
  document.body.dataset.sky = sky;
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', SKIES[sky]);
}

/** Opens the phone's own way of sending, such as WhatsApp, or copies the link. True when it was copied. */
export async function sendLink(url, text) {
  if (navigator.share) {
    try { await navigator.share({ url, text }); return false; } catch (error) { if (error.name === 'AbortError') return false; }
  }
  try { await navigator.clipboard.writeText(url); return true; } catch { prompt(text, url); return false; }
}

/** The language someone will speak follows the language of the page, until they choose another. */
export function follow(field, before, language) {
  if (field.value === before) field.value = language;
}

let watcher = null;
/** The card beside the phone may follow what is sent. It gets (path, options), and may return {headers, answered, stopped}. */
export function watchCalls(next) { watcher = next; }

/** Returns the answer, or throws {code, show_help} with a reason the pages can say. */
export async function call(path, options) {
  const seen = watcher?.(path, options);
  let reply, body = null;
  try {
    reply = await fetch(`/api${path}`, seen?.headers ? { ...options, headers: { ...options.headers, ...seen.headers } } : options);
    if (reply.status !== 204) body = await reply.json();
  } catch {
    seen?.stopped();
    throw { code: 'unavailable', show_help: true };
  }
  if (reply.ok) seen?.answered(body); else seen?.stopped();
  if (!reply.ok) throw body?.code && body.code !== 'invalid' ? body : { code: 'unavailable', show_help: true };
  return body;
}

/** Returns a sound to play from memory, or throws a reason like `call` does. */
export async function callSound(path, options) {
  const reply = await fetch(`/api${path}`, options).catch(() => null);
  if (!reply?.ok) throw (await reply?.json().catch(() => null)) ?? { code: 'unavailable' };
  return reply.blob();
}

/** Calls `draw` again when a language's texts arrive, because they are fetched only when needed. */
export function whenTextsArrive(draw) { addEventListener('texts', draw); }

/** `automatic` may be false for a page with consent on it, which is never translated automatically. */
export function drawTexts(language, automatic = true) {
  if (automatic) loadTexts(language).then((arrived) => { if (arrived) dispatchEvent(new Event('texts')); });
  const texts = screenLanguage(language);
  document.documentElement.lang = htmlLang(texts);
  if (!$('language').children[1]) fillLanguages($('language'));
  $('language').value = language;
  const note = $('screen-note');
  if (note) {
    note.hidden = WRITTEN.includes(language);
    note.textContent = AUTOMATIC.includes(language) && texts === language ? t('screen_automatic', language)
      : t('screen_english', 'en-IN', { language: nameOf(language, 'en-IN') });
  }
  for (const part of document.querySelectorAll('[data-t]')) part.textContent = t(part.dataset.t, language);
  for (const part of document.querySelectorAll('[data-t-label]')) part.setAttribute('aria-label', t(part.dataset.tLabel, language));
  for (const part of document.querySelectorAll('.icon [data-t-label], .icon[data-t-label], .round[data-t-label], .tabs a')) part.title = part.getAttribute('aria-label'); // an icon says what it is when pointed at
}

export function drawProblem(problem, language) {
  $('problem').hidden = !problem;
  if (!problem) return;
  $('problem-text').textContent = t(`error_${problem.code}`, language);
  $('problem-help').hidden = !problem.show_help;
}

/** The bar to type in. It shows `other`, a button to speak, until there are words to send. */
export function createComposer(form, other, { busy, onText }) {
  const box = form.querySelector('textarea'), send = form.querySelector('.main');
  const fit = () => {
    const empty = !box.value.trim();
    send.hidden = empty;
    other.hidden = !empty;
    box.style.height = '';
    if (box.value && box.scrollHeight) box.style.height = `${box.scrollHeight}px`; // as tall as the words, up to a limit in the styles
  };
  const submit = () => {
    const text = box.value.trim();
    if (!text || busy()) return box.focus();
    onText(text);
  };
  box.addEventListener('input', fit);
  form.addEventListener('submit', (event) => { event.preventDefault(); submit(); });
  box.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); submit(); }
  });
  return {
    box,
    clear() { box.value = ''; fit(); },
    draw(label, hint) {
      box.setAttribute('aria-label', label);
      box.placeholder = hint;
      send.disabled = other.disabled = busy();
      fit();
    },
  };
}

/** The button to hold, and the box to type in. */
export function createSpeaker(holder, { say, busy, label, hint = () => say('your_words'), canType = () => true, write = false, onStart, onCancel, onBlob, onText, onError, draw }) {
  holder.append($('speaker').content.cloneNode(true));
  const part = (name) => holder.querySelector(name);
  const mic = part('.mic'), form = part('.typing'), swap = part('.swap');
  let state = { phase: 'idle' }, typing = write;
  const tell = (phase) => dispatchEvent(new CustomEvent('speaking', { detail: phase }));
  const recorder = createRecorder({
    button: mic, maxSeconds: LONGEST_SECONDS,
    onState: (next) => { state = next; if (next.phase === 'starting') onStart(); tell(next.phase); draw(); },
    onDone: onBlob, onCancel() { tell('cancelled'); onCancel?.(); },
    onStream: (stream) => holder.dispatchEvent(new CustomEvent('voice', { detail: stream })),
    onError: (code) => { if (code !== 'mic_ready') typing = true; onError(code); },
  });
  const composer = createComposer(form, swap, { busy, onText });
  swap.addEventListener('click', () => {
    typing = !typing;
    recorder.cancel();
    draw();
    (typing ? composer.box : mic).focus();
  });
  return {
    cancel: () => recorder.cancel(),
    clear: composer.clear,
    draw() {
      const recording = state.phase === 'recording';
      typing &&= canType();
      mic.dataset.phase = state.phase;
      mic.disabled = busy();
      part('.mic-text').textContent = recording ? say('speak_now') : state.phase === 'starting' ? say('starting') : say('hold_to_speak');
      part('.mic-left').textContent = recording ? say('seconds_left', { count: state.left }) : '';
      part('.mic-hint').textContent = !recording ? say('mic_hint') : state.mode === 'tap' ? say('tap_to_stop') : say('let_go');
      part('.voice').hidden = typing;
      form.hidden = !typing;
      // One button for both ways: beside the words while they are typed, under the microphone otherwise.
      const place = typing ? form.firstElementChild : holder;
      if (swap.parentNode !== place) place.append(swap);
      swap.dataset.to = typing ? 'speak' : 'keys';
      swap.title = typing ? say('speak_instead') : say('type_instead');
      swap.setAttribute('aria-label', swap.title);
      composer.draw(label(), hint());
      if (!typing) swap.hidden = !canType();
    },
  };
}

const PLAY = 'M7 4.5v15l12.5-7.5z', PAUSE = 'M6 4.5h4.5v15H6zM13.5 4.5H18v15h-4.5z';

/** Buttons for sounds that need a private key: fetched with it, then played from memory, one at a time. */
export function createSounds(audio, { fetchSound, say, onError }) {
  const kept = new Map();
  let playing = null;

  async function sound(path) {
    if (!kept.has(path)) {
      kept.set(path, URL.createObjectURL(await fetchSound(path)));
    }
    return kept.get(path);
  }

  function draw() {
    for (const button of document.querySelectorAll('.play[data-path]')) {
      const on = button.dataset.path === playing && !audio.paused;
      button.querySelector('path').setAttribute('d', on ? PAUSE : PLAY);
      button.querySelector('span').textContent = on || !button.dataset.words ? say(on ? 'pause' : button.dataset.name) : button.dataset.words;
    }
  }
  for (const event of ['play', 'pause', 'ended']) audio.addEventListener(event, draw);

  return {
    draw,
    /** `early` fetches the sound as soon as it is shown, because phones only start one straight after a touch. */
    button(path, { name = 'listen', words = '', early = true } = {}) {
      const button = $('player').content.firstElementChild.cloneNode(true);
      Object.assign(button.dataset, { path, name, words });
      if (early) sound(path).catch(() => {});
      button.addEventListener('click', async () => {
        if (playing === path && !audio.paused) return audio.pause();
        button.disabled = true;
        try {
          const url = await sound(path);
          if (playing !== path) { audio.src = url; playing = path; }
          await audio.play();
        } catch (error) {
          if (error?.code && typeof error.code === 'string') onError(error);
        }
        button.disabled = false;
      });
      return button;
    },
    clear() {
      audio.pause();
      kept.forEach((url) => URL.revokeObjectURL(url));
      kept.clear();
      playing = null;
    },
  };
}
