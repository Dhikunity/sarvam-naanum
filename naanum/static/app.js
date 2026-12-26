import { connect } from './connection.js';
import { about, isQuestion, shownIn, t, translatedNote } from './i18n.js';
import { fillLanguages, languageOf, htmlLang, nameOf } from './languages.js';
import { arrive, createBridge, createDance, createKolam, createLooking, meet, petals } from './motion.js';
import { smaller } from './photo.js';
import { call, callSound, createSpeaker, drawProblem, drawTexts, firstLanguage, keepLanguage, keptVoices, sendLink, whenTextsArrive } from './page.js';

const $ = (id) => document.getElementById(id);
const PLAY = 'M7 4.5v15l12.5-7.5z', PAUSE = 'M6 4.5h4.5v15H6zM13.5 4.5H18v15h-4.5z';
const audio = $('audio');

// Everything lives here and is gone when the page closes. Only the chosen language is remembered.
const now = {
  screen: null, language: firstLanguage(), busy: null, problem: null,
  message: null,   // what the person shared, waiting for "Yes, that's it"
  flagged: null,   // the message that brought up the help screen
  letter: null,    // what a photographed letter is about: {about, language, facts, words}
  story: null, others: [], different: false,
  question: null, questionLanguage: null, clip: null, // clip is null when the question has no answer
  theirs: null,    // the translation in their own voice, once it has been made: {language, url}
  showOriginal: false, played: false, reached: new Set(), felt: false, thanks: false,
  closest: null,
  both: false,     // whether the Try both sides page is on
  free: null,      // the story whose teller is free to talk right now
  declined: false, answerBy: 0,
  sent: null,      // what became of the question sent to this person: 'sent', 'reword', 'refused' or 'full'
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
  speakers.forEach((speaker) => speaker.cancel());
}

// ---------- moving between screens

function go(screen, { remember = true } = {}) {
  speakers.forEach((speaker) => speaker.cancel());
  if (screen !== now.screen && remember) history.pushState({ screen }, '');
  now.screen = screen;
  draw();
  scrollTo(0, 0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  arrive(section);
  if (screen === 'home') { pattern.begin(); lookForVoices(); }
  if (screen === 'timeline') lookAtTimeline();
  if (screen === 'story') meet($('meeting'));
  section.querySelector('h1').focus({ preventScroll: true });
}

addEventListener('popstate', (event) => {
  const screen = event.state?.screen ?? 'home';
  const ready = { said: now.message, letter: true, story: now.story, meet: now.free, theirs: now.passedOn }[screen] !== null && screen !== 'asking';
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
    scrollTo(0, 0);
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
  if (result.result === 'story') return openStory(result.story, { others: result.others });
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
  const today = await read(`/voices${question ? `?question=${question}` : ''}`).catch(() => null);
  if (!today) return;
  now.today = today;
  if (now.screen === 'home') draw();
}

async function lookAtTimeline() {
  now.timeline = await read('/timeline').catch(() => now.timeline);
  if (now.screen === 'timeline') draw();
}

function openTheirs(link) {
  work('finding', () => read(`/timelines/${encodeURIComponent(link)}`), ({ reposted }) => { now.passedOn = reposted; go('theirs'); });
}

/** Opens one voice from a list. The ones after it come next, like episodes. */
function openVoice(id, rows = []) {
  const after = rows.slice(rows.findIndex((voice) => voice.id === id) + 1).map((voice) => voice.id);
  work('finding', () => read(`/stories/${id}`), (story) => {
    openStory(story, { others: after });
    audio.play().catch(() => {}); // a phone may want one more touch
  });
}

async function tap(kind) {
  const { story } = now, taken = story.mine.includes(kind);
  if (now.tapping) return;
  now.tapping = true;
  try {
    Object.assign(story, await call(`/stories/${story.id}/${kind}`, { method: taken ? 'DELETE' : 'POST' }));
    if (kind === 'naanum' && !taken) petals(document.querySelector('[data-tap="naanum"]'));
  } catch (problem) { now.problem = problem; }
  now.tapping = false;
  draw();
}

async function send(what, path, text) {
  now.copied = (await sendLink(`${location.origin}${path}`, text)) ? what : null;
  draw();
}

const heardBy = ({ heard, naanum, reposted }) => [
  heard ? say('heard_by', { count: heard }) : !naanum && !reposted && say('first_listener'),
  naanum && say('naanum_by', { count: naanum }), reposted && say('passed_by', { count: reposted }),
].filter(Boolean).join('. ');

/** Draws a list again only when something in it has changed, so that nobody loses their place in it. */
function drawVoices(id, rows) {
  const holder = $(id), shown = JSON.stringify([rows, now.language, document.documentElement.lang]);
  if (holder.dataset.shown !== shown) {
    holder.dataset.shown = shown;
    holder.replaceChildren(...rows.map((voice) => {
      const item = document.createElement('li'), button = document.createElement('button');
      button.className = 'voice-card';
      const line = (className, words, lang) => {
        const part = Object.assign(document.createElement('span'), { className, textContent: words });
        if (lang) part.lang = lang;
        button.append(part);
      };
      line('name', voice.nickname);
      line('note', about('speaks', voice.language, now.language));
      if (voice.words) line('said', voice.words, htmlLang(now.language));
      line('note', [heardBy(voice), voice.is_sample && say('sample')].filter(Boolean).join('. '));
      button.addEventListener('click', () => openVoice(voice.id, rows));
      item.append(button);
      return item;
    }));
  }
  for (const button of holder.querySelectorAll('button')) button.disabled = Boolean(now.busy);
}

function drawToday() {
  const { question, voices } = now.today;
  $('today').textContent = say(`q_${question}`);
  $('answer-today').href = `/tell?q=${question}`;
  $('feed-lead').textContent = voices.length ? say('feed_lead') : say('feed_empty');
  drawVoices('feed', voices);
  $('send-today').textContent = now.copied === 'today' ? say('link_ready') : say('send_question_on');
}

function drawTimeline() {
  const { saved, reposted } = now.timeline ?? { saved: [], reposted: [] }, mine = keptVoices();
  $('timeline-empty').hidden = !now.timeline || Boolean(saved.length || reposted.length || mine.length);
  $('timeline-saved').hidden = !saved.length;
  $('timeline-reposted').hidden = !reposted.length;
  $('timeline-mine').hidden = !mine.length;
  drawVoices('saved', saved);
  drawVoices('reposted', reposted);
  $('mine').replaceChildren(...mine.map(({ key, nickname, answers }) => {
    const item = document.createElement('li');
    item.append(Object.assign(document.createElement('a'), {
      className: 'voice-card', href: `/tell#${encodeURIComponent(key)}`, textContent: isQuestion(answers) ? say(`q_${answers}`) : nickname }));
    return item;
  }));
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

const pattern = createKolam($('kolam'), $('home-speaker'));
const looking = createLooking($('looking'));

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
  const theirs = inTheirVoice(), on = !audio.paused;
  $('play-shape').setAttribute('d', on && !theirs ? PAUSE : PLAY);
  $('play-text').textContent = on && !theirs ? say('pause') : say('listen');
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

  pattern.look(Boolean(now.busy) && now.screen === 'home');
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
  if (now.screen === 'timeline') drawTimeline();
  if (now.passedOn) {
    $('theirs-note').textContent = now.passedOn.length ? say('timeline_theirs_note') : say('timeline_theirs_empty');
    drawVoices('theirs', now.passedOn);
  }
  $('im-safe').hidden = !now.flagged;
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
  text('story-answers', isQuestion(story.answers) && say(`q_${story.answers}`));
  text('story-question', question);
  $('story-help').hidden = !story.show_help;
  text('ask-title', say('ask_person', { name }));
  text('back-to-story', question && say('back_to_story', { name }));
  $('someone-else').hidden = !now.others.length;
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
  $('counts').textContent = heardBy(story);
  for (const button of document.querySelectorAll('[data-tap]')) {
    const kind = button.dataset.tap, on = story.mine.includes(kind);
    button.setAttribute('aria-pressed', on);
    button.textContent = say({ naanum: 'say_naanum', saved: on ? 'saved' : 'save', reposted: on ? 'reposted' : 'repost' }[kind]);
  }
  $('send-voice').textContent = now.copied === 'voice' ? say('link_ready') : say('send_on');
  if ($('wave').dataset.clip !== String(clip.id)) { drawWave(); $('wave').dataset.clip = clip.id; }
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
const startAgain = () => { leave(); go('home'); lookForReplies(); };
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
on('none-again', startAgain);
on('closest-hear', () => openStory(now.closest, { different: true }));
on('someone-else', hearSomeoneElse);
on('back-to-story', () => { now.question = null; openClip(now.story.clip); draw(); scrollTo(0, 0); });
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
on('another-question', () => {
  const { question, questions } = now.today ?? { questions: [] };
  now.copied = null;
  if (questions.length) lookForVoices(questions[(questions.indexOf(question) + 1) % questions.length]);
});
on('send-today', () => now.today && send('today', `/?q=${now.today.question}`, say(`q_${now.today.question}`)));
on('send-voice', () => send('voice', `/?voice=${now.story.id}`, isQuestion(now.story.answers) ? say(`q_${now.story.answers}`) : 'Naanum'));
on('send-timeline', () => now.timeline?.link && send('timeline', `/?timeline=${now.timeline.link}`, 'Naanum'));
on('to-timeline', () => { leave(); now.copied = null; go('timeline'); });
on('timeline-home', startAgain);
on('theirs-home', startAgain);
for (const button of document.querySelectorAll('[data-tap]')) button.addEventListener('click', () => tap(button.dataset.tap));
for (const chip of document.querySelectorAll('[data-theme]')) {
  chip.addEventListener('click', () => work('finding', () => call(`/themes/${chip.dataset.theme}?lang=${now.language}`), found));
}
for (const chip of document.querySelectorAll('[data-feeling]')) {
  chip.addEventListener('click', () => { now.felt = true; now.thanks = chip.dataset.feeling; if (now.thanks !== 'no') petals(chip); draw(); post('/feeling', { answer: chip.dataset.feeling }).catch(() => {}); });
}

on('free-talk', () => go('meet'));
on('meet-back', () => history.back());
on('stop-asking', () => { stopAsking(); go('story'); });
$('send').addEventListener('submit', (event) => { event.preventDefault(); sendQuestion(); });
$('meet').addEventListener('submit', (event) => { event.preventDefault(); askToTalk(); });
addEventListener('hashchange', () => { roomCode(); whoIsFree(); });
call('/live').then(({ both }) => { now.both = both; draw(); }).catch(() => {});

fillLanguages($('letter-language'));
createDance($('wave'), audio);
createBridge($('bridge'));
roomCode();
const opened = new URLSearchParams(location.search); // links people send: a question, one voice, or someone's reposts
history.replaceState({ screen: 'home' }, '', location.pathname);
if (isQuestion(opened.get('q'))) now.today = { question: opened.get('q'), questions: [], voices: [] };
go('home', { remember: false });
lookForReplies();
if (/^\d+$/.test(opened.get('voice') ?? '')) openVoice(Number(opened.get('voice')));
else if (opened.get('timeline')) openTheirs(opened.get('timeline'));
