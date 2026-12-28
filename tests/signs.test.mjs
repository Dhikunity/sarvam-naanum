import assert from 'node:assert/strict';
import test from 'node:test';
import { createTimeline, unpack } from '../naanum/static/signs.js';

const SIZE = 145;
/** A library with a few frames per sign. Every number of a frame is the same, so that it is easy to see where we are. */
function library(signs, letters = {}) {
  const all = { REST: [0], ...signs }, index = { rate: 10, version: 'x', signs: {}, letters: {}, rest: null };
  const bytes = [];
  const put = (values) => {
    const at = bytes.length, arms = new Int16Array(values.flatMap((v) => Array(12).fill(v * 1000))), rest = new Int8Array(values.flatMap((v) => [...Array(120).fill(v * 100), ...Array(5).fill(v * 100), ...Array(8).fill(v * 100)]));
    bytes.push(...new Uint8Array(arms.buffer), ...new Uint8Array(rest.buffer));
    if (bytes.length % 2) bytes.push(0);
    return { at, frames: values.length };
  };
  for (const [name, values] of Object.entries(all)) index.signs[name] = put(values);
  for (const [name, values] of Object.entries(letters)) index.letters[name] = put(values);
  index.rest = index.signs.REST; delete index.signs.REST;
  return unpack(new Uint8Array(bytes).buffer, index);
}
const said = (...items) => [{ face: '', items }];

test('numbers come out as they went in', () => {
  const { signs } = library({ GO: [0.5, -0.25] });
  assert.equal(signs.GO.length, 2);
  assert.equal(signs.GO[0].length, SIZE);
  assert.ok(Math.abs(signs.GO[0][0] - 0.5) < 0.002 && Math.abs(signs.GO[1][144] + 0.25) < 0.02 && Math.abs(signs.GO[1][50] + 0.25) < 0.02);
});

test('it begins and ends at rest, and shows each sign in order', () => {
  const line = createTimeline(said({ sign: 'GO', said: 'go' }, { sign: 'HOME', said: 'home' }), library({ GO: [0.5, 0.5, 0.5], HOME: [-0.5, -0.5, -0.5] }));
  assert.ok(Math.abs(line.at(0).frame[0]) < 0.01 && Math.abs(line.at(line.length).frame[0]) < 0.01);
  const seen = [];
  for (let t = 0; t < line.length; t += 20) { const { item } = line.at(t); if (item !== seen.at(-1)) seen.push(item); }
  assert.deepEqual(seen.filter((item) => item !== null), [0, 1]);
  const { from, to } = line.items[0];
  assert.ok(Math.abs(line.at((from + to) / 2).frame[0] - 0.5) < 0.01);
});

test('hands move from one sign to the next without a jump', () => {
  const line = createTimeline(said({ sign: 'GO', said: '' }, { sign: 'HOME', said: '' }), library({ GO: [0.5, 0.5], HOME: [-0.5, -0.5] }));
  let before = line.at(0).frame[3];
  for (let t = 10; t <= line.length; t += 10) { const here = line.at(t).frame[3]; assert.ok(Math.abs(here - before) < 0.13, `${t}: ${before} ${here}`); before = here; }
});

test('a name is spelled, each letter held for a moment', () => {
  const line = createTimeline(said({ spell: 'AB', said: 'Ab' }), library({}, { A: [0.4], B: [-0.4] }));
  assert.equal(line.items.length, 1);
  let a = 0, b = 0;
  for (let t = 0; t < line.length; t += 10) { const v = line.at(t).frame[0]; if (Math.abs(v - 0.4) < 0.01) a += 10; if (Math.abs(v + 0.4) < 0.01) b += 10; }
  assert.ok(a >= 300 && b >= 300);
});

test('a word without a sign gets its moment on screen, and no made-up movement', () => {
  const line = createTimeline(said({ said: 'elephant' }), library({}));
  const { from, to } = line.items[0];
  assert.ok(to - from >= 500);
  assert.ok(Math.abs(line.at((from + to) / 2).frame[0]) < 0.01);
});

test('a question lifts the eyebrows, and a no shakes the head', () => {
  const lib = library({ GO: [0, 0, 0, 0, 0, 0], NOT: [0, 0, 0, 0, 0, 0] });
  const middle = (line, i) => line.at((line.items[i].from + line.items[i].to) / 2).frame;
  assert.ok(middle(createTimeline([{ face: 'yes_no', items: [{ sign: 'GO', said: '' }] }], lib), 0)[137] > 0.3);
  const no = createTimeline([{ face: 'no', items: [{ sign: 'GO', said: '' }, { sign: 'NOT', said: '' }] }], lib), turns = new Set();
  for (let t = no.items[1].from; t < no.items[1].to; t += 20) turns.add(Math.sign(Math.round(no.at(t).frame[134] * 50)));
  assert.ok(turns.has(1) && turns.has(-1));
});

test('two sentences have a pause between them', () => {
  const lib = library({ GO: [0.5, 0.5] }), go = { sign: 'GO', said: '' };
  const one = createTimeline(said(go, go), lib), two = createTimeline([...said(go), ...said(go)], lib);
  assert.ok(two.length > one.length);
  assert.deepEqual(two.items.map(({ sentence }) => sentence), [0, 1]);
});

test('an old list of signs never breaks the page', () => {
  const line = createTimeline(said({ sign: 'GONE', said: 'x' }, { spell: 'Q', said: 'q' }), library({}));
  assert.equal(line.items.length, 2);
  assert.ok(line.length > 0 && line.at(100).frame.every(Number.isFinite));
});
