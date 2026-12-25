import { arrive } from './motion.js';
import { t } from './i18n.js';
import { fillLanguages } from './languages.js';
import { call, drawProblem, drawTexts, firstLanguage, follow, keepLanguage, whenTextsArrive } from './page.js';

const $ = (id) => document.getElementById(id);
const now = { screen: 'start', language: firstLanguage(), busy: null, problem: null, side: 'seeker', fresh: new Set(), before: 'start' };
const say = (key, blanks) => t(key, now.language, blanks);
const NAMES = { seeker: 'your_side', teller: 'raahi_side' };

function go(screen) {
  now.screen = screen;
  draw();
  scrollTo(0, 0);
  const section = document.querySelector(`[data-screen="${screen}"]`);
  arrive(section);
  section.querySelector('h1').focus({ preventScroll: true });
}

function draw() {
  drawTexts(now.language);
  for (const section of document.querySelectorAll('[data-screen]')) {
    section.hidden = section.dataset.screen !== now.screen;
    if (!section.hidden) document.body.dataset.sky = section.dataset.sky;
  }
  for (const button of document.querySelectorAll('button[data-side]')) {
    const { side } = button.dataset, name = say(side === 'seeker' ? 'your_side' : 'raahi_side');
    button.setAttribute('aria-pressed', side === now.side);
    button.textContent = now.fresh.has(side) && side !== now.side ? say('new_there', { side: name }) : name;
  }
  $('sides').dataset.side = now.side;
  for (const frame of $('sides').children) frame.title = say(NAMES[frame.name]);
  $('start').querySelector('.main').disabled = Boolean(now.busy);
  $('get-help').hidden = now.screen === 'help';
  $('busy').textContent = now.busy ? say(now.busy) : '';
  drawProblem(now.problem, now.language);
}

$('start').addEventListener('submit', async (event) => {
  event.preventDefault();
  const { language, other } = event.target.elements;
  Object.assign(now, { busy: 'opening', problem: null });
  draw();
  try {
    const seats = await call('/live/both', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ language: language.value, other: other.value }),
    });
    $('sides').replaceChildren(...['seeker', 'teller'].map((side) => {
      const frame = document.createElement('iframe');
      Object.assign(frame, { name: side, src: `/live#${seats[side]}`, allow: 'microphone' });
      return frame;
    }));
    Object.assign(now, { busy: null, side: 'seeker' });
    now.fresh.clear();
    go('sides');
  } catch (problem) {
    Object.assign(now, { busy: null, problem });
    draw();
  }
});

addEventListener('message', ({ origin, source, data }) => {
  const frame = [...$('sides').children].find((one) => one.contentWindow === source);
  if (origin !== location.origin || !frame || data !== 'naanum: new') return;
  if (frame.name !== now.side) { now.fresh.add(frame.name); draw(); }
});

for (const button of document.querySelectorAll('button[data-side]')) {
  button.addEventListener('click', () => { now.side = button.dataset.side; now.fresh.delete(now.side); draw(); });
}
$('again').addEventListener('click', () => { $('sides').replaceChildren(); go('start'); });
const help = () => { now.before = now.screen; go('help'); };
$('get-help').addEventListener('click', help);
$('problem-help').addEventListener('click', help);
$('help-back').addEventListener('click', () => go(now.before));
whenTextsArrive(draw);
$('language').addEventListener('change', (event) => {
  const { language, other } = $('start').elements;
  follow(language, now.language, event.target.value);
  if (other.value === language.value) other.value = language.value === 'hi-IN' ? 'ta-IN' : 'hi-IN';
  now.language = event.target.value;
  keepLanguage(now.language);
  draw();
});

for (const name of ['language', 'other']) fillLanguages($('start').elements[name]);
$('start').elements.language.value = now.language;
$('start').elements.other.value = now.language === 'hi-IN' ? 'ta-IN' : 'hi-IN';
go('start');
