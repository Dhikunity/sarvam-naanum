import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { STRINGS, TOPICS, t } from '../naanum/static/i18n.js';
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

test('the signing page has its own icon above the feed: the same hands as under every voice, with a name to read out', () => {
  const html = readFileSync(new URL('../naanum/static/index.html', import.meta.url), 'utf8');
  const top = html.slice(html.indexOf('<header'), html.indexOf('</header>'));
  const [, onTop] = top.match(/<a class="icon to-signs" href="\/sign" data-t-label="sign_title">(<svg[^]*?<\/svg>)<\/a>/);
  const [, underAVoice] = html.match(/<button[^>]*class="[^"]*in-signs[^"]*"[^>]*>\s*(<svg[^]*?<\/svg>)/);
  assert.equal(onTop, underAVoice);
});

test('sign language has its own place at the top of the feed and beside the phone, and always says it is a trial', () => {
  const [page, beside] = ['index.html', 'beside.js'].map((name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8'));
  const [strip] = page.match(/<a class="sign-strip" href="\/sign"[^]*?<\/a>/);
  assert.ok(page.indexOf(strip) < page.indexOf('id="feed"'));
  assert.match(strip, /data-t="sign_strip"[^]*data-t="sign_strip_more"/);
  assert.match(strip, /<img [^>]*alt=""/); // the words say it all
  for (const language of ['ta-IN', 'hi-IN', 'en-IN']) assert.match(STRINGS.sign_strip_more[language] + STRINGS.side_sign_more[language], { 'ta-IN': /சோதனை[^]*சோதனை/, 'hi-IN': /परीक्षण[^]*परीक्षण/, 'en-IN': /trial[^]*trial/i }[language]);
  assert.match(beside, /href: '\/sign'/); // the card opens the page to try it
  assert.match(beside, /\['signed', \d+, { by: \['GLM'\], signs/); // and the way of a voice ends in sign language
  assert.doesNotMatch(readFileSync(new URL('../naanum/static/flow.js', import.meta.url), 'utf8'), /add\('signed'/); // never shown as done to a real voice
  assert.deepEqual([...beside.match(/const FEATURES = {[^]*?};/)[0].matchAll(/^ {2}(\w+):/gm)].map(([, name]) => name).slice(0, 3), ['find', 'share', 'sign']);
});

test('the pages people move between have the same icons at the bottom, around the button to speak', () => {
  const [first, ...bars] = ['index', 'teller', 'sign'].map((page) => readFileSync(new URL(`../naanum/static/${page}.html`, import.meta.url), 'utf8').match(/<nav class="tabs"[^]*?<\/nav>/)[0]);
  for (const bar of bars) assert.equal(bar, first);
  assert.deepEqual([...first.matchAll(/data-tab="(\w+)"/g)].map(([, name]) => name), ['feed', 'find', 'timeline', 'settings']);
  assert.deepEqual([...first.matchAll(/<a [^>]*data-t-label="tab_(\w+)"/g)].map(([, name]) => name), ['feed', 'find', 'timeline', 'settings']); // read out, not written
  assert.doesNotMatch(first, /data-t=|<span/);
  assert.match(first, /<button class="speak-out" id="speak-out" data-t-label="answer_today">/);
});

test('the key to a voice is kept on a phone only when its owner says so, since phones are shared', () => {
  const [code, page] = ['teller.js', 'teller.html'].map((name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8'));
  assert.equal(code.split('\n').filter((line) => line.includes('keepVoice(')).length, 1);
  assert.match(code, /const remember = [^\n]*keepVoice\(/);
  for (const line of code.split('\n').filter((one) => /\bremember\(\)/.test(one))) assert.match(line, /if \(now\.keeps\) remember\(\)|else remember\(\)/);
  assert.doesNotMatch(code, /'keeping'/); // never hidden or moved, also not from someone who has agreed here before
  const bar = page.match(/<div class="posting">[^]*?id="agree-go"/)[0];
  assert.match(bar, /data-t="keep_here_note"/); // it stays in view, right above Post
  assert.match(bar, /id="agree-again"/);
  assert.match(page, /name="keep"[^>]*> <span data-t="keep_here"><\/span><\/label>\s*<p class="note" data-t="keep_here_note">/); // what that means is said right there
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
  for (const page of ['app', 'beside', 'feed', 'flow', 'live', 'teller', 'both', 'admin', 'page', 'tour']) {
    const code = readFileSync(new URL(`../naanum/static/${page}.js`, import.meta.url), 'utf8');
    const names = [...code.matchAll(/^import \{([^}]+)\}/gm)].flatMap(([, list]) => list.split(',').map((one) => one.trim().split(' as ').pop()));
    const taken = [...code.matchAll(/function \w+\(([^)]*)\)/g)].flatMap(([, list]) => list.match(/\w+/g) ?? []);
    assert.deepEqual(names.filter((name) => taken.includes(name)), [], page);
  }
});

test('one voice on its own has a way back, and that is where it can be saved, reposted and sent on', () => {
  const html = readFileSync(new URL('../naanum/static/index.html', import.meta.url), 'utf8');
  const story = html.match(/<section data-screen="story"[^]*?<\/section>/)[0], post = html.match(/<template id="post">[^]*?<\/template>/)[0];
  const kinds = (part) => [...part.matchAll(/data-do="(\w+)"/g)].map(([, kind]) => kind);
  assert.deepEqual(kinds(post), ['naanum', 'responded']);
  assert.deepEqual(kinds(story), ['naanum', 'reposted', 'saved', 'send']);
  assert.deepEqual(kinds(story.match(/<details class="menu"[^]*?<\/details>/)[0]), ['reposted', 'saved', 'send']);
});

test('nobody is asked for a topic before they speak, and beside a voice the microphone answers it', () => {
  const [code, page] = ['app.js', 'index.html'].map((name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8'));
  assert.match(code, /const next = \(\) => \(now\.screen === 'home' && now\.picked\) \|\| 'open';/);
  assert.match(code, /on\('speak-out', [^\n]*location\.assign\(answerable\(\) \? toThem\(\)\.href : `\/tell\?q=\$\{next\(\)\}`\)/);
  assert.match(code, /\$\('last-question'\)\.textContent = say\(`q_\$\{next\(\)\}`\)/); // the list ends beside the microphone, so both ask the same
});

test('someone sees their own voice in the feed while a person is still listening to it', () => {
  const voice = (answers, status, more = {}) => ({ key: `${answers}-${status}`, answers, story: status && { status }, ...more });
  const mine = [voice('hackathon', 'review'), voice('hackathon', 'published'), voice('hackathon', 'draft'), voice('proud', 'review'), voice('hackathon', null),
    voice('hackathon', 'review', { key: 'response', to: { id: 3 } })];
  assert.deepEqual(stillWaiting(mine, 'hackathon').map(({ key }) => key), ['hackathon-review']);
  assert.deepEqual(stillWaiting(mine).map(({ key }) => key), ['hackathon-review', 'proud-review']); // whatever it was about
});

test('the round button in the middle carries the two rings that mean Naanum under every voice', () => {
  const read = (name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8');
  const circles = (text) => [...text.matchAll(/<circle cx="(\d+)" cy="(\d+)" r="(\d+)"/g)].map(([, ...place]) => place.join());
  const [button, naanum] = [/id="speak-out"[^]*?<\/button>/, /data-do="naanum"[^]*?<\/button>/].map((place) => read('index.html').match(place)[0]);
  assert.equal(circles(button).length, 2);
  assert.deepEqual(circles(button), circles(naanum));
});

test('settings hold the language, the notifications and the way to help, each of them once', () => {
  const page = readFileSync(new URL('../naanum/static/index.html', import.meta.url), 'utf8');
  const settings = page.match(/<section data-screen="settings"[^]*?<\/section>/)[0];
  for (const id of ['settings-language', 'notices', 'settings-help']) {
    assert.match(settings, new RegExp(`id="${id}"`));
    assert.equal(page.split(`id="${id}"`).length, 2, id);
  }
});

test('settings are rows, and what needs explaining waits behind an info icon', () => {
  const page = readFileSync(new URL('../naanum/static/index.html', import.meta.url), 'utf8');
  const settings = page.match(/<section data-screen="settings"[^]*?<\/section>/)[0];
  const words = [...settings.matchAll(/<p class="note" id="([\w-]+)"([^>]*)>/g)];
  assert.ok(words.length > 0);
  for (const [, id, rest] of words) {
    assert.match(rest, / hidden/, id);
    assert.match(settings, new RegExp(`<button class="why" aria-expanded="false" aria-controls="${id}"`), id);
  }
  assert.doesNotMatch(settings, /<span class="note"/);
  for (const [key, most] of [['settings_name', 2], ['notices_title', 1]]) assert.ok(t(key, 'en-IN').split(' ').length <= most, key);
  const notices = readFileSync(new URL('../naanum/static/notices.js', import.meta.url), 'utf8');
  assert.match(notices, /class="why"/);
  assert.match(notices, /role="switch"/);
});

test('a voice looks the same wherever it is listed: every row starts with its flower', () => {
  const [app, teller] = ['app.js', 'teller.js'].map((name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8'));
  const rows = app.match(/'voice-row'/g) ?? [], flowers = app.match(/\bflower\(/g) ?? [];
  assert.ok(rows.length > 0 && rows.length === flowers.length);
  assert.match(teller, /\$\('alike-list'\)[^]*?link\.append\(flower\(voice\.id, true\)/); // faces beside each other, after posting
  for (const code of [app, teller]) assert.doesNotMatch(code, /voice-card/);
});

test('a page reached from another has an arrow back, for phones without a back button', () => {
  for (const page of ['index', 'teller', 'sign', 'both']) {
    const html = readFileSync(new URL(`../naanum/static/${page}.html`, import.meta.url), 'utf8');
    assert.match(html.slice(html.indexOf('<header'), html.indexOf('</header>')), /<button class="back" id="go-back" data-t-label="go_back"( hidden)?><svg[^>]*aria-hidden="true"/, page);
  }
});

test('the box to type in is one bar with icons: a microphone while it is empty, and an arrow to send', () => {
  const page = (name) => readFileSync(new URL(`../naanum/static/${name}.html`, import.meta.url), 'utf8');
  const bars = ['index', 'teller', 'live', 'sign'].map((name) => page(name).match(/<template id="speaker">[^]*?<\/template>/)[0].replace('Continue', ''));
  for (const bar of bars) {
    assert.match(bar, /<button class="main round" data-t-label="\w+"><svg/);
    assert.match(bar, /<button type="button" class="swap round"><svg/);
  }
  const find = page('index').match(/<section data-screen="find"[^]*?<\/section>/)[0];
  assert.match(find, /<button type="button" class="round" id="find-mic" data-t-label="hold_to_speak"><svg/);
  assert.equal([...find.matchAll(/<button class="choice"/g)].length, 11);
});

test('the question in the Find bar is in every language the screens are written in', async () => {
  const { WRITTEN, AUTOMATIC, loadTexts, t } = await import('../naanum/static/i18n.js');
  for (const language of [...WRITTEN, ...AUTOMATIC].filter((code) => code !== 'en-IN')) {
    await loadTexts(language);
    assert.notEqual(t('q_open', language), t('q_open', 'en-IN'), language);
  }
});
