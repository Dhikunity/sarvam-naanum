import { connect } from './connection.js';
import { createBeside } from './beside.js';
import { createFeed, FACES, nameIcons } from './feed.js';
import { about, isQuestion, shownIn, t, translatedNote } from './i18n.js';
import { forgetCarried } from './held.js';
import { pathOf } from './kolam.js';
import { fillLanguages, languageOf, htmlLang, nameOf } from './languages.js';
import { circle } from './line.js';
import { arrive, createBridge, createKolam, createLooking, createTurning, petals } from './motion.js';
import { createNotices } from './notices.js';
import { smaller } from './photo.js';
import { createSpeakOut } from './speakout.js';
import { call, callSound, createSpeaker, drawProblem, drawTexts, firstLanguage, forgetVoice, keepLanguage, keptVoices, sendLink, stillWaiting, whenTextsArrive, scrollPage } from './page.js';

const $ = (id) => document.getElementById(id);
const PLAY = 'M8 5v14l11.5-7z', PAUSE = 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z';
const audio = $('audio');

// Everything lives here and is gone when the page closes. Only the chosen language is remembered.
const now = {
  screen: null, language: firstLanguage(), busy: null, problem: null,
  message: null,   // what the person shared, waiting for "Yes, that's it"
  flagged: null,   // the message that brought up the help screen
  letter: null,    // what a photographed letter is about: {about, language, facts, words}
  picked: null,    // the topic someone chose, which what they say next is about
  results: null,   // everyone Find found, the best first
  story: null, others: [], different: false,
  question: null, questionLanguage: null, clip: null, // clip is null when the question has no answer
  theirs: null,    // the translation in their own voice, once it has been made: {language, url}
  showOriginal: false, played: false, reached: new Set(), felt: false, thanks: false,
  closest: null,
  both: false,     // whether the Try both sides page is on
  free: null,      // the story whose teller is free to talk right now
  declined: false, answerBy: 0,
  sent: null,      // what became of the question sent to this person: 'sent', 'reword', 'refused' or 'full'
  mine: [],        // this browser's own voices, and how each is doing
  today: null,     // the question everybody gets, and who to hear about it: {question, questions, voices}
  timeline: null,  // what this browser saved and reposted: {saved, reposted, link}
  passedOn: null,  // reposts that someone sent a link to
  tapping: false, copied: null,
  replies: [],     // replies to this browser's questions that haven't been opened: {id, nickname}
};
let request = 0; // answers to anything the person has moved on from are dropped

const say = (key, blanks) => t(key, now.language, blanks);

// ---------- talking to the server

const post = (path, body) => call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

/** Runs one request at a time. Shows what is happening, then either the result or a plain reason. */
async function work(busy, ask, use) {
  const mine = ++request;
  hush();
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
  stopAsking();
  hush();
}

function hush() { // nothing plays, and no microphone stays on behind another screen
  audio.pause();
  feed.pause();
  speakers.forEach((speaker) => speaker.cancel());
  speakOut.cancel();
}

// ---------- moving between screens

function go(screen, { remember = true } = {}) {
  speakers.forEach((speaker) => speaker.cancel());
  if (screen !== now.screen && remember) history.pushState({ screen }, '');
  now.screen = screen;
  draw();
  scrollPage(0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  arrive(section);
  if (screen === 'home') lookForVoices();
  if (screen === 'find') pattern.begin();
  if (screen === 'timeline') { lookAtTimeline(); notices.look(); }
  section.querySelector('h1').focus({ preventScroll: true });
}

addEventListener('popstate', (event) => {
  const screen = event.state?.screen ?? 'home';
  const ready = { said: now.message, letter: true, results: now.results, story: now.story, meet: now.free, theirs: now.passedOn }[screen] !== null && screen !== 'asking';
  leave();
  go(ready ? screen : 'home', { remember: false });
});

// ---------- what the person does

function hear(blob, use) {
  const form = new FormData();
  form.append('audio', blob, 'speech');
  form.append('language', now.language);
  work('writing_down', () => call('/hear', { method: 'POST', body: form }), ({ text, language, said }) => {
    setLanguage(language); // answer people in the language they speak
    use({ text, language, said }); // `said` holds their exact words, when Sarvam Dictate tidied them
  });
}

function typed(text) {
  const language = languageOf(text, now.language);
  setLanguage(language);
  return { text, language };
}

function share(message, safe = false) {
  now.message = message;
  work('finding', () => post('/share', { text: message.text, language: message.language, safe_once: safe }), (result) => found(result, () => share(message, true)));
}

function readLetter(file, safe = false) {
  const language = now.language;
  work('reading_letter', async () => {
    const form = new FormData();
    form.append('photo', await smaller(file), 'letter');
    form.append('written', $('letter-language').value);
    form.append('lang', language);
    form.append('safe_once', safe);
    return call('/letter', { method: 'POST', body: form });
  }, (result) => {
    if (result.result === 'help') return needHelp(() => { go('letter'); readLetter(file, true); });
    now.letter = { ...result, language };
    draw();
    scrollPage(0);
    $('letter-heading').focus();
  });
}

function drawLetter() {
  const { letter } = now;
  $('letter-ask').hidden = Boolean(letter);
  $('letter-read').hidden = !letter;
  $('letter-photo').disabled = Boolean(now.busy);
  if (!letter) return;
  $('letter-about').textContent = letter.about;
  $('letter-about').lang = htmlLang(letter.language);
  $('letter-facts-holder').hidden = !letter.facts.length;
  $('letter-facts').replaceChildren(...letter.facts.map((fact) => Object.assign(document.createElement('li'), { textContent: fact })));
  $('letter-words').textContent = letter.words;
}

function found(result, again) {
  if (result.result === 'help') return needHelp(again);
  if (result.result === 'found') {
    now.results = result.voices;
    speakers.forEach((speaker) => speaker.clear());
    return go('results');
  }
  now.closest = result.closest ?? null;
  go('none');
}

function openStory(story, { others = [], different = false } = {}) {
  Object.assign(now, { story, others, different, question: null, sent: null, felt: false, free: null, declined: false });
  whoIsFree();
  openClip(story.clip);
  speakers.forEach((speaker) => speaker.clear());
  go('story');
}

function openClip(clip) {
  Object.assign(now, { clip, showOriginal: false, played: false, thanks: false, copied: null });
  forgetTheirs();
  if (clip) { audio.src = clip.audio; } else { audio.removeAttribute('src'); audio.load(); }
  if (clip) { clip.shownIn ??= now.language; refreshCaption(); }
}

// ---------- today's question, the voices to hear, and what people do with them

const read = (path) => call(`${path}${path.includes('?') ? '&' : '?'}lang=${now.language}`);

/** Lists fill themselves in quietly. If they can't, whatever was there stays. */
async function lookForVoices(question = now.today?.question) {
  const [today, mine] = await Promise.all([read(`/voices${question ? `?question=${question}` : ''}`).catch(() => null), myVoices()]);
  now.mine = mine;
  if (!today || (question && now.today && now.today.question !== question)) return; // another topic was chosen meanwhile
  now.today = today;
  if (now.screen === 'home') draw();
}

async function lookAtTimeline() {
  const [marked, mine] = await Promise.all([read('/timeline').catch(() => now.timeline), myVoices()]);
  if (marked) now.timeline = { ...marked, mine };
  if (now.screen === 'timeline') draw();
}

/** This person's own voices, and how each is doing. One that has been removed is forgotten here too. */
async function myVoices() {
  const found = await Promise.all(keptVoices().slice(0, 20).map(async (voice) => {
    try { return { ...voice, story: await call('/teller', { headers: { 'X-Naanum-Story': voice.key } }) }; } catch ({ code }) {
      if (code !== 'gone') return voice;
      forgetVoice(voice.key);
      return null;
    }
  }));
  return found.filter(Boolean);
}

function openTheirs(link) {
  work('finding', () => read(`/timelines/${encodeURIComponent(link)}`), ({ reposted }) => { now.passedOn = reposted; go('theirs'); });
}

/** Opens one voice on its own, to respond or to ask that person something. The ones after it in the list come next. */
function openVoice(id, rows = [], use = () => {}) {
  const after = rows.slice(rows.findIndex((voice) => voice.id === id) + 1).map((voice) => voice.id);
  work('finding', () => read(`/stories/${id}`), (story) => { openStory(story, { others: after }); use(); });
}

async function tap(voice, kind, button) {
  const taken = voice.mine.includes(kind);
  if (now.tapping) return;
  now.tapping = true;
  try {
    Object.assign(voice, await call(`/stories/${voice.id}/${kind}`, { method: taken ? 'DELETE' : 'POST' }));
    if (kind === 'naanum' && !taken) petals(button);
  } catch (problem) { now.problem = problem; }
  now.tapping = false;
  draw();
}

/** `what` is remembered, so that the right button can say the link was copied. */
async function send(what, path, text) {
  now.copied = (await sendLink(`${location.origin}${path}`, text)) ? what : null;
  draw();
}
const sendVoice = (voice) => send(voice.id, `/?voice=${voice.id}`, isQuestion(voice.answers) ? say(`q_${voice.answers}`) : 'Naanum');

const waiting = $('waiting'); // before the first voice: their own, while a person still listens to it
const last = $('last'); // after the last voice, it is their turn
createTurning($('my-ring'));
const feed = createFeed({
  audio: $('feed-audio'), call,
  language: () => now.language, busy: () => Boolean(now.busy),
  topic: () => (now.screen === 'home' ? now.today?.question : null),
  under: () => (now.screen === 'story' ? now.story?.id : null),
  onPlay: () => audio.pause(), onTap: tap, onHelp: () => needHelp(),
  onOpen: (voice, rows) => openVoice(voice.id, rows, () => $('responding').scrollIntoView()), // they came to respond
  onProblem: (problem) => { now.problem = problem; draw(); },
});

const heardBy = ({ heard, naanum, reposted, responded }) => [
  heard ? say('heard_by', { count: heard }) : !naanum && !reposted && say('first_listener'),
  naanum && say('naanum_by', { count: naanum }), reposted && say('passed_by', { count: reposted }), responded && say('responded_by', { count: responded }),
].filter(Boolean).join('. ');

/** What the next voice is about: anything, unless they chose a topic. */
const next = () => (now.screen === 'home' && now.picked) || 'open';

function drawTopics() {
  const { question, questions } = now.today, key = questions.join() + now.language + document.documentElement.lang;
  if ($('topics').dataset.shown !== key) {
    $('topics').dataset.shown = key;
    $('topics').replaceChildren(...questions.map((name) => new Option(say(`t_${name}`), name)));
  }
  $('topics').value = question;
  $('topics').hidden = !questions.length;
}
$('topics').addEventListener('change', ({ target: { value } }) => {
  feed.pause();
  now.copied = null;
  now.picked = now.today.question = value;
  now.today.voices = null;
  draw();
  lookForVoices(value);
});

function drawToday() {
  const { question, voices, more = [] } = now.today;
  drawTopics();
  $('today').textContent = say(`q_${question}`);
  $('last-question').textContent = say(`q_${next()}`);
  const own = voices ? stillWaiting(now.mine) : [];
  $('waiting-voices').replaceChildren(...own.slice(0, 2).map(ownCard));
  $('feed-lead').hidden = !voices || Boolean(voices.length || own.length);
  $('feed-lead').textContent = say('feed_empty');
  last.hidden = !voices; // so that it isn't the first thing to flash up
  waiting.hidden = !own.length;
  if (voices !== now.drawn) { now.drawn = voices; now.rows = [...(voices ?? []), ...(voices ? more : [])]; } // the same list until the server sends another
  feed.list($('feed'), now.rows ?? [], last, waiting);
  $('send-today').textContent = now.copied === 'today' ? say('link_ready') : say('send_topic');
}

/** One of this person's own voices, in their words, and how it is doing. */
function ownCard({ key, nickname, answers, to, story }) {
  const item = document.createElement('li'), link = Object.assign(document.createElement('a'), { className: 'voice-card', href: `/tell#${encodeURIComponent(key)}` });
  const line = (className, words, lang) => link.append(Object.assign(document.createElement('span'), { className, textContent: words, ...(lang ? { lang: htmlLang(lang) } : {}) }));
  line('name', to ? say('response_to', { name: to }) : isQuestion(answers) ? say(`q_${answers}`) : nickname);
  const words = story?.clips[0]?.captions[story.language]?.text;
  if (words) line('said', words, story.language);
  if (story) line('note', story.status === 'published' ? heardBy({ ...story, heard: story.reach }) : say({ draft: 'mine_draft', review: 'mine_review', declined: 'mine_declined' }[story.status] ?? 'mine_draft'));
  item.append(link);
  return item;
}

const notices = createNotices($('notices'), { say, language: () => now.language, voices: () => keptVoices().map(({ key }) => key) });

function drawTimeline() {
  notices.draw();
  const { saved, reposted, mine } = now.timeline ?? { saved: [], reposted: [], mine: [] };
  $('timeline-empty').hidden = !now.timeline || Boolean(saved.length || reposted.length || mine.length);
  $('timeline-saved').hidden = !saved.length;
  $('timeline-reposted').hidden = !reposted.length;
  $('timeline-mine').hidden = !mine.length;
  const sum = (count) => mine.reduce((all, { story }) => all + (story?.[count] ?? 0), 0);
  $('stat-voices').textContent = mine.length;
  $('stat-heard').textContent = sum('reach');
  $('stat-naanum').textContent = sum('naanum');
  feed.list($('saved'), saved);
  feed.list($('reposted'), reposted);
  $('mine').replaceChildren(...mine.map(ownCard));
  $('send-timeline').textContent = now.copied === 'timeline' ? say('link_ready') : say('timeline_send');
}

function forgetTheirs() {
  if (now.theirs) URL.revokeObjectURL(now.theirs.url);
  now.theirs = null;
}
const inTheirVoice = () => now.theirs !== null && audio.getAttribute('src') === now.theirs.url;

/** Plays or pauses one of the two sounds: the recording, or the translation in their own voice. */
function playSound(url) {
  if (audio.getAttribute('src') !== url) audio.src = url;
  else if (!audio.paused) return audio.pause();
  now.problem = null;
  feed.pause(); // someone's response may be playing
  audio.play().catch(() => {}); // a phone may want one more touch
}

function hearTheirs() {
  const { clip, language } = now;
  if (now.theirs) return playSound(now.theirs.url);
  work('making_voice', () => callSound(`/clips/${clip.id}/voice?lang=${language}`, { method: 'POST' }), (sound) => {
    now.theirs = { url: URL.createObjectURL(sound) };
    playSound(now.theirs.url);
  });
}

function askPerson(message, safe = false) {
  const { story } = now;
  work('finding_answer', () => post(`/stories/${story.id}/ask`, { text: message.text, language: message.language, safe_once: safe }), (result) => {
    if (result.result === 'help') return needHelp(() => { go('story'); askPerson(message, true); });
    Object.assign(now, { question: message.text, questionLanguage: message.language, sent: null });
    $('send').elements.text.value = message.text;
    whoIsFree();
    speakers[1].clear();
    openClip(result.clip ?? null);
    if (now.screen !== 'story') go('story');
    $('story-question').scrollIntoView({ block: 'center' });
    // Browsers may refuse to start sound by themselves. The Listen button is there for that.
    if (result.clip) audio.play().catch(() => {});
  });
}

function sendQuestion() {
  const { story } = now, form = $('send').elements, text = form.text.value.trim();
  if (!text) return form.text.focus();
  const language = text === now.question ? now.questionLanguage : languageOf(text, now.language);
  const message = { text, language, adult: form.adult.checked };
  work('sending', () => post(`/stories/${story.id}/questions`, message), ({ result }) => {
    if (result === 'help') return needHelp();
    Object.assign(now, { sent: result, question: text, questionLanguage: language });
  });
}

async function lookForReplies() {
  const { replies } = await call('/replies').catch(() => ({ replies: now.replies }));
  now.replies = replies;
  if (now.screen === 'home') draw();
}

function openReply(id) {
  const forget = () => { now.replies = now.replies.filter((reply) => reply.id !== id); };
  work('finding', () => post(`/replies/${id}/open?lang=${now.language}`), ({ question, story, clip }) => {
    forget();
    openStory(story, { different: true });
    now.question = question;
    openClip(clip);
  }).then(() => { if (now.problem?.code === 'gone') { forget(); draw(); } });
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
  keepLanguage(language);
  draw();
}

async function refreshCaption() {
  const { clip, language } = now;
  if (!clip || clip.shownIn === language) return;
  if (inTheirVoice()) audio.src = clip.audio; // that one was in the language before
  forgetTheirs();
  try {
    const { caption, own_voice } = await call(`/clips/${clip.id}?lang=${language}`);
    if (now.language !== language) return;
    Object.assign(clip, { caption, own_voice, shownIn: language });
  } catch (error) { now.problem = error; }
  draw();
}

// ---------- talking live

// A link with a room code lets someone see who is free to talk. The code stays in this tab, not in the address.
function roomCode() {
  const given = new URLSearchParams(location.hash.slice(1)).get('room');
  if (given) {
    sessionStorage.setItem('room', given);
    history.replaceState(history.state, '', '/');
  }
  return sessionStorage.getItem('room');
}

async function whoIsFree() {
  const { story } = now, code = roomCode();
  if (!story || !code || story.is_sample) return;
  const { available } = await post('/live/available', { code, story: story.id }).catch(() => ({ available: false }));
  if (now.story !== story) return;
  now.free = available ? story.id : null;
  if (now.screen === 'story') draw();
}
setInterval(() => { if (now.screen === 'story' && !document.hidden) whoIsFree(); }, 10000);

let asking = null;
function stopAsking() { asking?.close(); asking = null; }

function askToTalk() {
  const declined = () => { stopAsking(); Object.assign(now, { free: null, declined: true }); go('story'); };
  Object.assign(now, { declined: false, answerBy: Date.now() + 60000 });
  asking = connect({ as: 'seeker', code: roomCode(), story: now.story.id, language: now.language, adult: true }, {
    onAway: () => { if (asking) declined(); },
    onMessage({ type, seat, left }) {
      if (type === 'waiting') now.answerBy = Date.now() + left * 1000;
      if (type === 'declined' || type === 'refused') declined();
      if (type === 'seat') { sessionStorage.setItem('seat', seat); location.assign('/live'); }
    },
  });
  go('asking');
}

const drawAsking = () => { $('asking-left').textContent = say('asking_left', { count: Math.max(0, Math.ceil((now.answerBy - Date.now()) / 1000)) }); };
setInterval(() => { if (now.screen === 'asking') drawAsking(); }, 1000);

// ---------- the buttons to hold, and the boxes to type in

const speakerFor = (holder, label, send) => createSpeaker(holder, {
  say, label, draw,
  busy: () => Boolean(now.busy),
  onStart: () => { audio.pause(); now.problem = null; },
  onBlob: (blob) => hear(blob, send),
  onText: (text) => send(typed(text), true),
  onError: (code) => { now.problem = { code }; draw(); },
});

const speakers = [];
speakers.push(
  // Spoken words are shown first, because the computer may have misheard. Typed words are already theirs.
  speakerFor($('home-speaker'), () => say('ask'),
    (message, sure) => { if (sure) return share(message); hold(message); }),
  speakerFor($('ask-speaker'), () => say('your_question'), (message) => askPerson(message)),
);

/** Shows someone what was heard, and waits for their yes. */
function hold(message) { now.message = message; editing(false); go('said'); }

function editing(on) {
  $('said-edit').hidden = !on;
  $('said-words').hidden = $('said-change').hidden = on;
  if (on) { $('said-edit').value = now.message.text; $('said-edit').focus(); }
}

// Hold and speak, from any screen. What is said there is about anything, unless they are in a topic they chose.
// The one thing to know, said once on each phone.
function rememberCoach() { try { localStorage.setItem('coached', 'yes'); } catch { /* storage can be switched off */ } }
const coached = () => { try { return localStorage.getItem('coached'); } catch { return null; } };
$('coach').hidden = Boolean(coached());
$('coach-close').addEventListener('click', () => { $('coach').hidden = true; rememberCoach(); });

const speakOut = createSpeakOut({
  say,
  onStart() { audio.pause(); feed.pause(); now.problem = null; $('coach').hidden = true; rememberCoach(); },
  onError(code) { now.problem = { code }; draw(); },
});
const answering = (question) => ({ href: `/tell?q=${question}`, title: say(`q_${question}`) });
const answerable = () => now.screen === 'story' && now.story && !now.story.to; // people respond to the first voice, not to each other's responses
const toThem = () => ({ href: `/tell?to=${now.story.id}`, title: say('respond_title', { name: now.story.nickname }) });
speakOut.attach($('speak-out'), () => (answerable() ? toThem() : answering(next())));
speakOut.attach($('respond'), toThem);
speakOut.attach($('free-seat'), toThem);

const pattern = createKolam($('kolam'), $('home-speaker'));
const looking = createLooking($('looking'));

// ---------- the sound

/** Them in the middle, and everyone who answered around them. A tap on someone plays their answer. */
function drawPeople() {
  const { story } = now, { line, dots, taken } = circle(story.responses.length);
  const key = [story.id, ...story.responses.map(({ id }) => id), now.language, document.documentElement.lang].join();
  $('free-seat').hidden = Boolean(story.to);
  $('free-seat').setAttribute('aria-label', say('respond_voice'));
  if ($('people').dataset.shown === key) return;
  $('people').dataset.shown = key;
  $('story-letter').textContent = [...story.nickname][0].toUpperCase();
  $('play').dataset.colour = $('people').querySelector('.around').dataset.colour = story.id % FACES;
  for (const path of $('people').querySelectorAll(':scope > svg path')) path.setAttribute('d', pathOf(line));
  $('seats').replaceChildren(...dots.slice(1).map(([x, y], i) => {
    const one = i < taken && story.responses[i], seat = Object.assign(document.createElement(one ? 'button' : 'span'), { className: 'seat' });
    seat.style.left = `${50 + x / 2.5}%`;
    seat.style.top = `${50 + y / 2.5}%`;
    if (!one) return seat;
    seat.textContent = [...one.nickname][0].toUpperCase();
    seat.dataset.colour = one.id % FACES;
    seat.setAttribute('aria-label', `${say('listen')}: ${one.nickname}`);
    seat.addEventListener('click', () => feed.hear($('responses'), one.id));
    return seat;
  }));
}

function drawProgress() {
  const heard = audio.duration ? audio.currentTime / audio.duration : 0;
  const line = $('people').querySelector('.around');
  line.style.strokeDasharray = `${heard} 2`;
  line.style.opacity = heard > 0 ? 1 : 0;
  const theirs = inTheirVoice(), on = !audio.paused;
  $('play-shape').setAttribute('d', on && !theirs ? PAUSE : PLAY);
  $('play').setAttribute('aria-label', [on && !theirs ? say('pause') : say('listen'), now.story?.nickname].filter(Boolean).join(': '));
  if (now.story) $('hear-theirs').textContent = on && theirs ? say('pause') : say('hear_them_in', { name: now.story.nickname, language: nameOf(now.language, shownIn('hear_them_in', now.language)) });
}

audio.addEventListener('timeupdate', () => {
  drawProgress();
  const { story, clip } = now;
  if (!clip || clip.id !== story.clip.id || now.reached.has(story.id) || !(audio.currentTime >= audio.duration / 2)) return;
  now.reached.add(story.id);
  call(`/stories/${story.id}/reached?lang=${now.language}`, { method: 'POST' }).then((counts) => { Object.assign(story, counts); draw(); }, () => {}); // only a count, so never worth an error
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
  drawTexts(now.language);
  $('language').disabled = Boolean(now.busy); // an answer on its way is in the language it was asked in
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) document.body.dataset.sky = section.dataset.sky;
  }
  for (const button of document.querySelectorAll('main .actions button, .chip')) button.disabled = Boolean(now.busy);
  $('help-back').disabled = $('im-safe').disabled = false;
  $('get-help').hidden = now.screen === 'help';

  pattern.look(Boolean(now.busy) && now.screen === 'find');
  looking(now.busy === 'finding');
  $('busy').textContent = now.busy ? say(now.busy, { name: now.story?.nickname }) : '';
  drawProblem(now.problem, now.language);
  speakers.forEach((speaker) => speaker.draw());

  if (now.message) { $('said-words').textContent = now.message.text; $('said-words').lang = htmlLang(now.message.language); }
  $('said-tidied').hidden = !now.message?.said || !$('said-edit').hidden;
  if (now.screen === 'letter') drawLetter();
  if (now.story) drawStory();
  $('replies').hidden = !now.replies.length;
  $('replies').replaceChildren(...now.replies.map(({ id, nickname }) => {
    const button = document.createElement('button');
    Object.assign(button, { className: 'main', textContent: say('reply_ready', { name: nickname }), disabled: Boolean(now.busy) });
    button.addEventListener('click', () => openReply(id));
    return button;
  }));
  $('closest').hidden = !now.closest;
  if (now.closest) $('closest-hear').textContent = say('hear_person', { name: now.closest.nickname });
  if (now.today) drawToday();
  if (now.results) {
    $('results-title').textContent = now.results.length === 1 ? say('found_one') : say('found_many', { count: now.results.length });
    $('results-said').hidden = !now.message;
    $('results-said').textContent = now.message ? `“${now.message.text}”` : '';
    $('results-said').lang = now.message ? htmlLang(now.message.language) : '';
    feed.list($('results'), now.results);
  }
  if (now.screen === 'timeline') drawTimeline();
  if (now.passedOn) {
    $('theirs-note').textContent = now.passedOn.length ? say('timeline_theirs_note') : say('timeline_theirs_empty');
    feed.list($('theirs'), now.passedOn);
  }
  $('im-safe').hidden = !now.flagged;
  $('tabs').hidden = ['help', 'meet', 'asking'].includes(now.screen);
  $('coach').classList.toggle('away', now.screen !== 'home');
  for (const link of document.querySelectorAll('[data-tab]')) {
    if (link.dataset.tab === { home: 'feed', find: 'find', said: 'find', results: 'find', letter: 'find', none: 'find', timeline: 'timeline' }[now.screen]) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  $('home-both').hidden = $('try-both').hidden = !now.both;
}

function drawStory() {
  const { story, clip, question } = now;
  const name = story.nickname;
  const text = (id, value) => { $(id).textContent = value ?? ''; $(id).hidden = !value; };
  text('story-title', now.different || question || story.answers ? name : say('been_through', { name }));
  text('story-speaks', [about('speaks', story.language, now.language), now.different && say('different_story')].filter(Boolean).join('. '));
  $('story-sample').hidden = !story.is_sample;
  $('legal-help').hidden = story.theme !== 'legal';
  $('abroad-help').hidden = story.theme !== 'abroad';
  text('story-answers', !question && isQuestion(story.answers) && say(`q_${story.answers}`));
  text('story-question', question);
  $('story-help').hidden = !story.show_help;
  text('ask-title', say('ask_person', { name }));
  text('back-to-story', question && say('back_to_story', { name }));
  $('someone-else').hidden = !now.others.length;
  text('story-to', story.to && say('response_to', { name: story.to.nickname }));
  $('responding').hidden = Boolean(story.to);
  $('responses-title').textContent = story.responses.length ? say('responses') : say('respond_first', { name });
  feed.list($('responses'), story.responses);
  $('respond').textContent = say('respond_voice');
  $('free-now').hidden = now.free !== story.id && !now.declined;
  $('free-now').classList.toggle('declined', now.declined);
  $('free-title').textContent = now.declined ? say('declined', { name }) : say('available_now', { name });
  $('free-talk').hidden = $('free-title').nextElementSibling.hidden = now.declined;
  $('free-talk').textContent = $('meet-title').textContent = say('talk_to', { name });
  $('asking-title').textContent = say('asking_them', { name });
  drawAsking();

  $('clip').hidden = !clip;
  $('unanswered').hidden = Boolean(clip);
  text('unanswered-title', now.sent !== 'sent' && say('unanswered', { name }));
  const canSend = story.takes_questions && !['sent', 'full'].includes(now.sent);
  text('unanswered-more', now.sent ? null : canSend ? say('unanswered_send', { name }) : say('unanswered_more'));
  $('send').hidden = !canSend;
  $('send-question').textContent = say('send_question', { name });
  $('send-question').disabled = Boolean(now.busy);
  $('sent').textContent = now.sent ? say(`question_${now.sent}`, { name }) : '';
  if (!clip) return;
  $('counts').textContent = now.copied === story.id ? say('link_ready') : heardBy(story);
  nameIcons($('story-does'), story, say, { busy: Boolean(now.busy) });
  drawPeople();
  drawProgress();
  text('voice-note', clip.computer_voice && (story.is_sample ? say('computer_voice') : say('computer_voice_real')));
  text('caption', clip.caption?.text ?? say('no_caption'));
  $('caption').lang = htmlLang(clip.caption ? now.language : document.documentElement.lang);
  const translated = clip.caption && now.language !== story.language;
  text('caption-notes', clip.caption && [
    translated && clip.caption.automatic && translatedNote(story.language, now.language, now.language), clip.beeped && (clip.computer_voice ? say('left_out') : say('beeped')), clip.caption.softened && say('softened'),
  ].filter(Boolean).join('. '));
  $('their-voice').hidden = !clip.own_voice || clip.shownIn !== now.language;
  $('hear-theirs').disabled = Boolean(now.busy);
  text('their-voice-note', say('their_voice_note', { name }));
  const canShow = clip.original && now.language !== story.language;
  text('show-original', canShow && (now.showOriginal ? say('hide_original') : about('show', story.language, now.language)));
  $('show-original').setAttribute('aria-expanded', now.showOriginal);
  $('original').hidden = !(canShow && now.showOriginal);
  if (clip.original) { $('original').textContent = clip.original.text; $('original').lang = htmlLang(clip.original.language); }
  $('feeling').hidden = !(now.thanks || (now.played && !now.felt));
  $('feeling-answers').hidden = Boolean(now.thanks);
  $('tell-too').hidden = !now.thanks && !now.played;
  $('tell-too').href = isQuestion(story.answers) ? `/tell?q=${story.answers}` : '/tell';
  $('tell-too').textContent = isQuestion(story.answers) ? say('answer_too') : say('leave_story');
  if (now.thanks) $('feeling-text').textContent = now.thanks === 'no' ? say('feeling_thanks') : say('feeling_lifted');
}

// ---------- buttons

const on = (id, action) => $(id).addEventListener('click', action);
const startAgain = () => { leave(); now.copied = null; go('home'); lookForReplies(); };
const findAgain = () => { leave(); go('find'); };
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
on('said-again', findAgain);
on('said-change', () => { editing(true); draw(); });
on('said-exact', () => hold({ text: now.message.said, language: now.message.language }));
on('to-letter', () => { leave(); now.letter = null; go('letter'); });
on('letter-back', () => history.back());
on('letter-again', () => { now.letter = null; draw(); });
on('letter-find', () => share({ text: now.letter.about, language: now.letter.language }));
$('letter-photo').addEventListener('change', (event) => {
  const [file] = event.target.files;
  event.target.value = ''; // so that the same photo can be tried again
  if (file) readLetter(file);
});
on('none-again', findAgain);
on('results-again', findAgain);
on('story-to', () => openVoice(now.story.to.id));
on('closest-hear', () => openStory(now.closest, { different: true }));
on('someone-else', hearSomeoneElse);
on('back-to-story', () => { now.question = null; openClip(now.story.clip); draw(); scrollPage(0); });
on('show-original', () => { now.showOriginal = !now.showOriginal; draw(); });
on('play', () => playSound(now.clip.audio));
on('hear-theirs', hearTheirs);
whenTextsArrive(draw);
$('language').addEventListener('change', (event) => {
  setLanguage(event.target.value);
  refreshCaption();
  if (now.screen === 'home') lookForVoices();
  if (now.screen === 'timeline') lookAtTimeline();
});
on('send-today', () => now.today && send('today', `/?q=${now.today.question}`, say(`q_${now.today.question}`)));
on('send-timeline', () => now.timeline?.link && send('timeline', `/?timeline=${now.timeline.link}`, 'Naanum'));
const tabs = { feed: startAgain, find: findAgain, timeline: () => { leave(); now.copied = null; go('timeline'); } };
for (const link of document.querySelectorAll('[data-tab]')) {
  const open = tabs[link.dataset.tab];
  link.addEventListener('click', (event) => { if (!event.metaKey && !event.ctrlKey && !event.shiftKey) { event.preventDefault(); open(); } });
}
on('timeline-home', startAgain);
on('theirs-home', startAgain);
for (const button of $('story-does').querySelectorAll('[data-do]')) {
  const kind = button.dataset.do;
  button.addEventListener('click', () => (kind === 'send' ? sendVoice(now.story) : tap(now.story, kind, button)));
}
for (const chip of document.querySelectorAll('[data-theme]')) {
  chip.addEventListener('click', () => { now.message = null; work('finding', () => read(`/themes/${chip.dataset.theme}`), found); });
}
for (const chip of document.querySelectorAll('[data-feeling]')) {
  chip.addEventListener('click', () => { now.felt = true; now.thanks = chip.dataset.feeling; if (now.thanks !== 'no') petals(chip); draw(); post('/feeling', { answer: chip.dataset.feeling }).catch(() => {}); });
}

on('free-talk', () => go('meet'));
on('story-back', () => history.back());
on('meet-back', () => history.back());
on('stop-asking', () => { stopAsking(); go('story'); });
$('send').addEventListener('submit', (event) => { event.preventDefault(); sendQuestion(); });
$('meet').addEventListener('submit', (event) => { event.preventDefault(); askToTalk(); });
addEventListener('hashchange', () => { roomCode(); whoIsFree(); });
call('/live').then(({ both }) => { now.both = both; draw(); }).catch(() => {});

createBeside();
fillLanguages($('letter-language'));
createBridge($('bridge'));
roomCode();
const opened = new URLSearchParams(location.search); // links people send: a question, one voice, or someone's reposts
if (isQuestion(opened.get('q'))) now.picked = opened.get('q');
if (now.picked) now.today = { question: opened.get('q'), questions: [], voices: null };
const firstScreen = { find: 'find', timeline: 'timeline' }[opened.get('go')] ?? 'home';
forgetCarried(); // a voice that never reached the next page
history.replaceState({ screen: firstScreen }, '', location.pathname);
go(firstScreen, { remember: false });
lookForReplies();
if (/^\d+$/.test(opened.get('voice') ?? '')) openVoice(Number(opened.get('voice')));
else if (opened.get('timeline')) openTheirs(opened.get('timeline'));
