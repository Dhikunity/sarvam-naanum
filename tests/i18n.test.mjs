import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';
import { AUTOMATIC, STRINGS, TOPICS, WRITTEN, about, isQuestion, loadTexts, screenLanguage, t, translatedNote } from '../naanum/static/i18n.js';
import { LANGUAGES, hasVoice, languageOf, htmlLang, nameOf } from '../naanum/static/languages.js';

const read = (name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8');

test('every text exists in all three written languages, with the same blanks', () => {
  for (const [key, texts] of Object.entries(STRINGS)) {
    assert.deepEqual(Object.keys(texts).sort(), [...WRITTEN].sort(), key);
    const blanks = (text) => (text.match(/\{\w+\}/g) ?? []).sort();
    for (const language of WRITTEN) {
      assert.ok(texts[language].trim(), `${key} ${language}`);
      assert.deepEqual(blanks(texts[language]), blanks(texts['en-IN']), `${key} ${language}`);
    }
  }
});

test('every text the pages ask for exists', () => {
  const used = [
    ...['index.html', 'teller.html', 'live.html', 'both.html', 'helper.html', 'sign.html'].flatMap((page) => [...read(page).matchAll(/data-t(?:-label)?="(\w+)"/g)]),
    ...['app.js', 'beside.js', 'feed.js', 'tour.js', 'notices.js', 'page.js', 'speakout.js', 'teller.js', 'live.js', 'both.js', 'helper.js', 'sign.js', 'signing.js'].flatMap((code) => [...read(code).matchAll(/\bsay\('(\w+)'/g)]),
    ...read('teller.js').matchAll(/\bwork\('(\w+)'/g),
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

test('the storyteller sees the same six questions the server knows', () => {
  const server = readFileSync(new URL('../naanum/publishing.py', import.meta.url), 'utf8');
  const asked = [...server.matchAll(/^ {4}(\d): "(.+)",$/gm)].map(([, number, text]) => [STRINGS[`prompt_${number}`]['en-IN'], text]);
  assert.equal(asked.length, 6);
  for (const [shown, known] of asked) assert.equal(shown, known);
});

test('every shared question the server knows is on the pages, in the same words', () => {
  const asked = [...server('voices').matchAll(/^ {4}"(\w+)": Question\("(.+?)", /gm)].map(([, name, text]) => [name, text]);
  assert.equal(asked.length, 17);
  for (const [name, text] of asked) assert.equal(STRINGS[`q_${name}`]['en-IN'], text);
  assert.deepEqual([...TOPICS].sort(), asked.map(([name]) => name).sort());
  assert.ok(isQuestion('unstuck') && !isQuestion('nope') && !isQuestion(null));
});

test('the topics begin with the hackathon, then anything at all', () => {
  assert.deepEqual(TOPICS.slice(0, 2), ['hackathon', 'open']);
});

test('blanks are filled in, even when a name looks like a pattern', () => {
  assert.equal(t('been_through', 'en-IN', { name: '$& {name}' }), '$& {name} has been there too, and kept going');
});

test('typed words are read by their script, otherwise by the chosen language', () => {
  assert.equal(languageOf('நானும்', 'en-IN'), 'ta-IN');
  assert.equal(languageOf('मैं भी', 'ta-IN'), 'hi-IN');
  assert.equal(languageOf('exam-la fail', 'ta-IN'), 'ta-IN');
});

const server = (name) => readFileSync(new URL(`../naanum/${name}.py`, import.meta.url), 'utf8');
const codes = (text) => [...text.matchAll(/"(\w+-IN)"/g)].map((found) => found[1]).sort();

test('the pages and the server know the same languages, voices and scripts', () => {
  const config = server('config'), voices = config.slice(config.indexOf('VOICES = {'));
  assert.deepEqual([...LANGUAGES].sort(), codes(config.slice(config.indexOf('Literal[\n'), config.indexOf('LANGUAGES:'))));
  assert.deepEqual(LANGUAGES.filter(hasVoice).sort(), codes(voices.slice(0, voices.indexOf('\n}'))));
  assert.deepEqual([...WRITTEN, ...AUTOMATIC].sort(), LANGUAGES.filter(hasVoice).sort());
  const turns = server('turns'), scripts = turns.slice(turns.indexOf('_SCRIPTS = ('), turns.indexOf('def written_in'));
  const mine = read('languages.js');
  const listed = (text, quote) => [...text.matchAll(new RegExp(`^ +[\\[(].*?((?:${quote}\\w+-IN${quote}(?:, )?)+)`, 'gm'))].map((found) => found[1].replaceAll(quote, ''));
  assert.deepEqual(listed(mine.slice(mine.indexOf('const SCRIPTS')), "'"), listed(scripts, '"'));
  assert.equal(listed(scripts, '"').length, 12);
});

test('typed words in a shared script stay in the chosen language', () => {
  assert.equal(languageOf('मी आलो.', 'mr-IN'), 'mr-IN');
  assert.equal(languageOf('ਮੈਂ ਠੀਕ ਹਾਂ।', 'en-IN'), 'pa-IN');
  assert.equal(languageOf('ᱤᱧ', 'en-IN'), 'sat-IN');
  assert.equal(languageOf('میں', 'ks-IN'), 'ks-IN');
});

test('a text about a language names it, and never shows a bare code', () => {
  for (const reader of LANGUAGES) for (const code of LANGUAGES) {
    assert.doesNotMatch(about('speaks', code, reader), /\{|undefined/);
    assert.notEqual(nameOf(code, reader), htmlLang(code));
  }
  assert.equal(about('speaks', 'te-IN', 'en-IN'), 'Speaks Telugu');
  assert.equal(about('speaks', 'ta-IN', 'hi-IN'), 'तमिल में बोलते हैं');
});

test('automatic texts keep their blanks and numbers, and leave safety, consent and legal help in English', async () => {
  const kept = (text) => (text.match(/\{\w+\}|\d+/g) ?? []).sort();
  for (const language of AUTOMATIC) {
    assert.equal(t('listen', language), 'Listen'); // until the file arrives
    assert.equal(screenLanguage(language), 'en-IN');
    assert.ok(await loadTexts(language), language);
    assert.equal(screenLanguage(language), language);
    const texts = (await import(`../naanum/static/screens/${language}.js`)).default;
    assert.ok(Object.keys(texts).length > 100, language);
    for (const [key, text] of Object.entries(texts)) {
      assert.deepEqual(kept(text), kept(STRINGS[key]['en-IN']), `${language} ${key}`);
      assert.doesNotMatch(key, /^(help|legal_|agree_|know_|not_advice|im_safe|meet_checked|live_not_kept)/);
    }
  }
  assert.equal(t('help_call', 'te-IN'), 'Call Tele MANAS 14416');
});

test('people are warned where translations are often wrong', () => {
  assert.equal(translatedNote('ta-IN', 'te-IN', 'en-IN'), 'Automatic translation');
  for (const [from, to] of [['mai-IN', 'ta-IN'], ['ta-IN', 'brx-IN']]) assert.match(translatedNote(from, to, 'en-IN'), /often wrong/);
});

test('no two texts share a name, because the later one would silently win', () => {
  const names = [...readFileSync(new URL('../naanum/static/i18n.js', import.meta.url), 'utf8').matchAll(/^ {2}(\w+): \{$/gm)].map(([, name]) => name);
  assert.deepEqual(names.filter((name, i) => names.indexOf(name) !== i), []);
});

test('no text has a doubled bracket, which would show on the screen', () => {
  const folder = new URL('../naanum/static/', import.meta.url);
  for (const file of ['i18n.js', ...readdirSync(new URL('screens/', folder)).map((name) => `screens/${name}`)]) assert.doesNotMatch(readFileSync(new URL(file, folder), 'utf8'), /\{\{|\}\}['"`]/, file);
});
