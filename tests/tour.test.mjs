import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';

const kept = {};
globalThis.localStorage = { getItem: (key) => kept[key] ?? null, setItem(key, value) { kept[key] = String(value); } };
const { agreed, keepName, myName, rememberAgreed, rememberTour, seedOf, suggest, toured } = await import('../naanum/static/playful.js');
const { SAID, shownAt } = await import('../naanum/static/tour.js');
const { t } = await import('../naanum/static/i18n.js');
const read = (name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8');

test('a playful name is two or three words, short enough to post, and another one is always another one', () => {
  let name = '';
  const seen = new Set();
  for (let i = 0; i < 300; i += 1) {
    const next = suggest(name);
    assert.notEqual(next, name);
    assert.match(next, /^[A-Z][a-z]+( [A-Z][a-z]+){1,2}$/);
    assert.ok(next.length <= 40);
    seen.add(name = next);
  }
  assert.ok(seen.size > 60);
});

test('a suggested name never belongs to one of the sample voices', () => {
  const samples = JSON.parse(readFileSync(new URL('../samples/stories.json', import.meta.url), 'utf8')).map(({ nickname }) => nickname);
  for (let i = 0; i < 300; i += 1) assert.ok(!samples.includes(suggest()));
});

test('the name stays on this phone, tidy and never longer than the server takes', () => {
  assert.equal(myName(), '');
  keepName('  Cosmic   Jalebi ');
  assert.equal(myName(), 'Cosmic Jalebi');
  keepName('x'.repeat(90));
  assert.equal(myName().length, 40);
  keepName('   ');
  assert.equal(myName(), '');
  assert.doesNotMatch(read('playful.js'), /fetch|call\(/);
});

test('the same name grows the same flower, and names differ', () => {
  assert.equal(seedOf('Cosmic Jalebi'), seedOf('Cosmic Jalebi'));
  assert.ok(new Set(['Cosmic Jalebi', 'Sunny Dosa', 'நிலா', 'चाँद'].map(seedOf)).size === 4);
  for (const name of ['', 'a', 'नमस्ते दुनिया']) assert.ok(Number.isInteger(seedOf(name)) && seedOf(name) >= 0);
});

test('the tour is shown once, and never again when nothing can be remembered', () => {
  assert.equal(toured(), false);
  rememberTour();
  assert.equal(toured(), true);
  const { getItem } = localStorage;
  localStorage.getItem = () => { throw new Error('switched off'); };
  assert.equal(toured(), true);
  localStorage.getItem = getItem;
});

test('the words begin in the language that is spoken and end in the reader’s own', () => {
  for (const reader of ['ta-IN', 'hi-IN', 'en-IN']) {
    assert.equal(shownAt(0, reader), 'ml-IN');
    assert.equal(shownAt(1, reader), reader);
    assert.equal(new Set([0, 0.3, 0.6, 0.9].map((part) => shownAt(part, reader))).size, 4);
  }
  assert.equal(shownAt(1, 'bn-IN'), 'en-IN'); // there are no words in this one
  assert.equal(shownAt(1, 'ml-IN'), 'en-IN'); // so that something still changes
});

test('the tour plays a sample that is really there, with its own words', () => {
  const samples = JSON.parse(readFileSync(new URL('../samples/stories.json', import.meta.url), 'utf8'));
  const { words } = samples.find(({ nickname }) => nickname === 'Mazha').clips[0];
  for (const [language, text] of Object.entries(SAID)) assert.ok(words[language].startsWith(text), language);
  assert.ok(existsSync(new URL('../naanum/static/tour.mp3', import.meta.url)));
});

test('the tour has four screens, each with a way on and a way out, and the example is labelled', () => {
  const page = read('index.html');
  const screens = [...page.matchAll(/<section data-screen="(tour-\w+)"[^]*?<\/section>/g)];
  assert.deepEqual(screens.map(([, name]) => name), ['tour-hear', 'tour-naanum', 'tour-name', 'tour-speak']);
  for (const [text, name] of screens) assert.ok(/class="main"/.test(text) && /class="link tour-leave"/.test(text), name);
  assert.match(screens[0][0], /data-t="tour_example"/);
  assert.match(t('tour_example', 'en-IN'), /example.*computer voice/i);
  assert.match(page.match(/<section data-screen="settings"[^]*?<\/section>/)[0], /id="tour-again"/);
});

test('the name is filled in when they post', () => assert.match(read('teller.js'), /nickname\.value = myName\(\) \|\| /));

test('someone agrees once on this phone, and their choice about the timeline is kept with it', () => {
  localStorage.clear?.();
  localStorage.removeItem?.('agreed');
  assert.equal(agreed(), null);
  rememberAgreed(true);
  assert.deepEqual(agreed(), { keep: true });
  rememberAgreed(false);
  assert.deepEqual(agreed(), { keep: false });
});
