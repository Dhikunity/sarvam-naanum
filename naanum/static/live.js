import { about, t, translatedNote } from './i18n.js';
import { hasVoice, htmlLang } from './languages.js';
import { connect } from './connection.js';
import { arrive, speakUp } from './motion.js';
import { call, callSound, createSounds, createSpeaker, drawProblem, drawTexts, firstLanguage, keepLanguage, paint, whenTextsArrive, scrollPage } from './page.js';

const $ = (id) => document.getElementById(id);
const framed = window !== window.parent; // one half of the Try both sides page

// The seat proves which of the two people this is. It is kept only in this tab, so reloading comes back.
const seat = framed ? location.hash.slice(1) : sessionStorage.getItem('seat') ?? '';

const now = {
  screen: null, language: firstLanguage(), problem: null,
  state: null,       // the latest from the server: everything there is to show
  connected: false, sending: false, recording: false,
  ends: 0,           // when the ten minutes are over, by this phone's clock
  helped: 0,         // how many times the help screen has been shown because of something said
  over: !seat, end: 'over', reported: false, warned: false,
};

const say = (key, blanks) => t(key, now.language, blanks);
const name = () => now.state.other.name ?? say('other_person');
const theirTurn = () => now.state?.turn === 'theirs';
const live = (path, options = {}) => call(`/live${path}`, { ...options, headers: { ...options.headers, 'X-Naanum-Seat': seat } });

// ---------- what arrives

const connection = seat ? connect({ as: 'seat', seat }, {
  onAway: () => { now.connected = false; speaker.cancel(); draw(); },
  onMessage(message) {
    now.connected = true;
    if (message.type === 'state') return update(message);
    if (message.type === 'reminder') { now.warned = true; return draw(); }
    if (message.type === 'moved') return finish('moved');
    if (message.type === 'refused') return finish('over');
  },
}) : null;

function update(state) {
  const before = now.state?.turns.length ?? 0;
  now.state = state;
  now.ends = Date.now() + state.left * 1000;
  const needed = state.help > now.helped; // also true for a phone that was away when it was said
  now.helped = state.help;
  if (state.ended) { finish(state.ended); return needed ? needHelp(true) : undefined; }
  // They began at the same moment and were first, so this recording can't be sent.
  if (theirTurn() && now.recording) speaker.cancel();
  if (now.screen === null) go('talk');
  if (needed) needHelp(true);
  draw();
  if (state.turns.length === before && !state.returned) return;
  const newest = state.turns.at(-1);
  if (newest && !newest.mine && state.turns.length > before) {
    if (navigator.userActivation?.hasBeenActive) navigator.vibrate?.(80); // for people who can't hear that something came
    if (framed) parent.postMessage('naanum: new', location.origin);
  }
  if (now.screen === 'talk') scrollPage(document.body.scrollHeight + 1e5);
}

function finish(reason) {
  connection?.close();
  speaker.cancel();
  sounds.clear();
  if (!framed) sessionStorage.removeItem('seat');
  Object.assign(now, { over: true, end: reason, problem: null });
  if (framed) parent.postMessage('naanum: over', location.origin);
  if (reason === 'help') return needHelp(true);
  if (now.screen !== 'help') go('end'); // someone reading how to get help isn't interrupted
  else draw();
}

// ---------- moving between screens. The talk itself carries on behind them.

const OVER_IT = ['help', 'report']; // what opens on top of a talk, and closes with the phone's back button
const closeIt = () => (OVER_IT.includes(history.state?.screen) ? history.back() : go(now.over ? 'end' : 'talk'));
addEventListener('popstate', ({ state }) => { if (now.over || now.state) go(OVER_IT.includes(state?.screen) ? state.screen : now.over ? 'end' : 'talk'); });

function go(screen) {
  if (OVER_IT.includes(screen) && history.state?.screen !== screen) history.pushState({ screen }, '');
  if (screen !== 'talk') speaker.cancel();
  now.screen = screen;
  draw();
  scrollPage(screen === 'talk' ? document.body.scrollHeight + 1e5 : 0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  if (screen !== 'talk') arrive(section);
  section.querySelector('h1').focus({ preventScroll: true });
}

function needHelp(because = false) {
  $('help-why').hidden = !because;
  go('help');
}

// ---------- what the person does

async function send(path, options) {
  Object.assign(now, { sending: true, problem: null });
  draw();
  let result = null;
  try {
    ({ result } = await live(path, options));
  } catch (error) {
    connection.send({ type: 'release' }); // the recording never arrived, so the other person may speak
    // Something that has moved on is already on screen, because the server sends every change.
    if (!['over', 'changed'].includes(error.code)) now.problem = error;
  }
  now.sending = false;
  if (['delivered', 'danger'].includes(result)) speaker.clear();
  if (result === 'danger') needHelp(true); // the state says so too, but may not arrive on a poor connection
  if (['hate', 'their_turn', 'silent', 'language', 'unavailable'].includes(result)) {
    now.problem = { code: result, show_help: ['unavailable', 'language'].includes(result) };
  }
  draw();
}

function upload(part, value, file) {
  const body = new FormData();
  body.append(part, value, ...(file ? [file] : []));
  send('/turn', { method: 'POST', body });
}

const speaker = createSpeaker($('talk-speaker'), {
  say, draw,
  busy: () => now.sending || !now.connected || theirTurn(),
  label: () => say('your_words'),
  onStart: () => { $('audio').pause(); now.recording = true; now.problem = null; connection.send({ type: 'hold' }); },
  onCancel: () => { now.recording = false; connection?.send({ type: 'release' }); },
  onBlob: (blob) => { now.recording = false; upload('audio', blob, 'speech'); },
  onText: (text) => upload('text', text),
  onError: (code) => { now.problem = { code }; draw(); },
});

let typedAt = 0;
$('talk-speaker').addEventListener('input', () => {
  if (Date.now() - typedAt < 2000) return;
  typedAt = Date.now();
  connection.send({ type: 'typing' });
});

const sounds = createSounds($('audio'), {
  say,
  fetchSound: (path) => callSound(`/live${path}`, { method: path.startsWith('/voice') ? 'POST' : 'GET', headers: { 'X-Naanum-Seat': seat } }),
  onError: (problem) => { now.problem = problem; draw(); },
});

// ---------- drawing

function element(tag, className, words, language) {
  const made = document.createElement(tag);
  made.className = className;
  made.textContent = words;
  if (language) made.lang = htmlLang(language);
  return made;
}

function drawTurn(turn) {
  const item = element('li', turn.mine ? 'mine' : 'theirs', ''), mine = now.state.language;
  item.dataset.turn = turn.id;
  const translated = !turn.mine && turn.language !== mine;
  item.append(element('p', 'words', turn.mine ? turn.text : turn.caption, turn.mine ? turn.language : mine));
  const notes = [
    translated && translatedNote(turn.language, mine, now.language),
    turn.softened && say('softened'),
    turn.beeped && (!turn.typed ? say('beeped') : !turn.softened && say('left_out')),
  ].filter(Boolean);
  if (notes.length) item.append(element('p', 'note', notes.join('. ')));
  if (turn.mine) return item;
  const listen = element('div', 'row', '');
  if (turn.audio) listen.append(sounds.button(`/audio/${turn.id}`, { name: 'their_voice' }));
  // Made only when someone asks for it.
  if ((turn.typed || translated) && hasVoice(mine)) listen.append(sounds.button(`/voice/${turn.id}`, { words: about('hear', mine, now.language), early: false }));
  if (listen.children.length) item.append(listen);
  if (translated) {
    const original = element('details', '', '');
    original.append(element('summary', '', about('show', turn.language, now.language)), element('p', 'original', turn.text, turn.language));
    item.append(original);
  }
  return item;
}

let drawnIn = null;
/** Adds only what is new, so a screen reader doesn't read everything again. */
function drawTurns() {
  const fresh = drawnIn === now.language; // changing the language only writes the same turns again
  if (!fresh) $('turns').replaceChildren();
  drawnIn = now.language;
  for (const turn of now.state.turns) {
    if ($('turns').querySelector(`[data-turn="${turn.id}"]`)) continue;
    const item = drawTurn(turn);
    $('turns').append(item);
    if (fresh) speakUp(item, turn.mine);
  }
}

let shownUnsent = '';
/** A turn that came back. Only its sender ever sees this. */
function drawUnsent() {
  const { returned } = now.state, mark = JSON.stringify([returned, now.language]);
  $('unsent').hidden = !returned;
  for (const button of $('unsent').querySelectorAll('button')) button.disabled = now.sending || theirTurn();
  if (mark === shownUnsent) return;
  shownUnsent = mark;
  if (!returned) return $('unsent').replaceChildren();
  const { kind, choices } = returned;
  const words = element('p', 'words', '', returned.language);
  words.append(...returned.words.flatMap((word) => [element(word.flagged ? 'mark' : 'span', '', word.text), ' ']));
  if (!returned.words.length) words.textContent = returned.text;
  const title = { details: 'choose_details', unsure: 'unsure_title' }[kind] ?? 'choose_hurt';
  const why = { details: 'choose_details_why', unsure: 'unsure_why' }[kind] ?? 'choose_hurt_why';
  const steps = element('div', 'actions', '');
  const add = (choice, className, ...content) => {
    const button = element('button', className, '');
    button.append(...content);
    button.addEventListener('click', () => send('/choice', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ choice }) }));
    steps.append(button);
  };
  if (choices.includes('beep')) add('beep', 'main', returned.typed ? say('leave_out') : say('beep_it'));
  if (choices.includes('kinder')) add('kinder', 'plain', say('use_kinder'), element('span', 'kinder', returned.kinder, returned.language));
  $('unsent').replaceChildren(
    element('h2', '', say(title)), words, element('p', '', say(!choices.length && kind !== 'unsure' ? 'choose_cannot' : why)), steps,
    element('p', 'note', [say('not_sent'), choices.length && say('say_otherwise')].filter(Boolean).join(' ')),
  );
}

function status() {
  const { state } = now, blanks = { name: name() };
  if (!now.connected) return say('live_connecting');
  if (now.sending || (state.turn === 'mine' && state.checking)) return say('live_sending');
  if (now.recording) return say('live_mine');
  if (!state.other.here) return say('live_away', blanks);
  if (theirTurn()) return say(state.checking ? 'live_coming' : 'live_theirs', blanks);
  if (state.other.typing) return say('live_typing', blanks);
  const last = state.turns.at(-1);
  return !last ? say('live_start') : last.mine ? say('live_wait', blanks) : say('live_your_turn');
}

function drawTalk() {
  const { state } = now;
  $('other-name').textContent = name();
  $('other-speaks').textContent = `${about('speaks', state.other.language, now.language)}.`;
  $('invented').hidden = !state.other.sample;
  $('not-kept').hidden = state.turns.length > 0;
  drawTurns();
  drawUnsent();
  const words = status();
  if ($('status').textContent !== words) $('status').textContent = words;
  $('status').dataset.whose = theirTurn() ? 'theirs' : 'mine';
  drawTime();
}

function drawTime() {
  const left = Math.max(0, Math.round((now.ends - Date.now()) / 1000));
  $('time-left').textContent = say('time_left', { time: `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}` });
  $('time-left').classList.toggle('soon', left <= 120);
}

function draw() {
  drawTexts(now.language);
  if (now.state && now.screen === 'talk') drawTalk();
  const shown = `end_${now.end}`;
  $('end-title').textContent = now.reported ? say('end_reported') : say(['report', 'help'].includes(now.end) ? 'end_left' : shown);
  $('end-why').hidden = now.end !== 'hate';
  $('end-why').textContent = say('end_hate_note');
  $('end-note').hidden = ['over', 'moved'].includes(now.end);
  $('end-ways').hidden = framed;
  $('end-report').hidden = framed || now.reported || ['over', 'moved'].includes(now.end);
  $('report-note').textContent = say(now.over ? 'report_note_after' : 'report_note');
  $('help-back').textContent = say(now.over ? 'go_back' : 'back_to_talk');
  const told = now.state?.role === 'teller';
  $('to-my-story').hidden = !told;
  $('to-stories').hidden = told;
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) paint(section.dataset.sky);
  }
  $('get-help').hidden = now.screen === 'help';
  $('busy').textContent = now.screen === null ? say('live_connecting') : now.warned && now.screen === 'talk' ? say('two_left') : '';
  drawProblem(now.problem, now.language);
  speaker.draw();
  sounds.draw();
}

// ---------- buttons

const on = (id, action) => $(id).addEventListener('click', action);
on('get-help', () => needHelp());
on('problem-help', () => needHelp());
on('help-back', closeIt);
on('leave', () => connection.send({ type: 'leave' }));
on('report', () => go('report'));
on('end-report', () => go('report'));
on('report-back', closeIt);
on('to-my-story', () => history.go(OVER_IT.includes(history.state?.screen) ? -2 : -1));
for (const button of document.querySelectorAll('[data-report]')) {
  button.addEventListener('click', async () => {
    now.problem = null;
    now.reported = true; // the talk may end before the answer comes back
    try {
      await live('/report', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ reason: button.dataset.report }) });
      if (now.over) closeIt();
    } catch (problem) {
      Object.assign(now, { reported: false, problem });
      draw();
    }
  });
}
whenTextsArrive(draw);
$('language').addEventListener('change', (event) => { now.language = event.target.value; keepLanguage(now.language); draw(); });
// On the Try both sides page, the language is chosen outside this frame.
addEventListener('storage', () => { now.language = firstLanguage(); draw(); });
setInterval(() => {
  if (now.state && now.screen === 'talk') drawTime();
  if (now.warned && now.ends - Date.now() < 110000) { now.warned = false; draw(); }
}, 1000);

document.body.classList.toggle('framed', framed);
if (seat) draw(); else go('end');
