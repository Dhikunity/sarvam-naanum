const $ = (id) => document.getElementById(id);
const LANGUAGES = { 'ta-IN': 'Tamil', 'hi-IN': 'Hindi', 'en-IN': 'English' };
const THEMES = { exam: 'exam', job: 'job', money: 'money' };
const STATUS = {
  draft: 'Waiting for the storyteller’s approval', review: 'Approved by the storyteller, waiting for you',
  published: 'On the public site', declined: 'Declined',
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
    await action();
    tell(done);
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

async function load() {
  const { stories, prompts: asked, feelings } = await call('/stories');
  prompts = asked;
  $('totals').textContent = `“Do you feel less alone?” Yes ${feelings.yes}, a little ${feelings.little}, no ${feelings.no}.`;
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
  card.querySelector('h2').textContent = `${story.nickname}: ${story.title_en}`;
  card.querySelector('.facts').textContent = [
    STATUS[story.status], `${LANGUAGES[story.language]}, ${THEMES[story.theme]}`,
    story.is_sample ? 'Sample' : `Agreed on ${story.consent_at}, ${story.video_ok ? 'video allowed' : 'not for the video'}`,
    `Reached ${story.reach} ${story.reach === 1 ? 'person' : 'people'}`,
  ].join('. ') + '.';
  card.querySelector('.warning').hidden = !story.flagged;

  const open = story.status === 'draft' || story.status === 'review';
  card.querySelector('.clips').append(...Object.entries(prompts).map(([number, question]) => {
    const clip = story.clips.find((one) => one.prompt === Number(number));
    return clip || open ? drawClip(story, card, Number(number), question, clip, open, unsaved) : '';
  }));

  const step = (path, body, doing, done) => (control) => {
    if (unsaved()) return tell('Save your caption changes first.', true);
    act(control, doing, async () => { await send('POST', `/stories/${story.id}/${path}`, body()); await reload(card, story.id); }, done);
  };
  const steps = card.querySelector('.steps');
  if (story.status === 'draft' && story.clips.some((clip) => clip.prompt === 1)) {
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
      button('Publish', 'main', step('publish', () => ({ revision: story.revision, show_help: help.box.checked }), 'Publishing…', `${story.nickname} is on the public site.`)),
      button('Decline', '', step('decline', () => ({}), 'Saving…', 'Declined.')),
    );
  }
  steps.append(button('Remove for good', 'danger', (control) => {
    if (!confirm(`Remove ${story.nickname}’s story, recordings and captions for good? This can’t be undone.`)) return;
    act(control, 'Removing…', async () => { await call(`/stories/${story.id}`, { method: 'DELETE' }); card.remove(); }, 'Removed.');
  }));
  return card;
}

function drawClip(story, card, number, question, clip, open, unsaved) {
  const part = make('clip');
  part.querySelector('h3').textContent = `${number}. ${question}`;
  part.querySelector('.recorded').hidden = !clip;
  if (clip) {
    part.querySelector('audio').src = clip.audio;
    part.querySelector('.gist').textContent = `Used for matching: ${clip.gist}`;
    part.querySelector('.captions').append(...Object.keys(LANGUAGES).map((language) => drawCaption(story, card, clip, language)));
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
      await call(`/stories/${story.id}/clips`, { method: 'POST', body: form });
      await reload(card, story.id);
    }, 'Recording added. Please listen to it and check the captions.');
  });
  return part;
}

function drawCaption(story, card, clip, language) {
  const form = make('caption'), box = form.querySelector('textarea'), checked = form.querySelector('input');
  const caption = clip.captions[language];
  form.querySelector('span').textContent = LANGUAGES[language] + (language === story.language ? ', as spoken' : '') + (caption?.softened ? ', softened' : '');
  box.lang = language; box.value = caption?.text ?? ''; checked.checked = caption?.checked ?? false;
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
    const { id } = await send('POST', '/stories', { ...given, consent: form.consent.checked, video_ok: form.video_ok.checked });
    const { stories } = await call('/stories');
    $('stories').prepend(drawStory(stories.find((story) => story.id === id)));
    form.reset();
    $('adding').open = false;
  }, 'Story added. Now add the recordings below.');
});
$('load-samples').addEventListener('click', (event) => act(event.target, 'Creating the voices. This can take a minute…', async () => {
  await send('POST', '/samples');
  await load();
}, 'The samples are on the public site.'));
addEventListener('beforeunload', (event) => { if (document.querySelector('.caption.unsaved')) event.preventDefault(); });

load().catch((error) => tell(error.message, true));
