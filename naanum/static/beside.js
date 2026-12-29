// On a computer there is room beside the phone: on the left what Naanum does, on the right the way your voice goes.

import { createFlow, endOf, exampleFor, followed } from './flow.js';
import { t } from './i18n.js';
import { htmlLang, nameOf } from './languages.js';
import { watchCalls } from './page.js';

const ROOM = matchMedia('(min-width: 52rem)'), CALM = matchMedia('(prefers-reduced-motion: reduce)');
const ASK_EVERY = 250, BACK_TO_EXAMPLE = 60000;
const FEATURES = {
  find: '<circle cx="11" cy="11" r="7"/><path d="M16.2 16.2L20.5 20.5"/>', // what makes Naanum different comes first, and are drawn larger
  share: '<rect x="9" y="3.5" width="6" height="10.5" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v2.8"/>',
  sign: '<path d="M7.5 20.5c-2.4-1.3-4-3.9-4.3-6.6l-.5-3.4c-.1-.9 1.200-1.300 1.600-.4l1.100 2.700L5 5.600c0-1 1.500-1.100 1.700-.1l1 5 .5-6c.1-1 1.600-1 1.600 0l.2 6.300 1-4.300c.2-1 1.700-.7 1.500.3L11.600 14"/><path d="M12.500 20.500c-1.500-1-2.300-2.700-2-4.300.3-1.500 1.400-2.400 2.800-2.500l5.200-.4M13.800 16.200h6.300M14 18.500h5.200M14.300 20.700h3.500"/>',
  read: '<circle cx="9" cy="12" r="6"/><circle cx="15" cy="12" r="6"/>',
  kind: '<path d="M12 20S4 15 4 9.3A4.3 4.3 0 0 1 12 7a4.3 4.3 0 0 1 8 2.3C20 15 12 20 12 20z"/>',
  talk: '<path d="M4 5.5h16v11h-8.5L7 20.5v-4H4z"/><path d="M8.5 11h7"/>',
  yes: '<path d="M12 3.5l7 2.7v5.3c0 4.3-3 7.4-7 9-4-1.6-7-4.7-7-9V6.2z"/><path d="M9 12l2.2 2.2L15.2 10"/>',
};

const make = (tag, className = '', key = '') => {
  const part = Object.assign(document.createElement(tag), { className });
  if (key) part.dataset.t = key; // drawTexts writes these, and writes them again in another language
  return part;
};

export function createBeside() {
  const language = () => document.getElementById('language').value || 'en-IN';
  const left = make('aside', 'beside left'), right = make('aside', 'beside right');
  const card = make('div', 'sheet'), way = make('div', 'sheet');

  const list = make('ul', 'features');
  for (const [name, icon] of Object.entries(FEATURES)) {
    const item = make('li'), words = make('div'), sign = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    sign.setAttribute('viewBox', '0 0 24 24');
    sign.setAttribute('aria-hidden', 'true');
    sign.innerHTML = icon;
    words.append(make('b', '', `side_${name}`), make('p', '', `side_${name}_more`));
    item.append(sign, words);
    list.append(item);
  }
  const motto = make('h2');
  motto.append(make('span', '', 'motto_say'), ' ', make('span', '', 'motto_find'));
  card.append(motto, list);
  const mark = make('p', 'mark'), hint = make('p', 'hint', 'flow_hint'), line = make('ol', 'way');
  way.append(mark, make('h2', '', 'flow_title'), line, hint);
  left.append(card);
  right.append(way);
  document.documentElement.append(left, right); // the body is the phone

  const flow = createFlow();
  let live = false, timer = null, idle = null;

  function draw() {
    const steps = flow.steps;
    mark.dataset.t = live ? 'flow_live' : 'flow_example';
    mark.classList.toggle('live', live);
    hint.hidden = live;
    while (line.children.length > steps.length) line.lastChild.remove();
    let fresh = 0;
    steps.forEach(({ name, state, by, ms, words, lang, rough }, i) => {
      let item = line.children[i];
      if (!item || item.dataset.name !== name) {
        const made = make('li');
        made.dataset.name = name;
        made.append(make('b', '', `step_${name}`), make('small'), make('p'));
        made.style.setProperty('--wait', `${fresh++ * 0.18}s`); // steps that arrive together are still seen one after another
        if (item) item.replaceWith(made); else line.append(made);
        item = made;
      }
      item.dataset.state = state;
      const [title, small, said] = item.children;
      title.textContent = t(title.dataset.t, language());
      small.textContent = [by.join(' + '), live && ms >= 50 && state === 'done' && `${(ms / 1000).toFixed(1)} s`].filter(Boolean).join(', ');
      said.hidden = !words && !rough;
      said.lang = lang ? htmlLang(lang) : '';
      if (rough) said.replaceChildren(Object.assign(make('s'), { textContent: rough }), ' ', Object.assign(make('mark'), { textContent: t('flow_beep', language()) }));
      else said.textContent = words ?? '';
    });
    if (fresh) way.scrollTo({ top: way.scrollHeight, behavior: CALM.matches ? 'auto' : 'smooth' }); // the newest step stays in view
    for (const part of [mark, hint]) part.textContent = t(part.dataset.t, language());
  }

  // ---------- an example, until someone speaks

  function example() {
    clearTimeout(timer);
    live = false;
    const { from, to, said, rough, read } = exampleFor(language());
    const steps = [
      ['speak', 2600, { by: [nameOf(from, language())], words: said, lang: from }], ['send', 700], ['writing', 1200, { by: ['Saaras'] }],
      ['safety', 900, { by: ['Prism'] }], ['kindness', 1700, { by: ['Prism', 'GLM'], rough, lang: from }],
      ['translating', 1500, { by: ['Mayura'], words: read, lang: to }], ['ready', 9000],
    ];
    const show = (count) => {
      flow.clear();
      steps.slice(0, count).forEach(([name, , more], i) => flow.steps.push({ name, by: [], ...more, state: i === count - 1 && count < steps.length ? 'doing' : 'done' }));
      draw();
      if (!CALM.matches) timer = setTimeout(() => show(count === steps.length ? 1 : count + 1), steps[count - 1][1]);
    };
    show(CALM.matches ? steps.length : 1);
  }
  function begin() {
    clearTimeout(timer);
    clearTimeout(idle);
    if (!live) flow.clear();
    live = true;
  }
  const later = () => { clearTimeout(idle); idle = setTimeout(example, BACK_TO_EXAMPLE); };

  // ---------- the real thing

  let phase = 'idle';
  addEventListener('speaking', ({ detail }) => {
    if (!ROOM.matches || detail === phase) return;
    const before = phase;
    phase = detail;
    if (detail === 'recording') { begin(); flow.speaking(); draw(); }
    if (detail === 'cancelled' && live) example();
    if (detail === 'idle' && before === 'recording') setTimeout(() => { if (live && flow.steps.at(-1)?.state === 'doing' && flow.steps.length === 1) { flow.holding(); draw(); } }, 200);
  });

  watchCalls((path, options) => {
    if (live && path === '/teller') return { answered: ({ clips, language: own }) => {
      const words = clips?.at(-1)?.captions, reader = language() === own ? 'en-IN' : language();
      if (!words || flow.steps.at(-1)?.name !== 'ready') return;
      flow.words(words[own]?.text, (words[reader] ?? words['en-IN'])?.text);
      draw();
    }, stopped() {} };
    if (!ROOM.matches || !followed(path, options)) return null;
    const name = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(16)))).replace(/\+/g, '-').replace(/\//g, '_').slice(0, 22);
    begin();
    flow.sending();
    draw();
    let going = true;
    const look = async () => {
      const told = await fetch(`/api/steps/${name}`).then((reply) => reply.json(), () => null);
      return told?.steps ?? [];
    };
    const asking = setInterval(async () => { const told = await look(); if (going) { flow.reached(told); draw(); } }, ASK_EVERY);
    const over = async (end) => {
      clearInterval(asking);
      const told = await look(); // the last step may have ended since
      going = false;
      flow.reached(told);
      end();
      draw();
      later();
    };
    return {
      headers: { 'X-Naanum-Steps': name },
      answered(body) {
        const end = endOf(path, body);
        if (!end) { going = false; clearInterval(asking); return example(); }
        over(() => flow.answered(end));
      },
      stopped() { over(() => flow.stopped()); },
    };
  });

  document.getElementById('language').addEventListener('change', () => setTimeout(() => (live ? draw() : example())));
  addEventListener('texts', () => draw());
  if (ROOM.matches) example();
  ROOM.addEventListener('change', () => { if (ROOM.matches) example(); else { clearTimeout(timer); clearTimeout(idle); } });
}
