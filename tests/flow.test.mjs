import assert from 'node:assert/strict';
import { test } from 'node:test';

import { EXAMPLES, createFlow, endOf, exampleFor, followed } from '../naanum/static/flow.js';
import { STRINGS } from '../naanum/static/i18n.js';
import { call, watchCalls } from '../naanum/static/page.js';

const seen = (flow) => flow.steps.map(({ name, state }) => `${name} ${state}`);
const server = (name, done = true, more = {}) => ({ name, done, ms: 900, by: ['Prism'], ...more });

test('a voice is followed from the button to the words, and waits for a yes', () => {
  const flow = createFlow();
  flow.speaking();
  assert.deepEqual(seen(flow), ['speak doing']);
  flow.sending();
  assert.deepEqual(seen(flow), ['speak done', 'send doing']);
  flow.reached([server('writing', false)]);
  assert.deepEqual(seen(flow), ['speak done', 'send done', 'writing doing']);
  flow.reached([server('writing')]);
  flow.answered({ next: 'yes', said: 'I failed my exam' });
  assert.deepEqual(seen(flow), ['speak done', 'send done', 'writing done', 'yes waiting']);
  assert.equal(flow.steps[0].words, 'I failed my exam');
});

test('after the yes the same voice goes on, and a check made twice is shown twice', () => {
  const flow = createFlow();
  flow.speaking(); flow.sending(); flow.reached([server('safety')]); flow.answered({ next: 'yes' });
  flow.sending();
  flow.reached([server('safety'), server('matching', false)]);
  assert.deepEqual(seen(flow).slice(2), ['safety done', 'yes done', 'send done', 'safety done', 'matching doing']);
});

test('something typed starts a new way of its own once the last one has ended', () => {
  const flow = createFlow();
  flow.speaking(); flow.sending(); flow.answered({ next: 'ready' });
  flow.sending();
  assert.deepEqual(seen(flow), ['type done', 'send doing']);
});

test('a voice kept on the phone until its owner says yes is shown as waiting, and nothing as sent', () => {
  const flow = createFlow();
  flow.speaking(); flow.holding();
  assert.deepEqual(seen(flow), ['speak done', 'held waiting']);
  flow.sending();
  assert.deepEqual(seen(flow), ['speak done', 'held done', 'send doing']);
});

test('when something goes wrong it says where it stopped, and never that it arrived', () => {
  const flow = createFlow();
  flow.speaking(); flow.sending(); flow.reached([server('writing', false)]); flow.stopped();
  assert.deepEqual(seen(flow), ['speak done', 'send done', 'writing stopped']);
});

test('how each answer ends', () => {
  assert.deepEqual(endOf('/hear', { text: 'hello' }), { next: 'yes', said: 'hello' });
  assert.equal(endOf('/share', { result: 'story' }).next, 'ready');
  assert.equal(endOf('/teller/clips/1', { result: 'choose', danger: false }).next, 'choose');
  assert.equal(endOf('/teller/clips/1', { result: 'refused', danger: false }).next, 'stopped');
});

test('nothing is shown about someone who may be in danger', () => {
  assert.equal(endOf('/share', { result: 'help' }), null);
  assert.equal(endOf('/teller/clips/1', { result: 'added', danger: true }), null);
});

test('only what someone says is followed', () => {
  for (const path of ['/hear', '/share', '/stories/4/ask', '/teller/clips/1', '/teller/questions/3/answer', '/teller/waiting/2/choice']) assert.ok(followed(path, { method: 'POST' }), path);
  assert.ok(!followed('/voices', undefined) && !followed('/stories/4/saved', { method: 'POST' }) && !followed('/hear', undefined));
});

test('every step has a name, and the example is written in the language it says', () => {
  for (const name of ['speak', 'type', 'send', 'held', 'yes', 'choose', 'ready', 'writing', 'safety', 'kindness', 'translating', 'voice', 'matching']) assert.ok(STRINGS[`step_${name}`], name);
  assert.equal(exampleFor('hi-IN').from, 'ta-IN');
  assert.equal(exampleFor('ta-IN').from, 'hi-IN');
  assert.equal(exampleFor('kn-IN').to, 'en-IN');
  for (const example of EXAMPLES) assert.ok(example.said.includes(example.rough) && !Object.values(example.read).join().includes(example.rough));
});

test('the example ends in sign language, only with words people read, and says which have no sign yet', () => {
  for (const language of ['en-IN', 'ta-IN', 'hi-IN', 'kn-IN']) {
    const { read, signs } = exampleFor(language);
    for (const [word] of signs) assert.ok(read.includes(word), word);
    assert.ok(signs.some(([, signed]) => signed) && signs.some(([, signed]) => !signed), language);
  }
});

test('a card can follow a request without changing it, and a phone without one sends nothing more', async () => {
  const sent = [], told = [];
  globalThis.fetch = async (url, options) => { sent.push(options); return Response.json({ text: 'x' }); };
  await call('/hear', { method: 'POST', headers: { A: '1' } });
  watchCalls(() => ({ headers: { B: '2' }, answered: (body) => told.push(body), stopped: () => told.push('stopped') }));
  await call('/hear', { method: 'POST', headers: { A: '1' } });
  globalThis.fetch = async () => Response.json({ code: 'silent' }, { status: 422 });
  await assert.rejects(call('/hear', { method: 'POST' }), { code: 'silent' });
  watchCalls(null);
  assert.deepEqual(sent.map(({ headers }) => headers), [{ A: '1' }, { A: '1', B: '2' }]);
  assert.deepEqual(told, [{ text: 'x' }, 'stopped']);
});
