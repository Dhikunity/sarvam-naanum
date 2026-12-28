// A short talk with the helper, an AI, for someone who doesn't know how to begin. It asks, they answer, and then they say it
// in their own voice. Nothing said here is posted.

import { bloom, plant } from './flower.js';
import { t } from './i18n.js';
import { htmlLang, languageOf } from './languages.js';
import { arrive } from './motion.js';
import { call, drawProblem, drawTexts, firstLanguage, keepLanguage, scrollPage, whenTextsArrive } from './page.js';
import { addTo, createTalk } from './talk.js';
import { BrowserAudioInterface } from './vendor/sarvam-voice.js';

const $ = (id) => document.getElementById(id);
const now = { screen: 'begin', language: firstLanguage(), problem: null, talk: null, log: [], began: 0, seconds: 120 };
const say = (key, blanks) => t(key, now.language, blanks);
const post = (path, body) => call(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

/** Sarvam's own microphone and speaker, but the part beside the page comes from our own file. */
class Sound extends BrowserAudioInterface {
  loadWorklet(context) { return context.audioWorklet.addModule('/static/capture.js'); }
}

function go(screen, { remember = screen === 'help' } = {}) {
  if (remember && history.state?.screen !== screen) history.pushState({ screen }, '');
  now.screen = screen;
  draw();
  scrollPage(0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  arrive(section);
  section.querySelector('h1').focus({ preventScroll: true });
}

function begin() {
  Object.assign(now, { problem: null, log: [], began: 0 });
  const talk = now.talk = createTalk({
    sound: new Sound(16000),
    address: () => call('/helper', { method: 'POST' }),
    check: async (text) => (await post('/helper/heard', { text, language: languageOf(text, now.language) })).result,
    on: {
      ready(seconds) { Object.assign(now, { began: Date.now(), seconds }); draw(); },
      said(who, text) { addTo(now.log, who, text); drawTurns(); },
      end(why) {
        if (now.talk !== talk) return;
        now.talk = null;
        if (why === 'help') return go('help');
        if (now.screen === 'help') return; // someone reading how to get help isn't interrupted
        if (why === 'over') return go(now.log.some(({ who }) => who === 'user') ? 'ready' : 'begin');
        now.problem = { code: why, show_help: why !== 'helper_mic' };
        go('begin');
      },
    },
  });
  go('talk');
  talk.begin();
}

function drawTurns() {
  $('turns').replaceChildren(...now.log.map(({ who, text }) => {
    const item = document.createElement('li'), name = document.createElement('span'), words = document.createElement('p');
    if (who === 'user') item.className = 'mine';
    name.className = 'note'; name.textContent = say(who === 'user' ? 'helper_you' : 'helper_name');
    words.className = 'words'; words.textContent = text; words.lang = htmlLang(languageOf(text, now.language));
    item.append(name, words);
    return item;
  }));
  scrollPage(document.body.scrollHeight + 1e5);
}

function drawTime() { // the flower opens while they talk
  if (now.screen !== 'talk') return;
  const passed = now.began ? (Date.now() - now.began) / 1000 : 0, left = Math.max(0, Math.round(now.seconds - passed));
  bloom($('flower'), passed / now.seconds);
  const words = now.began ? say('helper_left', { time: `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}` }) : say('helper_connecting');
  if ($('status').textContent !== words) $('status').textContent = words;
}

function draw() {
  drawTexts(now.language);
  for (const section of document.querySelectorAll('[data-screen]')) section.hidden = section.dataset.screen !== now.screen;
  $('get-help').hidden = now.screen === 'help';
  drawProblem(now.problem, now.language);
  drawTime();
}

function needHelp() { now.talk?.end(); now.problem = null; go('help'); }

plant($('flower'), 6);
const on = (id, action) => $(id).addEventListener('click', action);
on('start', begin);
on('stop', () => now.talk?.end());
on('get-help', needHelp);
on('problem-help', needHelp);
on('help-back', () => history.back());
addEventListener('popstate', ({ state }) => { now.talk?.end(); go(state?.screen ?? 'begin', { remember: false }); });
$('language').addEventListener('change', (event) => { now.language = event.target.value; keepLanguage(now.language); draw(); drawTurns(); });
addEventListener('pagehide', () => now.talk?.end()); // no microphone stays on
setInterval(drawTime, 500);
whenTextsArrive(draw);
go(history.state?.screen ?? 'begin', { remember: false });
