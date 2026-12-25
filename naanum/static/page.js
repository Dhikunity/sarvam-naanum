// What the listener's page and the storyteller's page have in common.

import { LANGUAGES, t } from './i18n.js';
import { createRecorder } from './recorder.js';

const $ = (id) => document.getElementById(id);

export function firstLanguage() {
  try {
    const kept = localStorage.getItem('language');
    if (LANGUAGES.includes(kept)) return kept;
  } catch { /* storage can be switched off */ }
  const spoken = (navigator.languages ?? []).map((name) => name.slice(0, 2));
  return LANGUAGES.find((name) => name.startsWith(spoken.find((s) => ['ta', 'hi', 'en'].includes(s)) ?? 'en'));
}

export function keepLanguage(language) {
  try { localStorage.setItem('language', language); } catch { /* storage can be switched off */ }
}

/** Returns the answer, or throws {code, show_help} with a reason the pages can say. */
export async function call(path, options) {
  let reply, body = null;
  try {
    reply = await fetch(`/api${path}`, options);
    if (reply.status !== 204) body = await reply.json();
  } catch {
    throw { code: 'unavailable', show_help: true };
  }
  if (!reply.ok) throw body?.code && body.code !== 'invalid' ? body : { code: 'unavailable', show_help: true };
  return body;
}

export function drawTexts(language) {
  document.documentElement.lang = language;
  $('language').value = language;
  for (const part of document.querySelectorAll('[data-t]')) part.textContent = t(part.dataset.t, language);
  for (const part of document.querySelectorAll('[data-t-label]')) part.setAttribute('aria-label', t(part.dataset.tLabel, language));
}

export function drawProblem(problem, language) {
  $('problem').hidden = !problem;
  if (!problem) return;
  $('problem-text').textContent = t(`error_${problem.code}`, language);
  $('problem-help').hidden = !problem.show_help;
}

/** The button to hold, and the box to type in. */
export function createSpeaker(holder, { say, busy, label, onStart, onBlob, onText, onError, draw }) {
  holder.append($('speaker').content.cloneNode(true));
  const part = (name) => holder.querySelector(name);
  const mic = part('.mic'), form = part('.typing'), box = part('textarea');
  let state = { phase: 'idle' }, typing = false;
  const recorder = createRecorder({
    button: mic, maxSeconds: 28,
    onState: (next) => { state = next; if (next.phase === 'starting') onStart(); draw(); },
    onDone: onBlob,
    onError: (code) => { if (code !== 'mic_ready') typing = true; onError(code); },
  });
  part('.swap').addEventListener('click', () => {
    typing = !typing;
    recorder.cancel();
    draw();
    (typing ? box : mic).focus();
  });
  const submit = () => {
    const text = box.value.trim();
    if (!text || busy()) return box.focus();
    onText(text);
  };
  form.addEventListener('submit', (event) => { event.preventDefault(); submit(); });
  box.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); submit(); }
  });
  return {
    cancel: () => recorder.cancel(),
    clear: () => { box.value = ''; },
    draw() {
      const recording = state.phase === 'recording';
      mic.dataset.phase = state.phase;
      mic.disabled = busy();
      part('.mic-text').textContent = recording ? say('speak_now') : state.phase === 'starting' ? say('starting') : say('hold_to_speak');
      part('.mic-left').textContent = recording ? say('seconds_left', { count: state.left }) : '';
      part('.mic-hint').textContent = !recording ? say('mic_hint') : state.mode === 'tap' ? say('tap_to_stop') : say('let_go');
      part('.voice').hidden = typing;
      form.hidden = !typing;
      box.setAttribute('aria-label', label());
      part('.typing .main').disabled = busy();
      part('.swap').textContent = typing ? say('speak_instead') : say('type_instead');
    },
  };
}
