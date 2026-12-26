import assert from 'node:assert/strict';
import test from 'node:test';
import { connect } from '../naanum/static/connection.js';

const settle = async () => { for (let i = 0; i < 40; i++) await Promise.resolve(); };

/** A server whose answers the test gives one by one. */
function setup(t, hello = { as: 'seat', seat: 's' }) {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const asked = [], seen = { messages: [], away: 0 };
  const fetch = (path, options = {}) => new Promise((resolve, reject) => {
    const request = {
      path, method: options.method ?? 'GET', line: options.headers?.['X-Naanum-Line'], body: options.body && JSON.parse(options.body), keepalive: options.keepalive,
      async answer(body, status = 200) { resolve({ ok: status < 400, status, json: async () => body }); await settle(); },
      async fail() { reject(new TypeError('no network')); await settle(); },
    };
    options.signal?.addEventListener('abort', () => { request.aborted = true; reject(new Error('aborted')); });
    asked.push(request);
  });
  const connection = connect(hello, { fetch, onMessage: (message) => seen.messages.push(message), onAway: () => { seen.away += 1; } });
  return { asked, seen, connection, last: () => asked.at(-1), wait: async (ms) => { t.mock.timers.tick(ms); await settle(); } };
}

const joined = async (all) => { await all.last().answer({ line: 'L', messages: [{ n: 1, message: { type: 'state', left: 9 } }] }); return all; };

test('it says who it is, then keeps asking for what is new', async (t) => {
  const all = setup(t);
  assert.deepEqual([all.last().path, all.last().method, all.last().body], ['/api/live/join', 'POST', { as: 'seat', seat: 's' }]);
  await joined(all);
  assert.deepEqual(all.seen.messages, [{ type: 'state', left: 9 }]);
  assert.deepEqual([all.last().path, all.last().line], ['/api/live/next?after=1', 'L']);
  await all.last().answer({ messages: [] });
  assert.equal(all.last().path, '/api/live/next?after=1');
  await all.last().answer({ messages: [{ n: 2, message: { type: 'reminder' } }] });
  assert.equal(all.last().path, '/api/live/next?after=2');
  assert.equal(all.seen.messages.length, 2);
});

test('one lost answer is asked for again, and nobody notices', async (t) => {
  const all = await joined(setup(t));
  await all.last().fail();
  await all.wait(500);
  assert.equal(all.last().path, '/api/live/next?after=1');
  assert.equal(all.seen.away, 0);
});

test('it connects again by itself when the network stays away', async (t) => {
  const all = await joined(setup(t));
  await all.last().fail();
  await all.wait(500);
  await all.last().fail();
  assert.equal(all.seen.away, 1);
  await all.wait(1000);
  assert.equal(all.last().path, '/api/live/join');
});

test('an answer that never comes is given up on', async (t) => {
  const all = await joined(setup(t));
  const stuck = all.last();
  await all.wait(12000);
  assert.ok(stuck.aborted);
});

test('it joins again when the server forgot it or dropped a sleeping phone, but not after a last word', async (t) => {
  const all = await joined(setup(t));
  await all.last().answer({}, 409);
  assert.equal(all.seen.away, 1);
  await all.wait(1000);
  await joined(all);
  await all.last().answer({ messages: [{ n: 2, message: { type: 'dropped' } }] });
  assert.ok(!all.seen.messages.some(({ type }) => type === 'dropped'));
  await all.wait(1000);
  await joined(all);
  await all.last().answer({ messages: [{ n: 2, message: { type: 'moved' } }] });
  const count = all.asked.length;
  await all.wait(60000);
  assert.equal(all.asked.length, count);
  assert.equal(all.seen.messages.at(-1).type, 'moved');
});

test('someone who is refused is told so once', async (t) => {
  const all = setup(t);
  await all.last().answer({ line: null, messages: [{ n: 1, message: { type: 'refused', code: 'over' } }] });
  await all.wait(60000);
  assert.equal(all.asked.length, 1);
  assert.deepEqual(all.seen.messages, [{ type: 'refused', code: 'over' }]);
});

test('what is sent arrives in order, even when the first one has to be sent again', async (t) => {
  const all = await joined(setup(t));
  all.connection.send({ type: 'hold' });
  all.connection.send({ type: 'release' });
  await settle();
  const said = () => all.asked.filter(({ path }) => path === '/api/live/say');
  assert.deepEqual(said().map(({ body }) => body.type), ['hold']);
  assert.equal(said()[0].line, 'L');
  await said()[0].fail();
  await all.wait(500);
  assert.deepEqual(said().map(({ body }) => body.type), ['hold', 'hold']);
  await said()[1].answer(null, 204);
  assert.deepEqual(said().map(({ body }) => body.type), ['hold', 'hold', 'release']);
});

test('nothing is sent or asked for after it is closed, and the server hears about it', async (t) => {
  const all = await joined(setup(t));
  const waiting = all.last();
  all.connection.close();
  await settle();
  assert.ok(waiting.aborted);
  assert.deepEqual([all.last().path, all.last().body, all.last().keepalive], ['/api/live/say', { type: 'bye' }, true]);
  const count = all.asked.length;
  all.connection.send({ type: 'hold' });
  await all.wait(60000);
  assert.equal(all.asked.length, count);
  assert.equal(all.seen.away, 0);
});

test('leaving the page says goodbye, and coming back to it joins again', async (t) => {
  const left = [];
  globalThis.addEventListener = (kind, act) => { if (kind === 'pagehide') left.push(act); };
  t.after(() => { delete globalThis.addEventListener; });
  const all = await joined(setup(t));
  const waiting = all.last();
  left.forEach((act) => act());
  await settle();
  assert.deepEqual([all.last().path, all.last().body, all.last().keepalive], ['/api/live/say', { type: 'bye' }, true]);
  await waiting.answer({}, 409);
  await all.wait(1000);
  assert.equal(all.last().path, '/api/live/join');
});
