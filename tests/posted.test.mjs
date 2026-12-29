import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { t } from '../naanum/static/i18n.js';
import { reactions, tongues } from '../naanum/static/posted.js';

const read = (name) => readFileSync(new URL(`../naanum/static/${name}`, import.meta.url), 'utf8');

test('the card offers their own language first, and another one only when its words really differ', () => {
  const said = (text) => ({ text });
  assert.deepEqual(tongues({ 'hi-IN': said('नमस्ते'), 'en-IN': said('Hello'), 'ta-IN': said('வணக்கம்') }, 'en-IN'), ['en-IN', 'hi-IN', 'ta-IN']);
  // Sarvam's everyday translation leaves "Hello world." as it is, so there is nothing to show
  assert.deepEqual(tongues({ 'hi-IN': said('Hello world.'), 'en-IN': said('Hello world.'), 'ta-IN': said(' hello world ') }, 'en-IN'), ['en-IN']);
});

test('reactions are icons with a number, only for a voice that is out, and never a zero', () => {
  const story = { status: 'published', reach: 4, naanum: 2, reposted: 0, responded: 1 };
  assert.deepEqual(reactions(story), [['heard', 4], ['naanum', 2], ['responded', 1]]);
  assert.deepEqual(reactions({ ...story, status: 'review' }), []);
});

test('after posting there is a snapshot, not a page to read', () => {
  const story = read('teller.html').match(/<section data-screen="story"[^]*?<\/section>/)[0], [seen, folded] = story.split('<details id="more">');
  assert.match(seen, /id="snap"/);
  assert.doesNotMatch(seen, /id="notices"|data-t="crossed"/);
  assert.match(folded, /id="notices"/);
  for (const [key, most] of [['posted', 4], ['posted_note', 8], ['respond_posted_note', 8], ['alike_title', 4]]) {
    assert.ok(t(key, 'en-IN').split(' ').length <= most, `${key}: ${t(key, 'en-IN')}`);
  }
});
