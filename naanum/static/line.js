// One line joins everyone. As in a kolam, it passes on both sides of every dot, and here the dots are people.

import { kolam } from './kolam.js';

export const AROUND = 36, HIGH = 54, IN = 52; // how far the line keeps from someone's middle, and where that is
const BELOW = 52; // the room under the words where it turns, as in style.css
const MIC = 46; // half the width of the microphone, where the line ends
const SIDES = [{ long: 34, slope: 0.55 }, { long: 60, slope: 0.18 }]; // how each side of the line crosses the middle between two people

const n = (value) => Number(value.toFixed(1));
const curve = (...points) => `M${points.map(([x, y]) => `${n(x)} ${n(y)}`).join(' ').replace(/^(\S+ \S+) /, '$1C')}`;

/** Where person number `at` stands: on the left and on the right in turn. */
export const places = (width, at) => ({ x: at % 2 ? width - IN : IN, y: HIGH });

/** The two sides of the line that come to a person, and the two that go on. The one nearer to the middle is first.
 * It is closed above the `first` and below the `last`. With `last: 'mic'` it opens towards the microphone. */
export function strands({ width, height, at, first = false, last = false }) {
  const { x, y } = places(width, at), middle = width / 2, inward = at % 2 ? -1 : 1;
  const beside = [x + inward * AROUND, x - inward * AROUND], arc = (sweep) => [`M${x - AROUND} ${y}A${AROUND} ${AROUND} 0 0 ${sweep} ${x + AROUND} ${y}`];
  return {
    come: first ? arc(1) : SIDES.map(({ long, slope }, i) => curve([middle, 0], [middle - inward * long, long * slope], [beside[i], y - 46 + i * 2], [beside[i], y])),
    go: last === true ? arc(0) : SIDES.map(({ long, slope }, i) => {
      const turn = height - BELOW, down = `M${n(beside[i])} ${y}L${n(beside[i])} ${n(turn)}`, from = [beside[i], turn + (i ? 40 : 28)];
      const on = (...points) => `${down}C${points.map(([a, b]) => `${n(a)} ${n(b)}`).join(' ')}`;
      if (last === 'mic') { const to = middle - inward * MIC * (i ? -1 : 1); return on(from, [to, height - 30], [to, height]); }
      return on(from, [middle - inward * long, height - long * slope], [middle, height]);
    }),
  };
}

/** Once around a person, from the side where the line reaches them. */
export function around(width, at) {
  const { x, y } = places(width, at), side = at % 2 ? -AROUND : AROUND;
  return `M${x + side} ${y}A${AROUND} ${AROUND} 0 1 1 ${x - side} ${y}A${AROUND} ${AROUND} 0 1 1 ${x + side} ${y}`;
}

/** From the last voice around the closing words, and down to the microphone. `alone` when there is no voice above. */
export function ending(width, height, alone) {
  const middle = width / 2;
  const side = (s) => `M${n(middle + s * MIC)} ${alone ? 22 : 0}C${n(middle + s * MIC)} 50 ${n(middle + s * (middle - 14))} 20 ${n(middle + s * (middle - 14))} ${n(height / 2)}S${n(middle + s * MIC)} ${n(height - 40)} ${n(middle + s * MIC)} ${n(height)}`;
  return side(-1) + side(1) + (alone ? `M${n(middle - MIC)} 22C${n(middle - MIC)} -6 ${n(middle + MIC)} -6 ${n(middle + MIC)} 22` : '');
}

const SEATS = 8; // more would touch each other
/** One person in the middle, and everyone who answered around them on one line. The first place is always free. */
export function circle(answers) {
  const taken = Math.min(answers, SEATS), all = taken + 1;
  const shape = kolam({ dots: Math.max(3, all + (all % 2 ? 0 : 1)), radius: 84, swing: 28 });
  const turned = (points) => points.map(([x, y]) => [-x, -y]); // the free place is at the bottom, near the thumb
  return { line: turned(shape.line), dots: turned(shape.dots), taken };
}
