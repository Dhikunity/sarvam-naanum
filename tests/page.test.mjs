import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { TOPICS } from '../naanum/static/i18n.js';
import { callSound, firstLanguage, follow, scrollPage, stillWaiting } from '../naanum/static/page.js';

function visitor({ kept = null, languages = [] }) {
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: () => kept } });
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { languages } });
}

test('everyone starts in English, whatever their device speaks', () => {
  visitor({ languages: ['ta-IN', 'hi-IN'] });
  assert.equal(firstLanguage(), 'en-IN');
  visitor({ kept: 'fr-FR' });
  assert.equal(firstLanguage(), 'en-IN');
});

test('a language someone chose or spoke is kept', () => {
  visitor({ kept: 'ta-IN', languages: ['en-IN'] });
  assert.equal(firstLanguage(), 'ta-IN');
});

test('the language someone will speak follows the page, until they choose another', () => {
  const field = { value: 'en-IN' };
  follow(field, 'en-IN', 'ta-IN');
  assert.equal(field.value, 'ta-IN');
  field.value = 'hi-IN';
  follow(field, 'ta-IN', 'en-IN');
  assert.equal(field.value, 'hi-IN');
});

test('every page has the same two icons on top, each with a name to read out, and English first', () => {
  const [first, ...rest] = ['index', 'teller', 'live', 'both'].map((page) => {
    const html = readFileSync(new URL(`../naanum/static/${page}.html`, import.meta.url), 'utf8');
    return html.slice(html.indexOf('<span class="icon picker">'), html.indexOf('</header>'));
  });
  for (const icons of rest) assert.equal(icons, first);
  assert.match(first, /<select id="language" data-t-label="language_label">\s*<option value="en-IN"/);
  assert.match(first, /<button class="icon help" id="get-help" data-t-label="help"><svg[^>]*aria-hidden="true"/);
});

test('the pages people move between have the same icons at the bottom', () => {
  const bars = ['index', 'teller'].map((page) => readFileSync(new URL(`../naanum/static/${page}.html`, import.meta.url), 'utf8').match(/<nav class="tabs"[^]*?<\/nav>/)[0]);
  assert.equal(bars[0], bars[1]);
  assert.deepEqual([...bars[0].matchAll(/data-tab="(\w+)"/g)].map(([, name]) => name), ['feed', 'find', 'record', 'timeline']);
});

test('the key to a voice is kept on a phone only when its owner taps the button for it, since phones are shared', () => {
  const code = readFileSync(new URL('../naanum/static/teller.js', import.meta.url), 'utf8');
  const calls = code.split('\n').filter((line) => line.includes('keepVoice('));
  assert.equal(calls.length, 1);
  assert.match(code, /on\('keep-here', [^]{0,300}keepVoice\(/);
});

test('going to the top works on a phone, where the page scrolls, and in the phone frame, where only its middle does', () => {
  const asked = [], main = { scrollTop: 40 };
  globalThis.scrollTo = (x, y) => asked.push(y);
  globalThis.document = { querySelector: () => main };
  scrollPage(0);
  assert.deepEqual([asked, main.scrollTop], [[0], 0]);
  delete globalThis.document;
});

test('no page scrolls the window by itself, which would do nothing in the phone frame', () => {
  for (const page of ['app', 'teller', 'live']) {
    const code = readFileSync(new URL(`../naanum/static/${page}.js`, import.meta.url), 'utf8');
    assert.doesNotMatch(code, /\bscrollTo\(/, page);
  }
});

test('a private sound comes back as something to play, or as a reason the pages can say', async () => {
  const answers = [new Response('sound'), Response.json({ code: 'gone' }, { status: 404 }), new Response('?', { status: 500 }), null];
  globalThis.fetch = async () => { const next = answers.shift(); if (!next) throw new Error('offline'); return next; };
  assert.equal(await (await callSound('/x')).text(), 'sound');
  await assert.rejects(callSound('/x'), { code: 'gone' });
  await assert.rejects(callSound('/x'), { code: 'unavailable' });
  await assert.rejects(callSound('/x'), { code: 'unavailable' });
});

test('every page hands its sounds over ready to play, not as a raw answer', () => {
  for (const page of ['live', 'teller']) {
    const code = readFileSync(new URL(`../naanum/static/${page}.js`, import.meta.url), 'utf8');
    assert.match(code, /fetchSound: (async )?\(path\) =>.* callSound\(/, page);
  }
});

test('no function on a page reuses a name the page imports, which would hide it', () => {
  for (const page of ['app', 'beside', 'feed', 'flow', 'live', 'teller', 'both', 'admin', 'page']) {
    const code = readFileSync(new URL(`../naanum/static/${page}.js`, import.meta.url), 'utf8');
    const names = [...code.matchAll(/^import \{([^}]+)\}/gm)].flatMap(([, list]) => list.split(',').map((one) => one.trim().split(' as ').pop()));
    const taken = [...code.matchAll(/function \w+\(([^)]*)\)/g)].flatMap(([, list]) => list.match(/\w+/g) ?? []);
    assert.deepEqual(names.filter((name) => taken.includes(name)), [], page);
  }
});

test('one voice on its own has a way back, and the same icons as in the feed', () => {
  const html = readFileSync(new URL('../naanum/static/index.html', import.meta.url), 'utf8');
  const story = html.match(/<section data-screen="story"[^]*?<\/section>/)[0], post = html.match(/<template id="post">[^]*?<\/template>/)[0];
  assert.match(story, /<button[^>]*id="story-back"[^>]*data-t-label="go_back"/);
  const icon = (part, name) => part.match(new RegExp(`<button[^>]*data-(?:do|tap)="${name}"[^>]*>(<svg[^]*?</svg>)`))?.[1];
  for (const name of ['naanum', 'reposted', 'saved', 'send']) assert.ok(icon(story, name) && icon(story, name) === icon(post, name), name);
});

test('recording starts with the hackathon topic too, first in its list', () => {
  assert.equal(TOPICS[0], 'hackathon');
  for (const page of ['index', 'teller']) assert.match(readFileSync(new URL(`../naanum/static/${page}.html`, import.meta.url), 'utf8'), /href="\/tell\?q=hackathon" data-tab="record"/);
  assert.match(readFileSync(new URL('../naanum/static/teller.js', import.meta.url), 'utf8'), /isQuestion\(topic\) \? topic : TOPICS\[0\]/);
});

test('someone sees their own voice in the feed while a person is still listening to it', () => {
  const voice = (answers, status, more = {}) => ({ key: `${answers}-${status}`, answers, story: status && { status }, ...more });
  const mine = [voice('hackathon', 'review'), voice('hackathon', 'published'), voice('hackathon', 'draft'), voice('proud', 'review'), voice('hackathon', null),
    voice('hackathon', 'review', { key: 'response', to: { id: 3 } })];
  assert.deepEqual(stillWaiting(mine, 'hackathon').map(({ key }) => key), ['hackathon-review']);
});
