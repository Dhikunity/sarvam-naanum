import assert from 'node:assert/strict';
import test from 'node:test';
import { fit, smaller } from '../naanum/static/photo.js';

test('a big photo is made smaller and keeps its shape, and a small one is left alone', () => {
  assert.deepEqual(fit(4000, 3000), [2000, 1500]);
  assert.deepEqual(fit(3000, 4000), [1500, 2000]);
  assert.deepEqual(fit(800, 600), [800, 600]);
});

test('a file that is not a picture gives a reason the page can say', async () => {
  globalThis.createImageBitmap = async () => { throw new Error('not an image'); };
  await assert.rejects(smaller(new Blob(['hello'])), { code: 'unreadable' });
});
