import { flower, flowerOf } from './flower.js';
import { createBeside } from './beside.js';
import { carried } from './held.js';
import { arrive, createKolam, createTurning, petals } from './motion.js';
import { connect } from './connection.js';
import { TOPICS, about, isQuestion, t, translatedNote } from './i18n.js';
import { fillLanguages, hasVoice, htmlLang, languageOf, nameOf } from './languages.js';
import { createNotices } from './notices.js';
import { reactions, tongues } from './posted.js';
import { agreed, keepName, myName, rememberAgreed } from './playful.js';
import { call, callSound, createSounds, createSpeaker, drawProblem, drawTexts, firstLanguage, follow, forgetVoice, keepLanguage, keepVoice, keptVoices, leavePage, paint, scrollPage } from './page.js';

const $ = (id) => document.getElementById(id);
const asks = new URLSearchParams(location.search);
const to = /^\d+$/.test(asks.get('to') ?? '') ? asks.get('to') : null; // the voice someone wants to respond to
let topic = to ? null : asks.get('q'); // or a question everybody gets, answered in one go
const audio = $('audio');

const now = {
  screen: null, language: firstLanguage(), busy: null, problem: null,
  key: '',         // the private part of the link. It is stored only if they ask to keep it on this phone.
  story: null, prompt: 1,
  to: null,        // the voice being responded to, when that is what someone came for
  held: null,      // a quick voice that is still only on this phone: {form, sound, words, path}
  asked: null,     // the question being answered, or null when telling the story itself
  redo: false,     // recording this answer again
  end: 'gone',     // which last screen: 'gone' or 'removed'
  afterDanger: false, copied: false,
  brief: false,    // they agreed before, so only what is needed to post stays in view
  keeps: false,    // whether they want this voice in their timeline on this phone
  free: null,      // 'on' while people can see this person is free to talk, 'off' after it has stopped
  wanted: null,    // someone asking to talk: {language, by}
  missed: false,
  doneAt: null,    // the step of the history where this voice was posted. Nothing before it is worth going back to.
};
let request = 0; // answers to anything the person has moved on from are dropped

const say = (key, blanks) => t(key, now.language, blanks);
/** The question of a quick voice, or null for a whole story. */
const quick = () => { const name = now.story ? now.story.answers : topic; return isQuestion(name) ? name : null; };
/** Whom this is a response to: {id, nickname}, or null. */
const respondsTo = () => (now.story ? now.story.to : now.to);
const single = () => Boolean(quick() || respondsTo()); // one answer, recorded before anything is asked
const last = () => (single() ? 1 : 6);
const toWhom = () => (respondsTo().nickname ? say('respond_title', { name: respondsTo().nickname }) : say('respond_gone'));
const promptText = (prompt) => (respondsTo() && prompt === 1 ? toWhom() : quick() && prompt === 1 ? say(`q_${quick()}`) : say(`prompt_${prompt}`));
const clipOf = (prompt) => now.story?.clips.find((clip) => clip.prompt === prompt);
const waitingOf = (prompt) => now.story?.waiting.find((one) => one.prompt === prompt && !one.question);
const questionOf = (id) => now.story?.questions.find((question) => question.id === id);
const replyWaiting = (id) => now.story?.waiting.find((one) => one.question === id);
/** What is being recorded or decided right now: an answer of the story, or a reply to a question. */
const waitingHere = () => (now.asked ? replyWaiting(now.asked) : waitingOf(now.prompt));
const doneHere = () => (now.asked ? questionOf(now.asked)?.reply : clipOf(now.prompt));
const here = () => ({ prompt: now.prompt, asked: now.asked });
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
  if (problem?.code === 'daily_limit' && now.story?.status === 'draft' && now.story.clips.length) {
    now.problem = { ...problem, code: 'saved_today' };
    return go('story'); // where they can share what they have, or copy the link to come back with
  }
  if (!problem) use(result);
  draw();
}

const look = async () => { now.story = await mine(); };

// ---------- moving between screens

const deep = () => history.state?.deep ?? 0; // how many steps into this page we are
/** Back to the page someone came from, past every step of this one. */
function leaveFrom(steps) {
  history.go(-steps - 1);
  const none = setTimeout(() => location.replace('/'), 600); // nothing came before this page
  addEventListener('pagehide', () => clearTimeout(none), { once: true });
}

function go(screen, { prompt = now.prompt, asked = null, redo = false, remember = true } = {}) {
  const moved = prompt !== now.prompt || asked !== now.asked, same = screen === now.screen && !moved;
  audio.pause();
  speaker.cancel();
  if (moved) speaker.clear();
  Object.assign(now, { screen, prompt, asked, redo });
  if (remember && !same) history.pushState({ screen, prompt, asked, deep: deep() + 1 }, '');
  draw();
  scrollPage(0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  if (!same) arrive(section);
  if (screen === 'answer') pattern.begin();
  if (screen === 'story') { notices.look(); $('more').open = !isKept(); }
  section.querySelector('h1').focus({ preventScroll: true });
}

function finish(end) {
  stopTalking();
  forgetVoice(now.key);
  Object.assign(now, { end, busy: null, story: null, key: '', problem: null });
  history.replaceState({ screen: 'end', deep: deep() }, '', '/tell');
  go('end', { remember: false });
}

/** Where to continue when the link is opened again. */
function resume() {
  const { story } = now;
  const [held] = story.waiting;
  if (held) return go('choose', { prompt: held.question ? 1 : held.prompt, asked: held.question, remember: false });
  if (story.status === 'draft' && !clipOf(1)) return go('answer', { prompt: 1, remember: false });
  go('story', { remember: false });
}

addEventListener('popstate', (event) => {
  const { screen, prompt = 1, asked = null } = event.state ?? {};
  if (now.screen === 'end' || deep() < (now.doneAt ?? 0)) return leaveFrom(deep());
  if (location.hash.slice(1) !== now.key) return begin();
  request += 1;
  Object.assign(now, { busy: null, problem: null });
  if (!now.story) return begin();
  // A finished choice, or a story that is already out, has nothing to go back to.
  const possible = {
    answer: asked ? questionOf(asked) : open(),
    choose: asked ? replyWaiting(asked) : open() && waitingOf(prompt),
    story: true, help: true,
  }[screen];
  go(possible ? screen : 'story', { prompt, asked: possible ? asked : null, remember: false });
});

function begin() {
  stopTalking();
  now.key = location.hash.slice(1);
  now.story = null;
  if (!now.key && to) {
    const language = now.language;
    return work('opening', () => call(`/stories/${to}?lang=${language}`), (voice) => { Object.assign(now, { to: voice, toLanguage: language }); pickUp(); });
  }
  if (!now.key) return quick() ? pickUp() : go('agree', { remember: false }); // a quick voice is recorded first
  work('opening', look, () => {
    if (now.story.status !== 'invited') return resume();
    now.story = null;
    go('agree', { remember: false });
  });
}

/** The voice someone has just recorded on another page. Without one, they can record it here. */
async function pickUp() {
  const voice = asks.get('said') ? await carried() : null;
  for (const one of ['said', 'write']) asks.delete(one);
  history.replaceState(history.state, '', `/tell?${asks}`); // opening this page again starts afresh
  go('answer', { remember: false });
  if (!voice) return;
  for (const phase of ['recording', 'idle']) dispatchEvent(new CustomEvent('speaking', { detail: phase })); // for the card beside the phone
  hold(formWith('audio', voice, 'speech'), voice, '');
}

const isKept = () => keptVoices().some(({ key }) => key === now.key);
/** So that their voice is in their timeline from now on. */
const remember = () => { const { key, story } = now; keepVoice({ key, nickname: story.nickname, answers: story.answers, to: story.to?.nickname }); };
/** Someone who agreed on this phone before has already read what happens, and says yes again by posting. */
const again = () => Boolean(now.held) && Boolean(agreed() || keptVoices().length);

// ---------- what the person does

$('agree').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target.elements;
  const told = {
    nickname: form.nickname.value.trim(), language: form.language.value, ...(now.to ? { replies_to: now.to.id } : quick() ? { answers: quick() } : { theme: form.theme.value }),
    adult: again() || form.adult.checked, consent: again() || form.consent.checked, video_ok: form.video_ok.checked, other_voice: form.other_voice.checked,
    own_voice: form.own_voice.checked,
  };
  if (!told.nickname) { $('extras').open ||= now.brief; return form.nickname.focus(); }
  now.keeps = form.keep.checked;
  rememberAgreed(now.keeps);
  if (now.keeps && !myName()) keepName(told.nickname);
  work('opening', async () => {
    now.key = (await post('', told)).token;
    // From here on, the address of this page is the person's private link.
    history.replaceState({ screen: 'answer', prompt: 1, deep: deep() }, '', `#${now.key}`);
    await look();
  }, () => {
    go('answer', { prompt: 1, remember: false });
    if (now.held) send(now.held.form);
  });
});

/** Nothing leaves the phone until someone has said who they are, that they are 18, and yes. */
function hold(form, sound, words) {
  now.held = { form, sound, words, path: `held${Date.now()}` };
  now.problem = null; // such as a blocked microphone, when they have typed instead
  if (!now.brief && again() && $('agree').elements.nickname.value.trim()) {
    now.brief = true;
    $('agree').classList.add('brief');
    const [name, topics, rules] = ['name-field', 'topic-field', 'knowing'].map($); // whether it is kept on this phone stays in view: the next person may be someone else
    $('extras').firstElementChild.after(name, topics);
    $('extras').append(rules);
    rules.open = false;
  }
  if (words) $('agree').elements.language.value = languageOf(words, now.language); // a recording tells its language by itself
  go('agree');
}

function send(form) {
  const place = here(), posting = Boolean(now.held);
  work('checking', async () => {
    const reply = await mine(place.asked ? `/questions/${place.asked}/answer` : `/clips/${place.prompt}`, { method: 'POST', body: form });
    if (reply.result !== 'refused') now.held = null; // it has arrived, so it is never sent twice
    await look();
    if (!posting || reply.result !== 'added' || reply.danger) return reply;
    await post('/approve', { revision: now.story.revision }); // they pressed Post
    await look();
    return { result: 'posted' };
  }, ({ result, danger }) => {
    if (result === 'refused') now.problem = { code: 'refused' };
    now.held = null;
    if (result !== 'refused') speaker.clear();
    if (result === 'posted') { if (now.keeps) remember(); go('story'); now.doneAt = deep(); petals($('story-title')); }
    if (result === 'choose') go('choose', place);
    if (result === 'added') go('answer', place);
    if (danger) { now.afterDanger = true; go('help'); }
  });
}

function formWith(name, value, file) {
  const form = new FormData();
  form.append(name, value, ...(file ? [file] : []));
  return form;
}

const pattern = createKolam($('kolam'), $('answer-speaker'));
const speaker = createSpeaker($('answer-speaker'), {
  say, draw,
  busy: () => Boolean(now.busy),
  write: Boolean(asks.get('write')),
  canType: () => !now.story || hasVoice(now.story.language), // a computer voice reads what is typed
  label: () => questionOf(now.asked)?.text ?? promptText(now.prompt),
  onStart: () => { audio.pause(); now.problem = null; },
  onBlob: (blob) => { const form = formWith('audio', blob, 'speech'); if (now.story) send(form); else hold(form, blob, ''); },
  onText: (text) => { const form = formWith('text', text); if (now.story) send(form); else hold(form, null, text); },
  onError: (code) => { now.problem = { code }; draw(); },
});

function choose(choice) {
  const place = here(), waiting = waitingHere();
  work('making', async () => { await post(`/waiting/${waiting.id}/choice`, { choice }); await look(); }, () => go('answer', place));
}

function approve() { shareIt('/approve', now.story.revision, () => { if (now.keeps) remember(); go('story'); now.doneAt = deep(); }); }
function shareReply() { shareIt(`/questions/${now.asked}/approve`, questionOf(now.asked).reply.revision, () => { if (!questionOf(now.asked)) go('story'); }); } // it went out, so it isn't waiting any more
function shareIt(path, revision, then = () => {}) {
  work('sending', async () => {
    let problem = null;
    try { await post(path, { revision }); } catch (error) { problem = error; }
    await look(); // if something had changed on another phone, show it before saying so
    if (problem) throw problem;
  }, () => { then(); go('story'); petals($('story-title')); });
}

function changeOwnVoice() {
  const allowed = !now.story.own_voice;
  work('sending', async () => {
    await mine('/own-voice', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ allowed }) });
    await look();
  }, () => { if (!allowed) sounds.clear(); });
}

function leaveQuestion() {
  const { asked } = now;
  if (!confirm(say('leave_sure'))) return;
  work('removing', async () => { await mine(`/questions/${asked}`, { method: 'DELETE' }); await look(); }, () => go('story'));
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
        scrollPage(0);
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
    $('wanted-title').textContent = about('wants', now.wanted.language, now.language);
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
  // A quick voice that hasn't left the phone is already here. Making a sound in their own voice costs money the first time, so that is a POST.
  fetchSound: async (path) => (path === now.held?.path && now.held.sound) || callSound(`/teller${path}`, { method: path.includes('/voice?') ? 'POST' : 'GET', headers: { 'X-Naanum-Story': now.key } }),
  onError: (problem) => { now.problem = problem; draw(); },
});

// ---------- drawing

const text = (id, value) => { $(id).textContent = value ?? ''; $(id).hidden = !value; };

function element(tag, className, words, language) {
  const made = document.createElement(tag);
  made.className = className;
  made.textContent = words;
  if (language) made.lang = htmlLang(language);
  return made;
}

/** One finished answer: listen to it, and read it in each language. */
function drawClip(clip, path = `/clips/${clip.id}/audio`) {
  const { story } = now, own = clip.captions[story.language];
  const holder = element('div', 'answer', '');
  holder.append(sounds.button(path), element('p', 'words', own.text, story.language));
  const notes = [
    clip.computer_voice && say('computer_voice_real'),
    clip.beeped && (clip.computer_voice ? say('left_out') : say('beeped')),
    own.softened && say('softened'),
  ].filter(Boolean);
  if (notes.length) holder.append(element('p', 'note', notes.join('. ')));
  const others = element('details', '', '');
  others.append(element('summary', '', say('other_languages')));
  for (const [language, caption] of Object.entries(clip.captions).filter(([one]) => one !== story.language)) {
    others.append(element('p', '', caption.text, language));
    if (story.own_voice && !clip.computer_voice && clip.id) {
      others.append(sounds.button(`/clips/${clip.id}/voice?lang=${language}&v=${story.revision}`, { name: 'hear_own_voice', early: false }));
    }
    if (caption.automatic) others.append(element('p', 'note', translatedNote(story.language, language, now.language)));
  }
  holder.append(others);
  return holder;
}

// The number at the end keeps an earlier recording from being played again.
const drawReply = ({ id, reply }) => drawClip(reply, `/questions/${id}/audio?v=${reply.revision}`);

/** The same screen as for the story's own answers, with the question they were asked. */
function drawAsked(question) {
  const { reply } = question, done = reply && !now.redo;
  $('theirs').hidden = true;
  $('count').textContent = [say('asked_by'), question.original.language !== now.story.language && translatedNote(question.original.language, now.story.language, now.language)].filter(Boolean).join('. ');
  $('prompt').textContent = question.text;
  $('prompt').lang = htmlLang(now.story.language);
  $('as-asked').hidden = question.original.language === now.story.language;
  $('as-asked-words').textContent = question.original.text;
  $('as-asked-words').lang = htmlLang(question.original.language);
  $('prompt-note').hidden = false;
  $('prompt-note').textContent = done && reply.shared ? say('reply_shared') : say('reply_public');
  $('answered').replaceChildren(...(done ? [drawReply(question)] : []));
  $('record-stage').hidden = Boolean(done);
  $('next').hidden = !done || reply.shared;
  $('next').textContent = say('reply_share');
  $('again').hidden = !done;
  $('skip').hidden = false;
  $('skip').textContent = say('leave_question');
  $('see-all').hidden = false;
  $('see-all').textContent = say('to_my_story');
}

function drawAnswer() {
  const question = questionOf(now.asked);
  if (question) return drawAsked(question);
  const clip = clipOf(now.prompt), done = clip && !now.redo;
  const fresh = single() && !now.story, again = Boolean(now.held && now.story && !done && !now.busy);
  $('theirs').hidden = !fresh || !now.to;
  if (now.to) {
    const { clip, language, is_sample } = now.to, words = clip.caption ?? clip.original;
    $('theirs-words').textContent = words.text;
    $('theirs-words').lang = htmlLang(clip.caption ? now.toLanguage : language);
    $('theirs-note').textContent = [is_sample && say('sample'), clip.caption?.automatic && now.toLanguage !== language && translatedNote(language, now.toLanguage, now.language)].filter(Boolean).join('. ');
  }
  $('as-asked').hidden = true;
  $('prompt').lang = '';
  $('prompt-note').textContent = say('first_needed');
  $('skip').textContent = say('skip');
  $('see-all').textContent = say('see_all');
  $('count').textContent = single() ? '' : say('count', { number: now.prompt, total: last() });
  $('prompt').textContent = promptText(now.prompt);
  $('prompt-note').hidden = now.prompt !== 1 || Boolean(clip);
  $('answered').replaceChildren(...(done ? [drawClip(clip)] : []));
  $('record-stage').hidden = Boolean(done);
  $('next').hidden = !done && !again; // a recording that couldn't be checked can be sent again
  $('next').textContent = again ? say('try_again') : single() ? say('post_voice') : now.prompt < last() ? say('next_question') : say('see_all');
  $('again').hidden = !done;
  $('skip').hidden = Boolean(done) || now.prompt === 1 || now.prompt === last();
  $('see-all').hidden = single() || !now.story.clips.length || (done && now.prompt === last());
}

function drawChoose() {
  const waiting = waitingHere();
  if (!waiting) return;
  const details = waiting.kind === 'details', possible = waiting.choices.length;
  $('choose-title').textContent = details ? say('choose_details') : say('choose_hurt');
  $('choose-why').textContent = !possible ? say('choose_cannot') : details ? say('choose_details_why') : say('choose_hurt_why');
  $('choose-words').lang = htmlLang(waiting.language);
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
  $('kinder').lang = htmlLang(waiting.language);
}

/** A question in the inbox, and how far its reply has come. */
function drawQuestion(question) {
  const item = element('li', '', ''), { reply } = question, held = replyWaiting(question.id);
  item.append(element('p', 'words', question.text, now.story.language));
  if (question.original.language !== now.story.language) item.append(element('p', 'note', translatedNote(question.original.language, now.story.language, now.language)));
  const note = held ? null : question.returned ? 'reply_returned' : reply && (reply.shared ? 'reply_shared' : 'reply_unshared');
  if (note) item.append(element('p', 'note', t(note, now.language)));
  const next = element('button', 'plain', held ? say('choose_now') : reply ? say('reply_hear') : say('reply_now'));
  next.addEventListener('click', () => go(held ? 'choose' : 'answer', { asked: question.id }));
  item.append(next);
  return item;
}

/** One voice, once it is posted: a flower that plays it, the words, and a tap for each language they were translated into. */
function drawSnap(brief) {
  $('snap').hidden = !brief;
  if (!brief) return;
  const { story } = now, clip = clipOf(1), offered = tongues(clip.captions, story.language), path = `/clips/${clip.id}/audio`;
  const shown = offered.includes(now.tongue) ? now.tongue : story.language, caption = clip.captions[shown];
  $('snap').dataset.colour = flowerOf(story.id).colour;
  if ($('snap-play').querySelector('.play')?.dataset.path !== path) $('snap-play').replaceChildren(flower(story.id, true), sounds.button(path));
  $('snap-words').textContent = caption.text;
  $('snap-words').lang = htmlLang(shown);
  $('snap-tongues').hidden = offered.length < 2;
  const chips = [...$('snap-tongues').children];
  if (chips.map(({ value }) => value).join() !== offered.join()) {
    $('snap-tongues').replaceChildren(...offered.map((language) => {
      const chip = element('button', '', nameOf(language, language), language);
      chip.value = language;
      chip.addEventListener('click', () => { now.tongue = language; drawStory(); });
      return chip;
    }));
  }
  for (const chip of $('snap-tongues').children) chip.setAttribute('aria-pressed', chip.value === shown);
  text('snap-note', [shown !== story.language && caption.automatic && translatedNote(story.language, shown, now.language), clip.computer_voice && say('computer_voice_real'),
    clip.beeped && (clip.computer_voice ? say('left_out') : say('beeped')), caption.softened && say('softened')].filter(Boolean).join('. '));
  const got = reactions(story), icons = $('reactions').content.cloneNode(true);
  $('snap-reactions').hidden = !got.length;
  $('snap-reactions').replaceChildren(...got.map(([kind, count]) => {
    const icon = icons.querySelector(`[data-kind="${kind}"]`);
    icon.append(element('b', '', count));
    icon.setAttribute('role', 'img');
    icon.setAttribute('aria-label', say({ heard: 'heard_by', naanum: 'naanum_by', reposted: 'passed_by', responded: 'hear_responses' }[kind], { count }));
    return icon;
  }));
}

const notices = createNotices($('notices'), { say, language: () => now.language, voice: () => now.key, voices: () => keptVoices().map(({ key }) => key), quiet: true });

function drawStory() {
  notices.draw();
  const { story } = now, { status, reach } = story;
  drawTalking();
  const out = status === 'published', brief = single() && ['review', 'published'].includes(status) && Boolean(clipOf(1));
  drawSnap(brief);
  // Their answer again, with the way to change it, is a choice like the others once the card shows it.
  if (brief) $('more').firstElementChild.after($('whole')); else $('approving').before($('whole'));
  // So is being free to talk, until someone wants to.
  if (brief && !now.wanted) $('whole').after($('talking')); else $('snap').after($('talking'));
  $('story-title').textContent = out ? (reach ? say(reach === 1 ? 'reached_one' : 'reached_many', { count: reach }) : say(brief ? 'posted' : 'out_now')) : single() && status === 'review' ? say('posted') : say(`story_${status}`);
  text('story-note', out && brief ? (reach ? null : say('live_now')) : out ? (reach ? say('reached_note') : say('out_note')) : respondsTo() && status === 'review' ? say('respond_posted_note') : quick() && status === 'review' ? say('posted_note') : say(`story_${status}_note`));
  document.querySelector('[data-screen="story"]').dataset.sky = out && !brief ? 'leaf' : 'paper'; // the card brings its own colour
  const { heard_in: languages, naanum, reposted, responded } = story;
  text('hear-responses', out && responded > 0 && say('hear_responses', { count: responded }));
  $('hear-responses').href = `/?voice=${story.id}`;
  text('counts', out && !brief && [languages > 1 && say('heard_languages', { count: languages }), naanum && say('naanum_by', { count: naanum }),
    reposted && say('passed_by', { count: reposted })].filter(Boolean).join('. '));
  $('alike').hidden = !story.alike.length;
  $('alike-list').replaceChildren(...story.alike.map((voice) => {
    const item = element('li', '', ''), link = element('a', '', '');
    link.href = `/?voice=${voice.id}`;
    link.append(flower(voice.id, true), element('b', '', voice.nickname));
    if (voice.is_sample) {
      const label = element('span', 'sampled', say('sample_short'));
      label.title = say('sample');
      link.append(label);
    }
    link.setAttribute('aria-label', [voice.nickname, about('speaks', voice.language, now.language), voice.is_sample && say('sample')].filter(Boolean).join(', '));
    item.append(link);
    return item;
  }));
  const kept = isKept();
  $('keep-here').textContent = kept ? say('forget_here') : say('keep_here');
  $('keep-here-note').textContent = kept ? `${say('kept_here')}. ${say('keep_here_note')}` : say('keep_here_note');
  $('asked').hidden = !story.questions.length;
  $('questions').replaceChildren(...story.questions.map(drawQuestion));
  const replies = story.clips.filter((clip) => clip.prompt > last()).map((clip) => clip.prompt);
  $('answers').replaceChildren(...[...Array.from({ length: last() }, (_, i) => i + 1), ...replies]
    .filter((prompt) => open() || clipOf(prompt))
    .map((prompt) => {
      const clip = clipOf(prompt), waiting = waitingOf(prompt), item = element('li', '', '');
      item.append(clip?.question ? element('h2', '', clip.question, story.language) : element('h2', '', promptText(prompt)));
      if (clip) item.append(drawClip(clip));
      if (open()) {
        const change = element('button', 'link', waiting ? say('choose_now') : clip ? say('record_again') : say('add_answer'));
        change.addEventListener('click', () => (waiting ? go('choose', { prompt }) : go('answer', { prompt, redo: Boolean(clip) })));
        item.append(change);
      }
      return item;
    }));
  $('own-voice').hidden = story.other_voice;
  $('own-voice-is-on').hidden = !story.own_voice;
  $('own-voice-change').textContent = story.own_voice ? say('own_voice_off') : say('own_voice_on');
  $('own-voice-change').disabled = Boolean(now.busy);
  $('approving').hidden = status !== 'draft';
  $('to-feed').hidden = !single() || !(status === 'review' || (out && !responded));
  const missing = story.waiting.some((one) => !one.question) ? say('approve_choose') : !clipOf(1) ? say('approve_first') : null;
  text('approve-missing', missing);
  $('approve').textContent = single() ? say('post_voice') : say('approve');
  $('approve').disabled = Boolean(missing || now.busy);
  $('copied').textContent = now.copied ? say('link_copied') : '';
}

/** What they just recorded or typed, to hear once more before they fill in the rest. */
function drawHeld() {
  const { held } = now;
  $('held').hidden = $('held-again').hidden = !held;
  $('held-words').textContent = held?.words ?? '';
  $('held-asked').textContent = held && single() ? promptText(1) : '';
  if (!held?.sound || $('held').querySelector('.play')?.dataset.path === held.path) return;
  $('held').querySelector('.play')?.remove();
  $('held').append(sounds.button(held.path));
}

/** The icons go while something isn't posted yet, so that nobody loses it with one tap. */
function drawTabs() {
  $('tabs').hidden = !['story', 'end'].includes(now.screen) || now.story?.status === 'draft';
}

function draw() {
  drawTexts(now.language, false);
  if (now.story && now.screen === 'story') drawStory();
  if ((now.story || single()) && now.screen === 'answer') drawAnswer();
  if (now.story && now.screen === 'choose') drawChoose();
  $('end-title').textContent = now.end === 'removed' ? say('removed') : say('error_gone');
  $('end-note').textContent = now.end === 'removed' ? say('removed_note') : say('gone_note');
  $('help-kept').hidden = !now.afterDanger;
  $('agree-title').textContent = now.held ? say('held_title') : say('tell_title');
  $('agree-lead').textContent = now.held ? say('held_lead') : say('tell_lead');
  $('agree-go').textContent = now.held ? say('post_voice') : say('tell_start');
  drawHeld();
  drawTabs();
  const agree = $('agree').elements, spoken = hasVoice(agree.language.value);
  if (!spoken) agree.other_voice.checked = false;
  agree.other_voice.closest('label').hidden = !spoken;
  if (agree.other_voice.checked) agree.own_voice.checked = false;
  agree.own_voice.closest('label').hidden = agree.other_voice.checked;
  $('agree-again').hidden = !again();
  $('agreeing').hidden = again();
  // One recording tells its language by itself, so then it is only an extra choice.
  const place = now.held ? $('extras') : $('spoken-in');
  if ($('language-field').parentElement !== place) place.append($('language-field'));
  agree.adult.required = agree.consent.required = !again();
  $('topic-field').hidden = !now.held || !quick();
  agree.theme.closest('label').hidden = agree.video_ok.closest('label').hidden = single();
  $('know-voice').textContent = agree.other_voice.checked ? say('know_other_voice') : say('know_voice');
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) paint(section.dataset.sky);
  }
  for (const option of $('topic').options) option.textContent = say(`t_${option.value}`);
  for (const button of document.querySelectorAll('main .actions button:not(#approve), #agree .main, #remove, #answers .link, #questions button')) button.disabled = Boolean(now.busy);
  $('help-back').disabled = false;
  $('get-help').hidden = $('go-back').hidden = now.screen === 'help';
  $('busy').textContent = now.busy ? say(now.busy) : '';
  drawProblem(now.problem, now.language);
  $('problem-retry').hidden = now.screen !== null; // only when the story could not be opened at all
  $('topic').disabled = Boolean(now.busy);
  pattern.look(Boolean(now.busy) && now.screen === 'answer');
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
on('next', () => (now.asked ? shareReply() : now.held ? send(now.held.form) : single() ? approve() : now.prompt < last() ? go('answer', { prompt: now.prompt + 1 }) : go('story')));
on('skip', () => (now.asked ? leaveQuestion() : go('answer', { prompt: now.prompt + 1 })));
on('see-all', () => go('story'));
on('again', () => { now.redo = true; draw(); });
on('choose-beep', () => choose('beep'));
on('choose-kinder', () => choose('kinder'));
on('held-again', () => { now.held = null; audio.pause(); go('answer'); });
on('choose-again', () => go('answer', { ...here(), redo: true }));
on('approve', approve);
on('own-voice-change', changeOwnVoice);
on('copy', share);
on('keep-here', () => {
  if (isKept()) forgetVoice(now.key);
  else remember();
  draw();
});
on('remove', remove);
on('live-on', startTalking);
on('live-off', () => { stopTalking(); draw(); });
on('talk-now', () => line?.send({ type: 'accept' }));
on('not-now', () => { line?.send({ type: 'decline' }); now.wanted = null; draw(); });
$('language').addEventListener('change', (event) => {
  follow($('agree').elements.language, now.language, event.target.value);
  now.language = event.target.value;
  keepLanguage(now.language);
  draw();
});
addEventListener('hashchange', () => { if (location.hash.slice(1) !== now.key) begin(); });

$('agree').addEventListener('change', draw);
fillLanguages($('agree').elements.language);
$('agree').elements.language.value = now.language;
$('agree').elements.nickname.value = myName() || (keptVoices()[0]?.nickname ?? ''); // the one from the tour, or of a voice they chose to keep on this phone
createBeside();
createTurning($('held-ring'));
on('speak-out', () => location.assign('/tell?q=open'));
if (['mic_blocked', 'mic_missing'].includes(asks.get('write'))) now.problem = { code: asks.get('write') };
$('knowing').open = !agreed() && !keptVoices().length;
if (agreed()) $('agree').elements.keep.checked = agreed().keep;
$('agree').addEventListener('invalid', ({ target }) => { const fold = target.closest('details'); if (fold) fold.open = true; }, true); // or nobody sees what is missing
$('topic').append(...TOPICS.map((name) => new Option('', name)));
if (isQuestion(topic)) $('topic').value = topic;
$('topic').addEventListener('change', (event) => {
  topic = event.target.value;
  history.replaceState(history.state, '', `/tell?q=${topic}`);
  draw();
});
// Before leaving a voice that isn't posted yet, for example with the logo.
const mayLeave = () => !(now.held || (single() && now.story?.status === 'draft')) || confirm(say('leave_draft'));
document.querySelector('.brand').addEventListener('click', (event) => { if (!mayLeave()) event.preventDefault(); });
on('go-back', () => {
  if (now.screen === 'end' || (now.doneAt !== null && deep() <= now.doneAt)) return leaveFrom(deep());
  if (deep() || mayLeave()) leavePage();
});
begin();
