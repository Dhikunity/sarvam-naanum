const $ = (id) => document.getElementById(id);
import { LANGUAGES as CODES, englishName, fillLanguages, hasVoice, htmlLang } from './languages.js';

const LANGUAGES = Object.fromEntries(CODES.map((code) => [code, englishName(code)]));
const THEMES = { exam: 'exam', job: 'job', money: 'money', confidence: 'confidence', motivation: 'motivation', legal: 'a legal matter', abroad: 'life abroad', other: 'something else' };
const STATUS = {
  draft: 'Waiting for the storyteller’s approval', review: 'Approved by the storyteller, waiting for you',
  published: 'On the public site', declined: 'Declined',
};
const WHY = {
  swearing: ['One word may hurt someone', 'There is a swear word in this recording.'],
  insult: ['One word may hurt someone', 'Part of this recording insults a person.'],
  details: ['This gives away private details', 'A name, number, address or place could identify someone.'],
  unsure: ['Please listen to this one', 'The Kind Filter isn’t sure about this recording. Nothing has been changed.'],
};
const CHOICES = {
  beep: ['Beep the word', 'The word is beeped, and left out of the captions.'],
  kinder: ['Use the kinder caption', 'The word is beeped, and the caption is marked as softened.'],
  keep: ['It’s fine, keep it', ''],
};
let prompts = {};

async function call(path, options = {}) {
  const reply = await fetch(`/admin/api${path}`, { ...options, headers: { 'X-Naanum': 'admin', ...options.headers } })
    .catch(() => { throw new Error('No connection. Please try again.'); });
  if (reply.status === 204) return null;
  const body = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new Error(body.message ?? body.detail ?? `That didn’t work (${reply.status}).`);
  return body;
}
const send = (method, path, body) => call(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) });

function tell(text, bad = false) {
  $('message').textContent = text;
  $('message').classList.toggle('bad', bad);
}

/** Runs one action with its button switched off, and says how it went. */
async function act(control, doing, action, done) {
  control.disabled = true;
  tell(doing);
  try {
    tell(await action() ?? done);
  } catch (error) { tell(error.message, true); }
  control.disabled = false;
}

const make = (id) => $(id).content.firstElementChild.cloneNode(true);

function button(text, kind, press) {
  const made = document.createElement('button');
  made.textContent = text; made.className = kind;
  made.addEventListener('click', () => press(made));
  return made;
}

function tick(text, { checked = false, disabled = false } = {}) {
  const label = document.createElement('label'), box = document.createElement('input');
  label.className = 'tick'; box.type = 'checkbox'; box.checked = checked; box.disabled = disabled;
  label.append(box, text);
  return { label, box };
}

async function loadReplies() {
  const { replies } = await call('/replies');
  $('replies').hidden = !replies.length;
  $('reply-list').replaceChildren(...replies.map(drawReply));
}

/** The second approval for a reply. Its captions can be corrected on the story once it is published. */
function drawReply(reply) {
  const card = make('reply'), { question } = reply;
  card.querySelector('h3').textContent = `${reply.nickname} was asked`;
  card.querySelector('.question').textContent = question.text + (question.language === 'en-IN' ? '' : ` (${question.english})`);
  card.querySelector('audio').src = reply.audio;
  card.querySelector('.warning').hidden = !reply.flagged;
  card.querySelector('.unsure').hidden = !reply.unsure;
  card.querySelector('.captions').append(...Object.entries(reply.captions).map(([language, caption]) => {
    const part = document.createElement('p'), title = document.createElement('strong'), words = document.createElement('span');
    title.textContent = `${LANGUAGES[language]}${caption.automatic ? ', automatic' : ''}${caption.softened ? ', softened' : ''}: `;
    words.lang = htmlLang(language);
    words.textContent = caption.text;
    part.append(title, words);
    return part;
  }));
  const step = (path, doing, done) => (control) => act(control, doing, async () => {
    try { await send('POST', `/replies/${reply.id}/${path}`, { revision: reply.revision }); } finally { await loadReplies(); }
    if (path === 'publish' && !document.querySelector('.caption.unsaved')) await load();
  }, done);
  card.querySelector('.steps').append(
    button('Publish this reply', 'main', step('publish', 'Publishing…', `The reply is part of ${reply.nickname}’s story now.`)),
    button('Ask for another reply', '', step('return', 'Saving…', `${reply.nickname} can record it again.`)));
  return card;
}

async function load() {
  const { stories, prompts: asked, feelings } = await call('/stories');
  prompts = asked;
  $('totals').textContent = `“Did this give you courage?” Yes ${feelings.yes}, a little ${feelings.little}, no ${feelings.no}.`;
  $('stories').replaceChildren(...stories.map(drawStory));
}

/** Redraws one story and leaves the others alone, so words being typed there are not lost. */
async function reload(old, id) {
  const { stories } = await call('/stories');
  const story = stories.find((one) => one.id === id);
  if (story) old.replaceWith(drawStory(story)); else old.remove();
}

function drawStory(story) {
  const card = make('story');
  const unsaved = () => card.querySelector('.caption.unsaved');
  card.querySelector('h2').textContent = [story.nickname, story.title_en].filter(Boolean).join(': ');
  card.querySelector('.facts').textContent = [
    STATUS[story.status], `${LANGUAGES[story.language]}, ${THEMES[story.theme]}`,
    story.is_sample ? 'Sample' : `Agreed on ${story.consent_at}, ${story.video_ok ? 'video allowed' : 'not for the video'}${story.other_voice ? ', read in another voice' : ''}${story.own_voice ? `, own voice in other languages allowed on ${story.own_voice}` : ''}`,
    `Reached ${story.reach} ${story.reach === 1 ? 'person' : 'people'}`,
  ].join('. ') + '.';
  card.querySelector('.warning').hidden = !story.flagged;

  const own = story.source !== 'admin'; // they have a private link and do everything but publish
  const open = !own && (story.status === 'draft' || story.status === 'review');
  const theirs = own && (story.status === 'draft' ? 'They’re still working on this with their private link. You can hear it once they share it.'
    : story.choosing ? 'They’re changing an answer right now. You can publish once they have finished.' : null);
  card.querySelector('.theirs').hidden = !theirs;
  card.querySelector('.theirs').textContent = theirs ?? '';
  drawAbout(story, card, unsaved);
  const questions = story.asked ? { 1: story.asked } : prompts; // a quick voice answers one shared question
  card.querySelector('.clips').append(...Object.entries(questions).map(([number, question]) => {
    const clip = story.clips.find((one) => one.prompt === Number(number));
    const waiting = story.waiting.find((one) => one.prompt === Number(number));
    return clip || open ? drawClip(story, card, Number(number), question, clip, open, unsaved, waiting) : '';
  }), ...story.clips.filter((clip) => !questions[clip.prompt]).map((clip) => drawClip(story, card, clip.prompt, clip.question, clip, false, unsaved)));

  const step = (path, body, doing, done) => (control) => {
    if (unsaved()) return tell('Save your caption changes first.', true);
    act(control, doing, async () => { await send('POST', `/stories/${story.id}/${path}`, body()); await reload(card, story.id); }, done);
  };
  const steps = card.querySelector(':scope > .steps'); // not the choices inside a clip
  if (!own && story.status === 'draft' && story.clips.some((clip) => clip.prompt === 1)) {
    const heard = tick('The storyteller has heard these exact clips and agreed to them');
    const approve = button('Record their approval', 'main', step('approve', () => ({ revision: story.revision }), 'Saving…', 'Approval recorded.'));
    approve.disabled = true;
    heard.box.addEventListener('change', () => { approve.disabled = !heard.box.checked; });
    steps.append(heard.label, approve);
  }
  if (story.status === 'review') {
    const help = tick('Show the help link beside this story', { checked: story.flagged, disabled: story.flagged });
    steps.append(
      help.label,
      button('Publish', 'main', story.choosing ? () => tell('They’re still changing an answer.', true) : step('publish', () => ({ revision: story.revision, show_help: help.box.checked }), 'Publishing…', `${story.nickname} is on the public site.`)),
      button('Decline', '', step('decline', () => ({}), 'Saving…', 'Declined.')),
    );
  }
  steps.append(button('Remove this story for good', 'danger', (control) => {
    if (!confirm(`Remove ${story.nickname}’s story, recordings and captions for good? This can’t be undone.`)) return;
    act(control, 'Removing…', async () => { await call(`/stories/${story.id}`, { method: 'DELETE' }); card.remove(); }, 'Removed.');
  }));
  return card;
}

function drawAbout(story, card, unsaved) {
  const about = card.querySelector('.about'), form = about.querySelector('form');
  about.hidden = story.is_sample || !story.title_en || (story.source !== 'admin' && story.status === 'draft');
  about.querySelector('.unsure').hidden = !story.description_old;
  about.open = story.description_old;
  for (const name of ['theme', 'title_en', 'summary_en']) form.elements[name].value = story[name];
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (unsaved()) return tell('Save your caption changes first.', true);
    const words = { ...Object.fromEntries(new FormData(form)), revision: story.revision };
    act(form.querySelector('button'), 'Saving…', async () => { await send('PUT', `/stories/${story.id}`, words); await reload(card, story.id); }, 'Saved.');
  });
}

function drawClip(story, card, number, question, clip, open, unsaved, waiting) {
  const part = make('clip');
  part.querySelector('h3').textContent = `${number}. ${question}`;
  part.querySelector('.recorded').hidden = !clip;
  if (waiting) part.querySelector('h3').after(drawWaiting(story, card, waiting, unsaved));
  if (clip) {
    part.querySelector('audio').src = clip.audio;
    part.querySelector('.unsure').hidden = !clip.unsure;
    part.querySelector('.gist').textContent = `${clip.computer_voice && !story.is_sample ? 'A computer voice reads their words. ' : ''}Used for matching: ${clip.gist}`;
    part.querySelector('.captions').append(...Object.keys(clip.captions).map((language) => drawCaption(story, card, clip, language)));
  }
  const upload = part.querySelector('.upload'), file = upload.querySelector('input');
  upload.hidden = !open;
  upload.querySelector('span').textContent = clip ? 'Replace with another recording, up to 30 seconds' : 'Recording, up to 30 seconds';
  file.addEventListener('change', () => {
    if (!file.files.length) return;
    if (unsaved()) { file.value = ''; return tell('Save your caption changes first.', true); }
    const form = new FormData();
    form.append('prompt', number);
    form.append('audio', file.files[0], 'recording');
    act(file, 'Listening and writing captions. This can take a few seconds…', async () => {
      const { result } = await call(`/stories/${story.id}/clips`, { method: 'POST', body: form });
      await reload(card, story.id);
      return {
        added: 'Recording added. Please listen to it and check the captions.',
        choose: 'This recording needs the storyteller’s choice. See below.',
        refused: 'Not added, and not kept. It attacks or threatens people, so Naanum can’t publish it. They can record it again.',
      }[result];
    });
  });
  return part;
}

function drawWaiting(story, card, waiting, unsaved) {
  const panel = make('waiting');
  const [title, why] = WHY[waiting.kind];
  panel.querySelector('h4').textContent = title;
  panel.querySelector('.why').textContent = why;
  const words = panel.querySelector('.words');
  words.lang = htmlLang(story.language);
  if (waiting.words.length) {
    words.append(...waiting.words.flatMap(({ text, flagged }) => {
      const piece = document.createElement(flagged ? 'mark' : 'span');
      piece.textContent = text;
      return [piece, ' '];
    }));
  } else words.textContent = waiting.text;
  if (waiting.kinder) {
    panel.querySelector('.kinder').hidden = false;
    panel.querySelector('.kinder').textContent = `Kinder caption: ${waiting.kinder}`;
  }
  const [original, beeped] = panel.querySelectorAll('audio');
  panel.querySelector('.versions').hidden = waiting.typed; // another voice will read it, so the recording wasn't kept
  if (!waiting.typed) original.src = waiting.audio;
  if (!waiting.typed && waiting.words.some((word) => word.flagged) && waiting.choices.length) {
    panel.querySelector('.beeped').hidden = false;
    beeped.src = `${waiting.audio}?beeped=true`;
  }
  panel.querySelector('.ask').textContent = waiting.choices.length === 0
    ? 'The word can’t be beeped here. Ask the storyteller to record it again.'
    : waiting.kind === 'unsure' ? 'Listen first. Keep it only if it wouldn’t hurt or identify anyone. Otherwise ask them to record it again.'
      : 'Ask the storyteller which they prefer. They can also record it again.';
  panel.querySelector('.steps').append(...waiting.choices.map((choice) => {
    const [name, meaning] = waiting.typed && choice === 'beep' ? ['Leave the word out', 'The voice skips the word, and the captions leave it out.'] : CHOICES[choice];
    const made = button(name, 'main', (control) => {
      if (unsaved()) return tell('Save your caption changes first.', true);
      act(control, 'Making the clip…', async () => {
        await send('POST', `/waiting/${waiting.id}/choice`, { choice });
        await reload(card, story.id);
      }, 'Clip made. Please listen to it and check the captions.');
    });
    made.title = meaning;
    return made;
  }));
  return panel;
}

function drawCaption(story, card, clip, language) {
  const form = make('caption'), box = form.querySelector('textarea'), checked = form.querySelector('input');
  const caption = clip.captions[language];
  form.querySelector('span').textContent = LANGUAGES[language] + (language === story.language ? ', as spoken' : '') + (caption?.softened ? ', softened' : '');
  box.lang = htmlLang(language); box.value = caption?.text ?? ''; checked.checked = caption?.checked ?? false;
  if (language === story.language && story.words_fixed) {
    box.readOnly = true;
    form.querySelector('span').textContent += '. These are their own words, so they can’t be changed';
  }
  form.addEventListener('input', () => form.classList.add('unsaved'));
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    act(form.querySelector('button'), 'Saving…', async () => {
      const { revision } = await send('PUT', `/clips/${clip.id}/captions/${language}`, { text: box.value, checked: checked.checked });
      form.classList.remove('unsaved');
      // One step on from what is on screen means only this change was made. Anything else has to be looked at.
      if (revision === story.revision + 1) story.revision = revision;
      else await reload(card, story.id);
    }, 'Caption saved.');
  });
  return form;
}

$('new-story').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target, given = Object.fromEntries(new FormData(form));
  act(form.querySelector('button'), 'Adding…', async () => {
    const { id } = await send('POST', '/stories', { ...given, consent: form.consent.checked, video_ok: form.video_ok.checked, other_voice: form.other_voice.checked });
    const { stories } = await call('/stories');
    $('stories').prepend(drawStory(stories.find((story) => story.id === id)));
    form.reset();
    $('adding').open = false;
  }, 'Story added. Now add the recordings below.');
});
const adding = $('new-story').elements;
fillLanguages(adding.language);
const drawAdding = () => {
  const spoken = hasVoice(adding.language.value);
  if (!spoken) adding.other_voice.checked = false;
  adding.other_voice.closest('label').hidden = !spoken;
};
adding.language.addEventListener('change', drawAdding);
$('load-samples').addEventListener('click', (event) => act(event.target, 'Creating the voices. This can take a minute…', async () => {
  for (let left = 1; left;) { // a few at a time, because a host may stop any request after 30 seconds
    ({ left } = await send('POST', '/samples'));
    if (left) tell(`Creating the voices. ${left} left…`);
  }
  await load();
}, 'The samples are on the public site.'));
addEventListener('beforeunload', (event) => { if (document.querySelector('.caption.unsaved')) event.preventDefault(); });

load().then(loadReplies).catch((error) => tell(error.message, true));

const ENDED = { left: 'someone left', time: 'the ten minutes were over', help: 'someone may have been in danger', hate: 'hateful words, twice', report: 'one of them reported it', lost: 'the connection was lost' };
const REPORTED = { unkind: 'the other person was unkind', unsafe: 'they felt unsafe', personal: 'they were asked for private details', other: 'something else' };
async function loadTalks() {
  const { talks, links } = await call('/talks');
  $('room-note').textContent = links.length
    ? 'Anyone who opens this link can see which storytellers are free, and ask to talk. Share it only with people you trust.'
    : 'Real people can’t meet live yet. Set ROOM_CODES where the app runs to switch it on.';
  $('room-links').replaceChildren(...links.map((path) => {
    const box = document.createElement('input');
    Object.assign(box, { readOnly: true, value: location.origin + path });
    box.setAttribute('aria-label', 'Link for live talk');
    return box;
  }));
  $('talk-list').replaceChildren(...talks.map((talk) => {
    const item = document.createElement('li'), minutes = Math.round((new Date(talk.ended) - new Date(talk.started)) / 60000);
    const reports = [['listener', talk.seeker_report], ['storyteller', talk.teller_report]].filter(([, reason]) => reason);
    item.textContent = `${new Date(talk.started).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}, ${minutes} min. Ended because ${ENDED[talk.reason]}.`
      + reports.map(([who, reason]) => ` The ${who} reported: ${REPORTED[reason]}.`).join('');
    item.classList.toggle('reported', reports.length > 0);
    return item;
  }));
  if (!talks.length) $('talk-list').textContent = 'No live talks yet.';
}
$('talks').addEventListener('toggle', () => { if ($('talks').open) loadTalks().catch((error) => tell(error.message, true)); });

/** Whether live talk could connect here. The server says something within 5 seconds. */
const canConnect = () => new Promise((resolve) => {
  const socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/live/socket`);
  const done = (works) => { clearTimeout(waiting); socket.close(); resolve(works); };
  const waiting = setTimeout(() => done(false), 9000);
  socket.onmessage = () => done(true);
  socket.onerror = () => done(false);
});
$('check-host').addEventListener('click', () => act($('check-host'), 'Checking. This takes a few seconds…', async () => {
  const [{ sound, bucket, proxies, believed }, live] = await Promise.all([call('/host'), canConnect()]);
  const found = [
    [sound, 'Recordings can be converted.', 'Recordings can’t be converted: ffmpeg doesn’t run here.'],
    [bucket, 'Voices are kept in the bucket.', 'Voices are kept on this computer’s disk. That’s fine at home, but a host may delete them. Set BUCKET there.'],
    [proxies === believed, 'Each visitor has their own daily limit.', `Set PROXY_HOPS to ${proxies}. Until then all visitors may share one daily limit.`],
    [live, 'Live talk can connect.', 'Live talk can’t connect here. Everything else still works.'],
  ];
  $('host').replaceChildren(...found.map(([good, yes, no]) => {
    const item = document.createElement('li');
    item.textContent = good ? `✓ ${yes}` : `✗ ${no}`;
    return item;
  }));
}, 'Checked. The result is below the button.'));

$('invite').addEventListener('click', () => act($('invite'), 'Making a link…', async () => {
  const { path } = await call('/invites', { method: 'POST' });
  $('invite-link').value = location.origin + path;
  $('invited').hidden = false;
}, 'The link is ready. Send it to one person.'));
$('copy-invite').addEventListener('click', async () => {
  $('invite-link').select();
  try { await navigator.clipboard.writeText($('invite-link').value); tell('Link copied.'); } catch { tell('Press copy on your keyboard. The link is selected.'); }
});
