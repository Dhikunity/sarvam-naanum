import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import vm from 'node:vm';

import { bytesOf, showing, within } from '../naanum/static/notices.js';

const able = { able: true, iphone: false, permission: 'default', subscribed: false, on: false, voice: false, follows: false };

test('the switch shows only what this phone can do', () => {
  const cases = [
    ['off', {}],
    ['none', { able: false }], // the browser inside Instagram, for one
    ['iphone', { able: false, iphone: true }],
    ['off', { iphone: true }], // opened from the home screen
    ['blocked', { permission: 'denied' }],
    ['blocked', { permission: 'denied', on: true, subscribed: true }],
    ['on', { permission: 'granted', on: true, subscribed: true }],
    ['on', { permission: 'granted', on: true, subscribed: true, voice: true, follows: true }],
    ['add', { permission: 'granted', on: true, subscribed: true, voice: true }], // a new voice is linked only when its owner says so
    ['off', { permission: 'granted', on: true }], // turned off in the browser itself
    ['off', { permission: 'granted', subscribed: true }], // the server forgot this phone
  ];
  for (const [state, change] of cases) assert.equal(showing({ ...able, ...change }), state, JSON.stringify(change));
});

test('the key is read the way the browser wants it', () => {
  assert.deepEqual([...bytesOf('-_8A')], [251, 255, 0]);
  assert.equal(bytesOf('B'.repeat(87)).length, 65);
});

test('a push service that never answers is not waited for all day', async () => {
  await assert.rejects(within(new Promise(() => {}), 5));
  assert.equal(await within(Promise.resolve('here'), 1000), 'here');
});

function worker() {
  const heard = {}, shown = [], opened = [];
  const self = {
    addEventListener: (name, run) => { heard[name] = run; }, skipWaiting() {}, location: { origin: 'https://naanum.example' },
    registration: { showNotification: async (title, options) => shown.push({ title, ...options }) },
    clients: { openWindow: async (url) => opened.push(url) },
  };
  vm.runInNewContext(readFileSync(new URL('../naanum/static/sw.js', import.meta.url), 'utf8'), { self, URL });
  const fire = async (name, event) => { let wait; heard[name]({ ...event, waitUntil: (promise) => { wait = promise; } }); await wait; };
  return { fire, shown, opened, heard };
}

test('a message is shown, and touching it opens the voice', async () => {
  const { fire, shown, opened, heard } = worker();
  await fire('push', { data: { json: () => ({ title: 'Hello', body: 'There', url: '/?voice=7', tag: 'naanum-7' }) } });
  assert.equal(shown[0].title, 'Hello');
  assert.equal(shown[0].body, 'There');
  assert.equal(shown[0].tag, 'naanum-7'); // a newer count takes the place of the older one
  let closed = false;
  await fire('notificationclick', { notification: { data: shown[0].data, close: () => { closed = true; } } });
  assert.deepEqual([opened, closed], [['https://naanum.example/?voice=7'], true]);
  assert.ok(!heard.fetch, 'pages are never kept by the worker, so a new version always shows');
});

test('a phone always shows something, because browsers take the permission away from silent messages', async () => {
  const { fire, shown, opened } = worker();
  await fire('push', { data: null });
  await fire('push', { data: { json: () => { throw new Error('not JSON'); } } });
  assert.deepEqual(shown.map(({ title }) => title), ['Naanum', 'Naanum']);
  await fire('notificationclick', { notification: { data: 'https://evil.example/', close() {} } });
  assert.deepEqual(opened, ['https://naanum.example/']);
});
