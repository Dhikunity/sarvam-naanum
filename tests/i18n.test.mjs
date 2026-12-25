import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { LANGUAGES, STRINGS, languageOf, t } from '../naanum/static/i18n.js';

const read = (name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8');

test('every text exists in all three languages, with the same blanks', () => {
  for (const [key, texts] of Object.entries(STRINGS)) {
    assert.deepEqual(Object.keys(texts).sort(), [...LANGUAGES].sort(), key);
    const blanks = (text) => (text.match(/\{\w+\}/g) ?? []).sort();
    for (const language of LANGUAGES) {
      assert.ok(texts[language].trim(), `${key} ${language}`);
      assert.deepEqual(blanks(texts[language]), blanks(texts['en-IN']), `${key} ${language}`);
    }
  }
});

test('every text the pages ask for exists', () => {
  const used = [
    ...read('index.html').matchAll(/data-t(?:-label)?="(\w+)"/g),
    ...read('app.js').matchAll(/\bsay\('(\w+)'/g),
  ].map((found) => found[1]);
  assert.ok(used.length > 20);
  for (const key of used) assert.ok(STRINGS[key], key);
});

test('every reason the server gives has a text', () => {
  const reasons = readFileSync(new URL('../naanum/web/errors.py', import.meta.url), 'utf8');
  const codes = [...reasons.matchAll(/^ {4}"(\w+)": \(/gm)].map((found) => found[1]);
  assert.ok(codes.length >= 6);
  for (const code of codes) assert.ok(STRINGS[`error_${code}`], code);
});

test('blanks are filled in, even when a name looks like a pattern', () => {
  assert.equal(t('been_through', 'en-IN', { name: '$& {name}' }), '$& {name} has been through this too');
});

test('typed words are read by their script, otherwise by the chosen language', () => {
  assert.equal(languageOf('நானும்', 'en-IN'), 'ta-IN');
  assert.equal(languageOf('मैं भी', 'ta-IN'), 'hi-IN');
  assert.equal(languageOf('exam-la fail', 'ta-IN'), 'ta-IN');
});
