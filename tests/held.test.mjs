import assert from 'node:assert/strict';
import test from 'node:test';

import { carried, carry, forgetCarried } from '../naanum/static/held.js';

function phone() {
  const boxes = new Map();
  return {
    boxes,
    async open(name) {
      if (!boxes.has(name)) boxes.set(name, new Map());
      const box = boxes.get(name);
      return { put: async (path, reply) => { box.set(path, reply); }, match: async (path) => box.get(path) };
    },
    delete: async (name) => boxes.delete(name),
  };
}

test('a voice goes from one page to the next, and is gone from the phone once it has arrived', async () => {
  const store = phone();
  await carry(new Blob(['sound'], { type: 'audio/mp4' }), store);
  const voice = await carried(store);
  assert.equal(await voice.text(), 'sound');
  assert.equal(voice.type, 'audio/mp4');
  assert.equal(store.boxes.size, 0);
  assert.equal(await carried(store), null);
});

test('a voice nobody came back for is forgotten', async () => {
  const store = phone();
  await carry(new Blob(['sound'], { type: 'audio/webm' }), store);
  await forgetCarried(store);
  assert.equal(store.boxes.size, 0);
});

test('a phone that cannot keep anything says so, and never breaks the page', async () => {
  await assert.rejects(carry(new Blob(['sound']), undefined));
  assert.equal(await carried(undefined), null);
  await forgetCarried(undefined);
});
