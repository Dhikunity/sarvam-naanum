import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { COLOURS, flowerOf, opened } from '../naanum/static/flower.js';

test('a voice always has the same flower, and the next voice another one', () => {
  assert.deepEqual(flowerOf(7), flowerOf(7));
  assert.notDeepEqual(flowerOf(7), flowerOf(8));
  for (let id = 1; id < 60; id += 1) {
    const { colour, petals } = flowerOf(id);
    assert.ok(colour >= 0 && colour < COLOURS && petals.length >= 7 && petals.length <= 12);
    for (const { long, turn } of petals) assert.ok(long >= 0.75 && long <= 1.25 && turn >= 0 && turn < 360);
  }
});

test('two voices beside each other never have the same colour', () => {
  for (let id = 1; id < 60; id += 1) assert.notEqual(flowerOf(id).colour, flowerOf(id + 1).colour);
});

test('it opens petal by petal, and is in full bloom only at the end', () => {
  assert.deepEqual([0, 0.05, 0.5, 0.99, 1].map((heard) => opened(8, heard)), [0, 1, 4, 7, 8]);
  assert.equal(opened(8, NaN), 0);
});

test('words can be read on the full colour of every voice, in it, and on its tint', () => {
  const css = readFileSync(new URL('../naanum/static/style.css', import.meta.url), 'utf8');
  const light = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const contrast = (a, b) => { const [low, high] = [light(a), light(b)].sort((x, y) => x - y); return (high + 0.05) / (low + 0.05); };
  const found = [...css.matchAll(/\[data-colour="(\d)"\] \{ --tone: (#\w{6}); --tint: (#\w{6}); \}/g)];
  assert.deepEqual(found.map(([, n]) => Number(n)), Array.from({ length: COLOURS }, (_, i) => i));
  for (const [, n, tone, tint] of found) assert.ok(contrast(tone, '#ffffff') >= 4.5 && contrast('#1a1f4d', tint) >= 7, `colour ${n}`);
});
