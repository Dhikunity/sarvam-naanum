import { LANGUAGES, languageOf, t } from './i18n.js';
import { createRecorder } from './recorder.js';

const $ = (id) => document.getElementById(id);
const PLAY = 'M7 4.5v15l12.5-7.5z', PAUSE = 'M6 4.5h4.5v15H6zM13.5 4.5H18v15h-4.5z';
const audio = $('audio');

// Everything lives here and is gone when the page closes. Only the chosen language is remembered.
const now = {
  screen: null, language: firstLanguage(), busy: null, problem: null,
  message: null,   // what the person shared, waiting for "Yes, that's it"
  flagged: null,   // the message that brought up the help screen
  story: null, others: [], different: false,
  question: null, clip: null, // clip is null when the question has no answer
  showOriginal: false, played: false, reached: new Set(), felt: false, thanks: false,
  closest: null,
};
let request = 0; // answers to anything the person has moved on from are dropped

function firstLanguage() {
  try {
    const kept = localStorage.getItem('language');
    if (LANGUAGES.includes(kept)) return kept;
  } catch { /* storage can be switched off */ }
  const spoken = (navigator.languages ?? []).map((name) => name.slice(0, 2));
  return LANGUAGES.find((name) => name.startsWith(spoken.find((s) => ['ta', 'hi', 'en'].includes(s)) ?? 'en'));
}

const say = (key, blanks) => t(key, now.language, blanks);
const short = (language) => language.slice(0, 2);

// ---------- talking to the server

async function call(path, options) {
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
const post = (path, body) => call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

/** Runs one request at a time. Shows what is happening, then either the result or a plain reason. */
async function work(busy, ask, use) {
  const mine = ++request;
  audio.pause();
  now.busy = busy; now.problem = null;
  draw();
  let result, problem = null;
  try { result = await ask(); } catch (error) { problem = error; }
  if (mine !== request) return;
  now.busy = null; now.problem = problem;
  if (!problem) use(result);
  draw();
}

function leave() { // stop caring about anything still on its way
  request += 1;
  now.busy = now.problem = null;
  speakers.forEach((speaker) => speaker.cancel());
  audio.pause();
}

// ---------- moving between screens

function go(screen, { remember = true } = {}) {
  if (screen !== now.screen && remember) history.pushState({ screen }, '');
  now.screen = screen;
  draw();
  scrollTo(0, 0);
  document.querySelector(`[data-screen="${screen}"] h1`).focus({ preventScroll: true });
}

addEventListener('popstate', (event) => {
  const screen = event.state?.screen ?? 'home';
  const ready = { said: now.message, story: now.story }[screen] !== null;
  leave();
  go(ready ? screen : 'home', { remember: false });
});

// ---------- what the person does

function hear(blob, use) {
  const form = new FormData();
  form.append('audio', blob, 'speech');
  work('writing_down', () => call('/hear', { method: 'POST', body: form }), ({ text, language }) => {
    setLanguage(language); // answer people in the language they speak
    use({ text, language });
  });
}

function typed(text) {
  const language = languageOf(text, now.language);
  setLanguage(language);
  return { text, language };
}

function share(message, safe = false) {
  now.message = message;
  work('finding', () => post('/share', { ...message, safe_once: safe }), (result) => found(result, () => share(message, true)));
}

function found(result, again) {
  if (result.result === 'help') return needHelp(again);
  if (result.result === 'story') return openStory(result.story, { others: result.others });
  now.closest = result.closest ?? null;
  go('none');
}

function openStory(story, { others = [], different = false } = {}) {
  Object.assign(now, { story, others, different, question: null, felt: false });
  openClip(story.clip);
  speakers.forEach((speaker) => speaker.clear());
  go('story');
}

function openClip(clip) {
  Object.assign(now, { clip, showOriginal: false, played: false, thanks: false });
  if (clip) { audio.src = clip.audio; } else { audio.removeAttribute('src'); audio.load(); }
  if (clip) { clip.shownIn ??= now.language; refreshCaption(); }
}

function askPerson(message, safe = false) {
  const { story } = now;
  work('finding_answer', () => post(`/stories/${story.id}/ask`, { ...message, safe_once: safe }), (result) => {
    if (result.result === 'help') return needHelp(() => { go('story'); askPerson(message, true); });
    now.question = message.text;
    speakers[1].clear();
    openClip(result.clip ?? null);
    if (now.screen !== 'story') go('story');
    $('story-question').scrollIntoView({ block: 'center' });
    // Browsers may refuse to start sound by themselves. The Listen button is there for that.
    if (result.clip) audio.play().catch(() => {});
  });
}

function hearSomeoneElse() {
  const [next, ...rest] = now.others;
  work('finding', () => call(`/stories/${next}?lang=${now.language}`), (story) => openStory(story, { others: rest, different: now.different }))
    .then(() => { if (now.problem?.code === 'gone') { now.others = rest; draw(); } });
}

function needHelp(again = null) {
  leave();
  now.flagged = again;
  go('help');
}

function setLanguage(language) {
  now.language = language;
  try { localStorage.setItem('language', language); } catch { /* storage can be switched off */ }
  draw();
}

async function refreshCaption() {
  const { clip, language } = now;
  if (!clip || clip.shownIn === language) return;
  try {
    const { caption } = await call(`/clips/${clip.id}?lang=${language}`);
    if (now.language !== language) return;
    Object.assign(clip, { caption, shownIn: language });
  } catch (error) { now.problem = error; }
  draw();
}

// ---------- the button to hold, and the box to type in

function createSpeaker(holder, { label, send }) {
  holder.append($('speaker').content.cloneNode(true));
  const part = (name) => holder.querySelector(name);
  const mic = part('.mic'), form = part('.typing'), box = part('textarea');
  let state = { phase: 'idle' }, typing = false;
  const recorder = createRecorder({
    button: mic, maxSeconds: 28,
    onState: (next) => { state = next; if (next.phase === 'starting') { audio.pause(); now.problem = null; } draw(); },
    onDone: (blob) => hear(blob, send),
    onError: (code) => { now.problem = { code }; if (code !== 'mic_ready') typing = true; draw(); },
  });
  part('.swap').addEventListener('click', () => {
    typing = !typing;
    recorder.cancel();
    draw();
    (typing ? box : mic).focus();
  });
  const submit = () => {
    const text = box.value.trim();
    if (!text || now.busy) return box.focus();
    send(typed(text), true);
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
      mic.disabled = Boolean(now.busy);
      part('.mic-text').textContent = recording ? say('speak_now') : state.phase === 'starting' ? say('starting') : say('hold_to_speak');
      part('.mic-left').textContent = recording ? say('seconds_left', { count: state.left }) : '';
      part('.mic-hint').textContent = !recording ? say('mic_hint') : state.mode === 'tap' ? say('tap_to_stop') : say('let_go');
      part('.voice').hidden = typing;
      form.hidden = !typing;
      box.setAttribute('aria-label', label());
      part('.typing .main').disabled = Boolean(now.busy);
      part('.swap').textContent = typing ? say('speak_instead') : say('type_instead');
    },
  };
}

const speakers = [];
speakers.push(
  createSpeaker($('home-speaker'), {
    label: () => say('ask'),
    // Spoken words are shown first, because the computer may have misheard. Typed words are already theirs.
    send: (message, sure) => { if (sure) return share(message); now.message = message; editing(false); go('said'); },
  }),
  createSpeaker($('ask-speaker'), { label: () => say('your_question'), send: (message) => askPerson(message) }),
);

function editing(on) {
  $('said-edit').hidden = !on;
  $('said-words').hidden = $('said-change').hidden = on;
  if (on) { $('said-edit').value = now.message.text; $('said-edit').focus(); }
}

// ---------- the sound

function drawWave() {
  const bars = Array.from({ length: 44 }, (_, i) => {
    const seed = now.clip.id;
    const height = 6 + Math.abs(Math.sin(i * 0.9 + seed) * Math.cos(i * 0.37 + seed * 2)) * 40;
    const bar = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    Object.entries({ x: i * 6, y: (52 - height) / 2, width: 3.4, height, rx: 1.7 }).forEach(([name, value]) => bar.setAttribute(name, value));
    return bar;
  });
  $('wave').replaceChildren(...bars);
}

function drawProgress() {
  const heard = audio.duration ? audio.currentTime / audio.duration : 0;
  [...$('wave').children].forEach((bar, i, all) => bar.classList.toggle('heard', heard > 0 && i / all.length <= heard));
  $('play-shape').setAttribute('d', audio.paused ? PLAY : PAUSE);
  $('play-text').textContent = audio.paused ? say('listen') : say('pause');
}

audio.addEventListener('timeupdate', () => {
  drawProgress();
  const { story, clip } = now;
  if (!clip || clip.id !== story.clip.id || now.reached.has(story.id) || !(audio.currentTime >= audio.duration / 2)) return;
  now.reached.add(story.id);
  call(`/stories/${story.id}/reached`, { method: 'POST' }).catch(() => {}); // only a count, so never worth an error
});
for (const event of ['play', 'pause']) audio.addEventListener(event, drawProgress);
audio.addEventListener('ended', () => { now.played = true; draw(); });
audio.addEventListener('error', () => {
  if (!audio.getAttribute('src')) return;
  now.problem = { code: 'gone' };
  // It may have been removed, or the connection may have dropped. The server knows which.
  call(`/clips/${now.clip.id}?lang=${now.language}`).then(() => { now.problem = { code: 'unavailable' }; }, (error) => { now.problem = error; }).then(draw);
});

// ---------- drawing

function draw() {
  document.documentElement.lang = now.language;
  $('language').value = now.language;
  $('language').disabled = Boolean(now.busy); // an answer on its way is in the language it was asked in
  for (const part of document.querySelectorAll('[data-t]')) part.textContent = t(part.dataset.t, now.language);
  for (const part of document.querySelectorAll('[data-t-label]')) part.setAttribute('aria-label', t(part.dataset.tLabel, now.language));
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) document.body.dataset.sky = section.dataset.sky;
  }
  for (const button of document.querySelectorAll('main .actions button, .chip')) button.disabled = Boolean(now.busy);
  $('help-back').disabled = $('im-safe').disabled = false;
  $('get-help').hidden = now.screen === 'help';

  $('busy').textContent = now.busy ? say(now.busy, { name: now.story?.nickname }) : '';
  $('problem').hidden = !now.problem;
  if (now.problem) {
    $('problem-text').textContent = t(`error_${now.problem.code}`, now.language);
    $('problem-help').hidden = !now.problem.show_help;
  }
  speakers.forEach((speaker) => speaker.draw());

  if (now.message) { $('said-words').textContent = now.message.text; $('said-words').lang = now.message.language; }
  if (now.story) drawStory();
  $('closest').hidden = !now.closest;
  if (now.closest) $('closest-hear').textContent = say('hear_person', { name: now.closest.nickname });
  $('im-safe').hidden = !now.flagged;
}

function drawStory() {
  const { story, clip, question } = now;
  const name = story.nickname;
  const text = (id, value) => { $(id).textContent = value ?? ''; $(id).hidden = !value; };
  text('story-title', now.different || question ? name : say('been_through', { name }));
  text('story-speaks', [say(`speaks_${short(story.language)}`), now.different && say('different_story')].filter(Boolean).join('. '));
  $('story-sample').hidden = !story.is_sample;
  text('story-question', question);
  $('story-help').hidden = !story.show_help;
  text('ask-title', say('ask_person', { name }));
  text('back-to-story', question && say('back_to_story', { name }));
  $('someone-else').hidden = !now.others.length;

  $('clip').hidden = !clip;
  $('unanswered').hidden = Boolean(clip);
  text('unanswered-title', say('unanswered', { name }));
  if (!clip) return;
  if ($('wave').dataset.clip !== String(clip.id)) { drawWave(); $('wave').dataset.clip = clip.id; }
  drawProgress();
  text('voice-note', story.computer_voice && (story.is_sample ? say('computer_voice') : say('computer_voice_real')));
  text('caption', clip.caption?.text ?? say('no_caption'));
  const translated = clip.caption && now.language !== story.language;
  text('caption-notes', clip.caption && [
    translated && clip.caption.automatic && say('automatic'), clip.beeped && say('beeped'), clip.caption.softened && say('softened'),
  ].filter(Boolean).join('. '));
  const canShow = clip.original && now.language !== story.language;
  text('show-original', canShow && (now.showOriginal ? say('hide_original') : say(`show_${short(story.language)}`)));
  $('show-original').setAttribute('aria-expanded', now.showOriginal);
  $('original').hidden = !(canShow && now.showOriginal);
  if (clip.original) { $('original').textContent = clip.original.text; $('original').lang = clip.original.language; }
  $('feeling').hidden = !(now.thanks || (now.played && !now.felt));
  $('feeling-answers').hidden = now.thanks;
  if (now.thanks) $('feeling-text').textContent = say('feeling_thanks');
}

// ---------- buttons

const on = (id, action) => $(id).addEventListener('click', action);
const startAgain = () => { leave(); go('home'); };
on('to-start', startAgain);
on('get-help', () => needHelp());
on('problem-help', () => needHelp());
on('story-help', () => needHelp());
on('help-back', () => history.back());
on('im-safe', () => { const again = now.flagged; now.flagged = null; again(); });
on('said-yes', () => {
  const text = $('said-edit').hidden ? now.message.text : $('said-edit').value.trim();
  if (!text) return $('said-edit').focus();
  share(text === now.message.text ? now.message : typed(text));
});
on('said-again', startAgain);
on('said-change', () => editing(true));
on('none-again', startAgain);
on('closest-hear', () => openStory(now.closest, { different: true }));
on('someone-else', hearSomeoneElse);
on('back-to-story', () => { now.question = null; openClip(now.story.clip); draw(); scrollTo(0, 0); });
on('show-original', () => { now.showOriginal = !now.showOriginal; draw(); });
on('play', () => {
  if (!audio.paused) return audio.pause();
  now.problem = null;
  audio.play().catch(() => {});
});
$('language').addEventListener('change', (event) => { setLanguage(event.target.value); refreshCaption(); });
for (const chip of document.querySelectorAll('[data-theme]')) {
  chip.addEventListener('click', () => work('finding', () => call(`/themes/${chip.dataset.theme}?lang=${now.language}`), found));
}
for (const chip of document.querySelectorAll('[data-feeling]')) {
  chip.addEventListener('click', () => { now.felt = now.thanks = true; draw(); post('/feeling', { answer: chip.dataset.feeling }).catch(() => {}); });
}

history.replaceState({ screen: 'home' }, '');
go('home', { remember: false });
