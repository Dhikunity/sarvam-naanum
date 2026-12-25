import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { NAMES } from '../naanum/static/names.js';

const SCRIPTS = {
  ta: 'Tamil', en: 'Latin', hi: 'Devanagari', te: 'Telugu', kn: 'Kannada', ml: 'Malayalam',
  bn: 'Bengali', mr: 'Devanagari', gu: 'Gujarati', pa: 'Gurmukhi', or: 'Oriya',
};

test('the logo has every language once, each in its own script', () => {
  assert.deepEqual(NAMES.map(([language]) => language).sort(), Object.keys(SCRIPTS).sort());
  for (const [language, word] of NAMES) assert.match(word, new RegExp(`^[\\p{Script=${SCRIPTS[language]}} ]+$`, 'u'), language);
});

test('the logo starts with the word already on every page, then the name in English letters', () => {
  assert.deepEqual(NAMES[1], ['en', 'Naanum']);
  for (const page of ['index', 'teller', 'live', 'both']) {
    const html = readFileSync(new URL(`../naanum/static/${page}.html`, import.meta.url), 'utf8');
    assert.equal(html.match(/class="brand"[^>]*>([^<]+)</)[1], NAMES[0][1], page);
  }
});
