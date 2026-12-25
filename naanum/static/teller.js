import { connect } from './connection.js';
import { LANGUAGES, t } from './i18n.js';
import { call, createSounds, createSpeaker, drawProblem, drawTexts, firstLanguage, keepLanguage } from './page.js';

const $ = (id) => document.getElementById(id);
const LAST = 6;
const audio = $('audio');

const now = {
  screen: null, language: firstLanguage(), busy: null, problem: null,
  key: '',         // the private part of the link. It is never stored anywhere else.
  story: null, prompt: 1,
  redo: false,     // recording this answer again
  end: 'gone',     // which last screen: 'gone' or 'removed'
  afterDanger: false, copied: false,
  free: null,      // 'on' while people can see this person is free to talk, 'off' after it has stopped
  wanted: null,    // someone asking to talk: {language, by}
  missed: false,
};
let request = 0; // answers to anything the person has moved on from are dropped

const say = (key, blanks) => t(key, now.language, blanks);
const short = (language) => language.slice(0, 2);
const clipOf = (prompt) => now.story?.clips.find((clip) => clip.prompt === prompt);
const waitingOf = (prompt) => now.story?.waiting.find((one) => one.prompt === prompt);
const open = () => ['draft', 'review'].includes(now.story?.status);

// ---------- talking to the server

const mine = (path = '', options = {}) => call(`/teller${path}`, { ...options, headers: { ...options.headers, 'X-Naanum-Story': now.key } });
const post = (path, body) => mine(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

/** Runs one request at a time. Shows what is happening, then either the result or a plain reason. */
async function work(busy, ask, use) {
  const turn = ++request;
  audio.pause();
  Object.assign(now, { busy, problem: null });
  draw();
  let result, problem = null;
  try { result = await ask(); } catch (error) { problem = error; }
  if (turn !== request) return;
  if (problem?.code === 'gone') {
    // Perhaps only this answer has moved on, for example on another phone. The story itself may be fine.
    const still = now.story && await look().then(() => true, (error) => error.code !== 'gone');
    if (turn !== request) return;
    if (!still) return finish('gone');
    Object.assign(now, { busy: null, problem: { code: 'changed' } });
    return go('story');
  }
  Object.assign(now, { busy: null, problem });
  if (!problem) use(result);
  draw();
}

const look = async () => { now.story = await mine(); };

// ---------- moving between screens

function go(screen, { prompt = now.prompt, redo = false, remember = true } = {}) {
  const same = screen === now.screen && prompt === now.prompt;
  audio.pause();
  speaker.cancel();
  if (prompt !== now.prompt) speaker.clear();
  Object.assign(now, { screen, prompt, redo });
  if (remember && !same) history.pushState({ screen, prompt }, '');
  draw();
  scrollTo(0, 0);
  document.querySelector(`[data-screen="${screen}"] h1`).focus({ preventScroll: true });
}

function finish(end) {
  stopTalking();
  Object.assign(now, { end, busy: null, story: null, key: '', problem: null });
  history.replaceState({ screen: 'end' }, '', '/tell');
  go('end', { remember: false });
}

/** Where to continue when the link is opened again. */
function resume() {
  const { story } = now;
  if (story.waiting.length) return go('choose', { prompt: story.waiting[0].prompt, remember: false });
  if (story.status === 'draft' && !clipOf(1)) return go('answer', { prompt: 1, remember: false });
  go('story', { remember: false });
}

addEventListener('popstate', (event) => {
  const { screen, prompt = 1 } = event.state ?? {};
  if (location.hash.slice(1) !== now.key) return begin();
  request += 1;
  Object.assign(now, { busy: null, problem: null });
  if (!now.story) return begin();
  // A finished choice, or a story that is already out, has nothing to go back to.
  const possible = { answer: open(), choose: open() && waitingOf(prompt), story: true, help: true }[screen];
  go(possible ? screen : 'story', { prompt, remember: false });
});

function begin() {
  stopTalking();
  now.key = location.hash.slice(1);
  now.story = null;
  if (!now.key) return go('agree', { remember: false });
  work('opening', look, () => {
    if (now.story.status !== 'invited') return resume();
    now.story = null;
    go('agree', { remember: false });
  });
}

// ---------- what the person does

$('agree').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target.elements;
  const agreed = {
    nickname: form.nickname.value.trim(), language: form.language.value, theme: form.theme.value,
    adult: form.adult.checked, consent: form.consent.checked, video_ok: form.video_ok.checked,
  };
  if (!agreed.nickname) return form.nickname.focus();
  work('opening', async () => {
    now.key = (await post('', agreed)).token;
    // From here on, the address of this page is the person's private link.
    history.replaceState({ screen: 'answer', prompt: 1 }, '', `#${now.key}`);
    await look();
  }, () => go('answer', { prompt: 1, remember: false }));
});

function send(form) {
  const { prompt } = now;
  work('checking', async () => {
    const reply = await mine(`/clips/${prompt}`, { method: 'POST', body: form });
    await look();
    return reply;
  }, ({ result, danger }) => {
    if (result === 'refused') now.problem = { code: 'refused' };
    if (result !== 'refused') speaker.clear();
    if (result === 'choose') go('choose', { prompt });
    if (result === 'added') go('answer', { prompt });
    if (danger) { now.afterDanger = true; go('help'); }
  });
}

function formWith(name, value, file) {
  const form = new FormData();
  form.append(name, value, ...(file ? [file] : []));
  return form;
}

const speaker = createSpeaker($('answer-speaker'), {
  say, draw,
  busy: () => Boolean(now.busy),
  label: () => say(`prompt_${now.prompt}`),
  onStart: () => { audio.pause(); now.problem = null; },
  onBlob: (blob) => send(formWith('audio', blob, 'speech')),
  onText: (text) => send(formWith('text', text)),
  onError: (code) => { now.problem = { code }; draw(); },
});

function choose(choice) {
  const { prompt } = now, waiting = waitingOf(prompt);
  work('making', async () => { await post(`/waiting/${waiting.id}/choice`, { choice }); await look(); }, () => go('answer', { prompt }));
}

function approve() {
  const { revision } = now.story;
  work('sending', async () => {
    let problem = null;
    try { await post('/approve', { revision }); } catch (error) { problem = error; }
    await look(); // if something had changed on another phone, show it before saying so
    if (problem) throw problem;
  }, () => go('story'));
}

function remove() {
  if (!confirm(say('remove_sure'))) return;
  work('removing', () => mine('', { method: 'DELETE' }), () => finish('removed'));
}

async function share() {
  const url = `${location.origin}/tell#${now.key}`;
  try {
    await navigator.clipboard.writeText(url);
    now.copied = true;
    draw();
  } catch { prompt(say('link_title'), url); }
}

// ---------- being free to talk

let line = null;
function stopTalking() {
  line?.close();
  line = null;
  Object.assign(now, { free: null, wanted: null, missed: false });
}

function startTalking() {
  stopTalking();
  const stopBy = Date.now() + 60 * 60 * 1000;
  line = connect({ as: 'teller', key: now.key }, {
    onAway() { // it connects again by itself, but never for longer than the hour
      now.wanted = null;
      if (Date.now() > stopBy) { stopTalking(); now.free = 'off'; }
      draw();
    },
    onMessage({ type, seat, language, left }) {
      if (type === 'seat') { sessionStorage.setItem('seat', seat); return location.assign('/live'); }
      if (type === 'available') now.free = 'on';
      if (type === 'request') {
        Object.assign(now, { wanted: { language, by: Date.now() + left * 1000 }, missed: false });
        if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.([200, 100, 200]);
        if (now.screen !== 'story') go('story');
        scrollTo(0, 0);
      }
      if (type === 'request_gone') Object.assign(now, { wanted: null, missed: true });
      if (['unavailable', 'moved', 'refused'].includes(type)) { stopTalking(); now.free = 'off'; }
      draw();
    },
  });
}

function drawTalking() {
  $('talking').hidden = !now.story.live;
  $('wanted').hidden = !now.wanted;
  $('offering').hidden = Boolean(now.wanted);
  if (now.wanted) {
    $('wanted-title').textContent = say(`wants_${short(now.wanted.language)}`);
    drawWantedLeft();
  }
  const note = [now.missed && say('wants_gone'), now.free === 'on' ? say('live_open') : now.free === 'off' ? say('live_closed') : say('live_note')].filter(Boolean).join(' ');
  if ($('live-note').textContent !== note) $('live-note').textContent = note;
  $('live-on').hidden = now.free === 'on';
  $('live-off').hidden = now.free !== 'on';
}
const drawWantedLeft = () => { $('wanted-left').textContent = say('wants_left', { count: Math.max(0, Math.ceil((now.wanted.by - Date.now()) / 1000)) }); };
setInterval(() => {
  if (now.wanted) drawWantedLeft();
  document.title = now.wanted && document.hidden ? say('talk_now') : 'Naanum: tell your story'; // seen from another tab
}, 1000);

// ---------- the sound

const sounds = createSounds(audio, {
  say,
  fetchSound: (path) => fetch(`/api/teller${path}`, { headers: { 'X-Naanum-Story': now.key } }),
  onError: (problem) => { now.problem = problem; draw(); },
});

// ---------- drawing

const text = (id, value) => { $(id).textContent = value ?? ''; $(id).hidden = !value; };

function element(tag, className, words, language) {
  const made = document.createElement(tag);
  made.className = className;
  made.textContent = words;
  if (language) made.lang = language;
  return made;
}

/** One finished answer: listen to it, and read it in each language. */
function drawClip(clip) {
  const { story } = now, own = clip.captions[story.language];
  const holder = element('div', 'answer', '');
  holder.append(sounds.button(`/clips/${clip.id}/audio`), element('p', 'words', own.text, story.language));
  const notes = [
    clip.computer_voice && say('computer_voice_real'),
    clip.beeped && (clip.computer_voice ? say('left_out') : say('beeped')),
    own.softened && say('softened'),
  ].filter(Boolean);
  if (notes.length) holder.append(element('p', 'note', notes.join('. ')));
  const others = element('details', '', '');
  others.append(element('summary', '', say('other_languages')));
  for (const language of LANGUAGES.filter((one) => one !== story.language)) {
    const caption = clip.captions[language];
    others.append(element('p', '', caption.text, language));
    if (caption.automatic) others.append(element('p', 'note', say('automatic')));
  }
  holder.append(others);
  return holder;
}

function drawAnswer() {
  const clip = clipOf(now.prompt), waiting = waitingOf(now.prompt), done = clip && !now.redo;
  $('count').textContent = say('count', { number: now.prompt, total: LAST });
  $('prompt').textContent = say(`prompt_${now.prompt}`);
  $('prompt-note').hidden = now.prompt !== 1 || Boolean(clip);
  $('answered').replaceChildren(...(done ? [drawClip(clip)] : []));
  $('answer-speaker').hidden = Boolean(done);
  $('next').hidden = !done;
  $('next').textContent = now.prompt < LAST ? say('next_question') : say('see_all');
  $('again').hidden = !done;
  $('skip').hidden = Boolean(done) || now.prompt === 1 || now.prompt === LAST;
  $('see-all').hidden = !now.story.clips.length || (done && now.prompt === LAST);
}

function drawChoose() {
  const waiting = waitingOf(now.prompt);
  if (!waiting) return;
  const details = waiting.kind === 'details', possible = waiting.choices.length;
  $('choose-title').textContent = details ? say('choose_details') : say('choose_hurt');
  $('choose-why').textContent = !possible ? say('choose_cannot') : details ? say('choose_details_why') : say('choose_hurt_why');
  $('choose-words').lang = now.story.language;
  $('choose-words').replaceChildren(...waiting.words.flatMap((word) => [element(word.flagged ? 'mark' : 'span', '', word.text), ' ']));
  for (const [id, path, shown] of [
    ['as-recorded', `/waiting/${waiting.id}/audio`, !waiting.typed],
    ['with-beep', `/waiting/${waiting.id}/audio?beeped=true`, !waiting.typed && possible],
  ]) {
    $(id).hidden = !shown;
    $(id).querySelector('.play')?.remove();
    if (!shown) continue;
    const listen = sounds.button(path);
    listen.setAttribute('aria-describedby', `${id}-name`);
    $(id).prepend(listen);
  }
  $('choose-beep').hidden = !waiting.choices.includes('beep');
  $('choose-beep').textContent = waiting.typed ? say('leave_out') : say('beep_it');
  $('choose-kinder').hidden = !waiting.choices.includes('kinder');
  $('kinder').textContent = waiting.kinder ?? '';
  $('kinder').lang = now.story.language;
}

function drawStory() {
  const { story } = now, { status, reach } = story;
  drawTalking();
  const out = status === 'published';
  $('story-title').textContent = out ? (reach ? say(reach === 1 ? 'reached_one' : 'reached_many', { count: reach }) : say('out_now')) : say(`story_${status}`);
  text('story-note', out ? (reach ? say('reached_note') : say('out_note')) : say(`story_${status}_note`));
  document.querySelector('[data-screen="story"]').dataset.sky = out ? 'morning' : 'small-hours';
  $('answers').replaceChildren(...Array.from({ length: LAST }, (_, i) => i + 1)
    .filter((prompt) => open() || clipOf(prompt))
    .map((prompt) => {
      const clip = clipOf(prompt), waiting = waitingOf(prompt), item = element('li', '', '');
      item.append(element('h2', '', say(`prompt_${prompt}`)));
      if (clip) item.append(drawClip(clip));
      if (open()) {
        const change = element('button', 'link', waiting ? say('choose_now') : clip ? say('record_again') : say('add_answer'));
        change.addEventListener('click', () => (waiting ? go('choose', { prompt }) : go('answer', { prompt, redo: Boolean(clip) })));
        item.append(change);
      }
      return item;
    }));
  $('approving').hidden = status !== 'draft';
  // Once it is shared, the link is the only way back, so it comes straight after the thank-you.
  const keeping = document.querySelector('.keeping'), before = status === 'draft' ? $('remove') : $('answers');
  if (keeping.nextElementSibling !== before) before.before(keeping);
  const missing = story.waiting.length ? say('approve_choose') : !clipOf(1) ? say('approve_first') : null;
  text('approve-missing', missing);
  $('approve').disabled = Boolean(missing || now.busy);
  $('copied').textContent = now.copied ? say('link_copied') : '';
}

function draw() {
  drawTexts(now.language);
  if (now.story && now.screen === 'story') drawStory();
  if (now.story && now.screen === 'answer') drawAnswer();
  if (now.story && now.screen === 'choose') drawChoose();
  $('end-title').textContent = now.end === 'removed' ? say('removed') : say('error_gone');
  $('end-note').textContent = now.end === 'removed' ? say('removed_note') : say('gone_note');
  $('help-kept').hidden = !now.afterDanger;
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) document.body.dataset.sky = section.dataset.sky;
  }
  for (const button of document.querySelectorAll('main .actions button:not(#approve), #agree .main, #remove, #answers .link')) button.disabled = Boolean(now.busy);
  $('help-back').disabled = false;
  $('get-help').hidden = now.screen === 'help';
  $('busy').textContent = now.busy ? say(now.busy) : '';
  drawProblem(now.problem, now.language);
  $('problem-retry').hidden = now.screen !== null; // only when the story could not be opened at all
  speaker.draw();
  sounds.draw();
}

// ---------- buttons

const on = (id, action) => $(id).addEventListener('click', action);
const help = () => { now.afterDanger = false; go('help'); };
on('get-help', help);
on('problem-help', help);
on('problem-retry', begin);
on('help-back', () => (now.screen === 'help' && history.state?.screen === 'help' ? history.back() : begin()));
on('next', () => (now.prompt < LAST ? go('answer', { prompt: now.prompt + 1 }) : go('story')));
on('skip', () => go('answer', { prompt: now.prompt + 1 }));
on('see-all', () => go('story'));
on('again', () => { now.redo = true; draw(); });
on('choose-beep', () => choose('beep'));
on('choose-kinder', () => choose('kinder'));
on('choose-again', () => go('answer', { redo: true }));
on('approve', approve);
on('copy', share);
on('remove', remove);
on('live-on', startTalking);
on('live-off', () => { stopTalking(); draw(); });
on('talk-now', () => line?.send({ type: 'accept' }));
on('not-now', () => { line?.send({ type: 'decline' }); now.wanted = null; draw(); });
$('language').addEventListener('change', (event) => { now.language = event.target.value; keepLanguage(now.language); draw(); });
addEventListener('hashchange', () => { if (location.hash.slice(1) !== now.key) begin(); });

$('agree').elements.language.value = now.language;
begin();
