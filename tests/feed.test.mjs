import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { createListening, createTaps, sizeOf, underIcon, wordsSaid } from '../naanum/static/feed.js';

const css = readFileSync(new URL('../naanum/static/style.css', import.meta.url), 'utf8');

test('words light up with the voice, longer words taking longer', () => {
  const words = ['I', 'remembered', 'you'];
  assert.equal(wordsSaid(words, 0), 0);
  assert.equal(wordsSaid(words, 0.05), 1);
  assert.equal(wordsSaid(words, 0.5), 2);
  assert.equal(wordsSaid(words, 1), 3);
  assert.equal(wordsSaid([], 0.5), 0);
});

test('a duration the phone does not know yet lights nothing', () => {
  assert.equal(wordsSaid(['one', 'two'], NaN), 0);
});

test('a short voice is written big, and a long one still fits', () => {
  assert.deepEqual(['a'.repeat(60), 'a'.repeat(150), 'a'.repeat(400)].map(sizeOf), ['big', 'middle', 'small']);
});

test('nothing plays until someone asks, and swiping goes on only while they are listening', () => {
  const listening = createListening();
  assert.equal(listening.swipe(1), null);
  listening.started();
  assert.equal(listening.swipe(2), 2);
  listening.stopped();
  assert.equal(listening.swipe(3), null);
});

test('coming back to the same voice does not start it again', () => {
  const listening = createListening();
  listening.started(4);
  assert.equal(listening.swipe(4), null);
  assert.equal(listening.swipe(5), 5);
});

test('white words can be read on every colour a voice can have', () => {
  const light = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const tones = [...css.matchAll(/\.tile\[data-colour="(\d)"\] \{ --tone: (#\w{6}); \}/g)];
  assert.deepEqual(tones.map(([, n]) => n), ['0', '1', '2', '3', '4']);
  for (const [, n, hex] of tones) assert.ok(1.05 / (light(hex) + 0.05) >= 4.5, `colour ${n}`);
});

test('every icon beside a voice says what it does, and how many people did it', () => {
  const say = (key) => ({ naanum_word: 'Naanum', repost: 'Repost', save: 'Save', respond: 'Respond', send_on: 'Send' }[key]);
  const voice = { naanum: 3, reposted: 0, responded: 2 };
  assert.deepEqual(['naanum', 'reposted', 'saved', 'responded', 'send'].map((kind) => underIcon(kind, voice, say)), ['Naanum 3', 'Repost', 'Save', 'Respond 2', 'Send']);
});

test('a card in a timeline has less room, so its icons show only the counts', () => {
  const say = (key) => ({ naanum_word: 'Naanum' }[key] ?? 'word');
  assert.deepEqual(['naanum', 'reposted', 'saved'].map((kind) => underIcon(kind, { naanum: 0, reposted: 2 }, say, true)), ['Naanum', '2', '']);
});

test('one tap plays or pauses, and a second quick one says Naanum instead', () => {
  const tap = createTaps(300);
  assert.equal(tap(1000), 'play');
  assert.equal(tap(1200), 'naanum');
  assert.equal(tap(1350), 'play'); // a third tap begins again
  assert.equal(tap(5000), 'play');
});

test('a post has a place for everything the feed writes, above all that it is only a sample', () => {
  const read = (name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8');
  const post = read('index.html').match(/<template id="post">[^]*?<\/template>/)[0], code = read('feed.js');
  const parts = [...code.matchAll(/(?:part|text)\('\.([\w-]+)/g)].map(([, name]) => name);
  assert.ok(parts.includes('sampled') && parts.length > 10);
  for (const name of parts) assert.match(post, new RegExp(`class="[^"]*\\b${name}\\b`), name);
});
