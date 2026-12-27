import assert from 'node:assert/strict';
import test from 'node:test';

import { AROUND, circle, places, strands } from '../naanum/static/line.js';

const points = (d) => [...d.matchAll(/-?\d+(?:\.\d+)?/g)].map(Number);
const start = (d) => points(d).slice(0, 2), end = (d) => points(d).slice(-2);
const leaving = (d) => { const p = points(d); return (p.at(-1) - p.at(-3)) / (p.at(-2) - p.at(-4)); };
const arriving = (d) => { const p = points(d); return (p[3] - p[1]) / (p[2] - p[0]); };

test('people stand on the left and on the right in turn', () => {
  assert.deepEqual([0, 1, 2, 3].map((i) => places(340, i).x), [52, 288, 52, 288]);
});

test('the line passes on both sides of a person, and never through them', () => {
  const { x, y } = places(340, 1), { come, go } = strands({ width: 340, height: 180, at: 1 });
  for (const list of [come.map(end), go.map(start)]) {
    assert.deepEqual(list.map(([a]) => a).sort((a, b) => a - b), [x - AROUND, x + AROUND]);
    for (const [, b] of list) assert.equal(b, y);
  }
});

test('it goes on from one voice to the next without a corner, whatever their heights', () => {
  for (const at of [0, 1, 2]) {
    const { go } = strands({ width: 340, height: 260, at }), { come } = strands({ width: 340, height: 130, at: at + 1 });
    go.forEach((d, i) => {
      assert.deepEqual([end(d), start(come[i])], [[170, 260], [170, 0]]);
      assert.ok(Math.abs(leaving(d) - arriving(come[i])) < 0.01, `${at} ${i}`);
    });
    assert.ok(Math.abs(leaving(go[0]) - leaving(go[1])) > 0.2); // and there the two sides cross
  }
});

test('it runs straight down beside the words, and turns only below them', () => {
  const { go } = strands({ width: 340, height: 300, at: 0 });
  for (const d of go) { const [x, , a, b] = points(d); assert.deepEqual([a, b], [x, 248]); }
});

test('it is closed around the first and the last voice, and opens towards the microphone', () => {
  const only = strands({ width: 340, height: 150, at: 0, first: true, last: true });
  assert.deepEqual([only.come.length, only.go.length], [1, 1]);
  const { go } = strands({ width: 340, height: 150, at: 0, last: 'mic' });
  assert.deepEqual(go.map(end).map(([x]) => x).sort((a, b) => a - b), [124, 216]);
  for (const d of go) assert.equal(points(d).at(-4), points(d).at(-2)); // straight down
});

test('everyone who answered has a place in the circle, and one is always free', () => {
  for (const [answers, seats] of [[0, 3], [1, 3], [2, 3], [3, 5], [4, 5], [7, 9], [8, 9], [40, 9]]) {
    const { dots, line, taken } = circle(answers);
    assert.equal(dots.length, seats);
    assert.equal(taken, Math.min(answers, 8));
    assert.ok(taken < seats && dots[0][1] > 60); // the free one is nearest to the thumb
    for (const [x, y] of line) assert.ok(Math.hypot(x, y) > 46 && Math.hypot(x, y) < 122);
  }
});
