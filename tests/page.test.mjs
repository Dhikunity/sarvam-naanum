import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { firstLanguage, follow } from '../naanum/static/page.js';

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

test('no function on a page reuses a name the page imports, which would hide it', () => {
  for (const page of ['app', 'live', 'teller', 'both', 'admin', 'page']) {
    const code = readFileSync(new URL(`../naanum/static/${page}.js`, import.meta.url), 'utf8');
    const names = [...code.matchAll(/^import \{([^}]+)\}/gm)].flatMap(([, list]) => list.split(',').map((one) => one.trim().split(' as ').pop()));
    const taken = [...code.matchAll(/function \w+\(([^)]*)\)/g)].flatMap(([, list]) => list.match(/\w+/g) ?? []);
    assert.deepEqual(names.filter((name) => taken.includes(name)), [], page);
  }
});
