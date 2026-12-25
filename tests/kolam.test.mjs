import assert from 'node:assert/strict';
import test from 'node:test';
import { kolam, pathOf } from '../naanum/static/kolam.js';

const shape = { dots: 11, radius: 100, swing: 20 };

test('the line ends where it began', () => {
  const { line } = kolam(shape);
  line[0].forEach((value, i) => assert.ok(Math.abs(value - line.at(-1)[i]) < 1e-6));
});

test('the line passes on both sides of every dot, and touches none', () => {
  const { line, dots } = kolam(shape);
  assert.equal(dots.length, 11);
  for (const [x, y] of dots) {
    const near = line.filter((point) => Math.hypot(point[0] - x, point[1] - y) < 21).map((point) => Math.hypot(...point));
    assert.ok(Math.min(...near) < 85 && Math.max(...near) > 115);
    assert.ok(line.every((point) => Math.hypot(point[0] - x, point[1] - y) > 8));
  }
});

test('it can be drawn', () => assert.match(pathOf(kolam(shape).line), /^M0\.0 -120\.0L.+Z$/));
