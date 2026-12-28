// The person who signs: how the bones follow the movement of a real signer.
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { pose, rounder, unpackPerson } from '../naanum/static/person.js';
import { SIZE, unpack } from '../naanum/static/signs.js';

const file = (name) => readFile(new URL(`../naanum/static/${name}`, import.meta.url));
const whole = (bytes) => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
const library = unpack(whole(await file('signs.bin')), JSON.parse(await file('signs.json')));
const person = unpackPerson(whole(await file('person.bin')), JSON.parse(await file('person.json')));
const less = (a, b) => a.map((v, i) => v - b[i]), long = (a) => Math.hypot(...a), dot = (a, b) => a.reduce((n, v, i) => n + v * b[i], 0);
const angle = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(a, b) / long(a) / long(b)))) * 180 / Math.PI;
const some = [...Object.entries(library.signs), ...Object.entries(library.letters)].flatMap(([name, frames]) => [...new Set([0, frames.length >> 1, frames.length - 1])].map((i) => [name, frames[i]]));

test('the person is whole: every point hangs on bones that exist, with all of its weight', () => {
  for (const part of person.parts) {
    assert.ok(part.index.every((i) => i < part.points));
    assert.ok(part.bones.every((b) => b < person.bones.length));
    for (let v = 0; v < part.points; v += 1) assert.equal(part.weights.slice(v * 4, v * 4 + 4).reduce((a, b) => a + b), 255);
  }
  assert.equal(person.parts.find(({ name }) => name === 'head').shapes.length, 8);
});

test('a rounder surface keeps its weight, opens no holes and stays close to the first one', () => {
  for (const part of person.parts) {
    const round = rounder(part), where = (one, v) => one.at.slice(v * 4, v * 4 + 3).join();
    const open = (one) => { // edges with a triangle on one side only
      const edges = new Set();
      for (let i = 0; i < one.index.length; i += 3) for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) edges.add(`${where(one, one.index[i + a])} ${where(one, one.index[i + b])}`);
      return [...edges].filter((edge) => !edges.has(edge.split(' ').reverse().join(' '))).length;
    };
    assert.equal(round.triangles, part.triangles * 4);
    assert.equal(open(round), open(part) * 2);
    for (let v = 0; v < round.points; v += 1) assert.equal(round.weights.slice(v * 4, v * 4 + 4).reduce((a, b) => a + b), 255);
    assert.ok(rounder(round).points < 65536);
  }
});

test('every frame of every sign can be drawn', () => {
  for (const [name, frame] of some) {
    assert.equal(frame.length, SIZE);
    assert.ok(pose(person, frame).rows.every(Number.isFinite), name);
  }
});

test('no bone gets longer or shorter', () => {
  const pairs = [['R UpperArm', 'R Forearm'], ['R Forearm', 'R Hand'], ['L UpperArm', 'L Forearm'], ['L Forearm', 'L Hand']];
  for (const [name, frame] of some) {
    const { at } = pose(person, frame);
    for (const [a, b] of pairs) assert.ok(Math.abs(long(less(at(b), at(a))) - long(less(person.bone(b).at, person.bone(a).at))) < 1e-3, `${name} ${a}`);
  }
});

test('the fingers point where the fingers of the signer pointed', () => {
  for (const [name, frame] of some) {
    const { at } = pose(person, frame);
    for (const [side, from] of [['R', 6], ['L', 72]]) for (const [finger, k] of [[1, 5], [2, 9], [3, 13], [4, 17]]) {
      const spot = (i) => [...frame.slice(from + (i - 1) * 3, from + i * 3)];
      assert.ok(angle(less(at(`${side} Finger${finger}1`), at(`${side} Finger${finger}`)), less(spot(k + 1), spot(k))) < 1, `${name} ${side}${finger}`);
      assert.ok(angle(less(at(`${side} Finger${finger}2`), at(`${side} Finger${finger}1`)), less(spot(k + 2), spot(k + 1))) < 1, `${name} ${side}${finger}`);
    }
  }
});

test('the wrists are where the signer had them, as far as the arm reaches', () => {
  let far = 0, seen = 0;
  for (const [, frame] of some) {
    const { at } = pose(person, frame);
    for (const [side, from] of [['R', 3], ['L', 69]]) if (frame[from + 1] > -1.3) { // in the picture
      seen += 1;
      if (Math.hypot(at(`${side} Hand`)[0] - frame[from], at(`${side} Hand`)[1] - frame[from + 1]) > 0.12) far += 1;
    }
  }
  assert.ok(far / seen < 0.01, `${far} of ${seen}`);
});

test('hands never go into the body or the face', () => {
  for (const [name, frame] of some) {
    const { at } = pose(person, frame);
    for (const side of ['R', 'L']) for (const joint of ['Hand', 'Finger1', 'Finger12', 'Finger22', 'Finger42']) {
      const [x, y, z] = at(`${side} ${joint}`);
      if (y > -1.4) assert.ok(z > person.front(x, y) - 0.02, `${name} ${side} ${joint} ${z} ${person.front(x, y)}`);
    }
  }
});

test('the head turns the way the signer turned it, and the rest of the body stays', () => {
  const frame = Float32Array.from(library.rest);
  frame.set([0, 0, 0.4, 0, 0], 132);
  const { rows, at } = pose(person, frame), head = person.bones.findIndex(({ name }) => name === 'Head');
  const nose = [2, 6, 10].map((i) => rows[head * 12 + i]); // where the front of the head looks
  assert.ok(Math.abs(Math.atan2(nose[0], nose[2]) - 0.4) < 0.02);
  assert.deepEqual(at('Body').map((v) => +v.toFixed(3)), person.bone('Body').at.map((v) => +v.toFixed(3)));
});
