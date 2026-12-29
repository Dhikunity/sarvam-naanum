// Type or say anything, in any language, and see it in Indian Sign Language. Nothing here is posted.

import { t } from './i18n.js';
import { hasVoice, htmlLang, languageOf } from './languages.js';
import { arrive } from './motion.js';
import { call, callSound, createSpeaker, drawProblem, drawTexts, firstLanguage, keepLanguage, leavePage, paint, scrollPage, whenTextsArrive } from './page.js';
import { createSigning } from './signing.js';

const $ = (id) => document.getElementById(id);
const TRIES = [['ta-IN', 'என் அம்மா ரொம்ப சந்தோஷமா இருக்காங்க'], ['hi-IN', 'कल मैं स्कूल नहीं जाऊँगा'], ['en-IN', 'Where is the hospital?'], ['te-IN', 'నాకు సహాయం కావాలి']];
/** What the person signs when the page opens. The signs are the ones Naanum chose for the English sentence on 29 December 2026. */
const EXAMPLE = {
  'ta-IN': [['என்', 'ஃப்ரெண்ட்', 'சந்தோஷமா இருக்காங்க'], ['நானும்', 'சந்தோஷமா இருக்கேன்']],
  'hi-IN': [['मेरा', 'दोस्त', 'ख़ुश है'], ['मैं भी', 'ख़ुश हूँ']],
  'en-IN': [['My', 'friend', 'is happy'], ['I am', 'happy too']],
};
const SIGNS = [['I', 'FRIEND', 'HAPPY'], ['I', 'HAPPY']];
const now = { screen: null, language: firstLanguage(), problem: null, busy: null };
const say = (key, blanks) => t(key, now.language, blanks);

const signing = createSigning({ say, onProblem(problem) { now.problem = problem; draw(); } });
const speaker = createSpeaker($('speak'), {
  say, busy: () => Boolean(now.busy), label: () => say('sign_label'), hint: () => say('sign_label'), write: true, draw,
  onStart() { signing.stop(); now.problem = null; },
  onBlob(blob) {
    const form = new FormData();
    form.append('audio', blob, 'speech');
    form.append('language', now.language);
    work('writing_down', async () => {
      const { text, language } = await call('/hear', { method: 'POST', body: form });
      await turn(text, language, blob);
    });
  },
  onText: (text) => work('sign_making', () => turn(text, languageOf(text, now.language))),
  onError(code) { now.problem = { code }; draw(); },
});

let used = false; // someone has asked for signs of their own
async function work(busy, job) {
  if (now.busy) return;
  used = true;
  Object.assign(now, { busy, problem: null });
  signing.stop();
  draw();
  try { await job(); } catch (problem) { now.problem = problem?.code ? problem : { code: 'unavailable', show_help: true }; }
  now.busy = null;
  draw();
}

/** `spoken` is their own recording, when they spoke. It never leaves the phone again: only what is typed needs a computer voice. */
async function turn(text, language, spoken) {
  now.busy = 'sign_making';
  draw();
  const asked = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, language }) };
  const { result, sentences } = await call('/signs', asked);
  if (result === 'help') return go('help');
  $('lead').hidden = true;
  $('speak').querySelector('textarea').value = text;
  await signing.show(sentences, language, spoken ? { load: async () => spoken } : hasVoice(language) ? { label: 'computer_voice', load: () => readOut(asked) } : null);
  scrollPage(0);
}

async function readOut(asked) {
  const sound = await callSound('/signs/voice', asked);
  if (sound.type.startsWith('audio/')) return sound;
  go('help');
  return null;
}

function go(screen, { remember = true } = {}) {
  signing.stop();
  speaker.cancel();
  if (remember && screen !== now.screen) history.pushState({ screen }, '');
  now.screen = screen;
  draw();
  scrollPage(0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  arrive(section);
  section.querySelector('h1').focus({ preventScroll: true });
}

function draw() {
  drawTexts(now.language);
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) paint(section.dataset.sky);
  }
  $('tabs').hidden = now.screen === 'help';
  $('get-help').hidden = now.screen === 'help';
  $('busy').textContent = now.busy ? say(now.busy) : '';
  for (const button of $('tries').children) button.disabled = Boolean(now.busy);
  drawProblem(now.problem, now.language);
  speaker.draw();
  signing.draw();
}

$('tries').append(...TRIES.map(([language, text]) => {
  const button = Object.assign(document.createElement('button'), { className: 'chip', textContent: text, lang: htmlLang(language) });
  button.addEventListener('click', () => work('sign_making', () => turn(text, language)));
  return button;
}));
$('get-help').addEventListener('click', () => { now.problem = null; go('help'); });
$('problem-help').addEventListener('click', () => { now.problem = null; go('help'); });
$('help-back').addEventListener('click', () => history.back());
$('go-back').addEventListener('click', leavePage);
$('speak-out').addEventListener('click', () => location.assign('/tell?q=open'));
addEventListener('popstate', ({ state }) => go(state?.screen ?? 'sign', { remember: false }));
$('language').addEventListener('change', (event) => { now.language = event.target.value; keepLanguage(now.language); draw(); });
addEventListener('pagehide', () => speaker.cancel());
whenTextsArrive(draw);
$('person').append(signing.element);
go(history.state?.screen ?? 'sign', { remember: false });

/** So that the first thing to see is someone signing. It costs nothing, and stops as soon as anybody wants something of their own. */
async function example() {
  await signing.ready();
  if (now.busy || used || now.screen !== 'sign' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const language = EXAMPLE[now.language] ? now.language : 'en-IN';
  const sentences = SIGNS.map((signs, i) => ({ face: '', items: signs.map((sign, j) => ({ sign, said: EXAMPLE[language][i][j] })) }));
  await signing.show(sentences, language, null, 'sign_example').catch(() => {}); // a phone that can't show it says so when it matters
}
example();
