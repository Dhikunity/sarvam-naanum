// The shape of the person who signs.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { bend, headPlace, inFront, limbs, PER_POINT, SIZE, still } from '../naanum/static/person.js';
import { unpack } from '../naanum/static/signs.js';

const file = (name) => readFile(new URL(`../naanum/static/${name}`, import.meta.url));
const bytes = await file('signs.bin');
const library = unpack(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), JSON.parse(await file('signs.json')));
const point = ({ points }, i) => [...points.slice(i * PER_POINT, i * PER_POINT + 3)];
const good = ({ points, index }) => {
  assert.ok(points.length / PER_POINT <= 65535, 'more points than an index can name');
  assert.ok(points.every(Number.isFinite) && index.every((i) => i < points.length / PER_POINT));
};

test('the head, hair and body are closed surfaces without holes', () => {
  const { body, head } = still();
  for (const one of [...body, ...head]) {
    good(one);
    const edges = new Set();
    for (let i = 0; i < one.index.length; i += 3) for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) edges.add(`${one.index[i + a]} ${one.index[i + b]}`);
    const open = [...edges].filter((edge) => !edges.has(edge.split(' ').reverse().join(' ')) && point(one, Number(edge.split(' ')[0]))[1] > -1.9);
    assert.equal(open.length, 0); // only the shirt is open, at the very bottom, below the picture
  }
});

test('every frame of every sign gives arms and hands that can be drawn', () => {
  for (const frames of [...Object.values(library.signs), ...Object.values(library.letters)]) {
    assert.equal(frames[0].length, SIZE);
    for (const i of new Set([0, Math.floor(frames.length / 2), frames.length - 1])) good(limbs(frames[i]));
  }
});

test('a fingertip is where the signer had it', () => {
  const frame = library.signs.HAPPY[8], { points } = limbs(frame);
  const wrist = bend([-0.468, -0.130, -0.045], inFront([frame[3], frame[4], frame[5]]), [...frame.slice(0, 3)]).wrist;
  const tip = [0, 1, 2].map((c) => wrist[c] + frame[6 + 7 * 3 + c]); // the end of the first finger
  let near = 9;
  for (let i = 0; i < points.length; i += PER_POINT) near = Math.min(near, Math.hypot(points[i] - tip[0], points[i + 1] - tip[1]));
  assert.ok(near < 0.05, `${near}`);
});

test('the wrist never goes further than the arm can reach', () => {
  const { elbow, wrist } = bend([-0.5, 0, 0], [-4, 0, 0], [-0.5, -1, 0]);
  assert.ok(Math.abs(Math.hypot(wrist[0] + 0.5, wrist[1], wrist[2]) - 1.65) < 1e-6 && elbow.every(Number.isFinite));
});

test('the head turns without changing shape', () => {
  const frame = Float32Array.from(library.rest);
  frame.set([0, 0, 0.5, -0.2, 0.1], 132);
  const place = headPlace(frame), size = (i) => Math.hypot(place[i], place[i + 1], place[i + 2]);
  assert.ok(Math.abs(size(0) - size(4)) < 1e-6 && Math.abs(size(4) - size(8)) < 1e-6);
});
