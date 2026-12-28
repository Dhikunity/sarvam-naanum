// The movements of the signs, and how they follow one another. Nothing here touches the page.
// The movements are points read from recordings of real signers. See signs/README.md for whose they are.

export const SIZE = 145; // one frame: right arm (elbow, wrist) and 20 points of the hand around the wrist, the same for the left, head (5), face (8)
const ARMS = 12, REST = SIZE - ARMS;
const ARM_AT = [0, 1, 2, 3, 4, 5, 66, 67, 68, 69, 70, 71]; // where the arms are in a frame. They are kept more finely than the rest
const OTHERS = Array.from({ length: SIZE }, (_, i) => i).filter((i) => !ARM_AT.includes(i));
const LETTER = 420, NO_SIGN = 700, BETWEEN = 380, SLOWEST = 420, QUICKEST = 160; // thousandths of a second

/** Every sign and letter as frames, from the file they are kept in. */
export function unpack(buffer, { signs, letters, rest, rate, version }) {
  const read = ({ at, frames }) => {
    const arms = new Int16Array(buffer, at, frames * ARMS), others = new Int8Array(buffer, at + frames * ARMS * 2, frames * REST);
    return Array.from({ length: frames }, (_, f) => {
      const frame = new Float32Array(SIZE);
      ARM_AT.forEach((to, i) => { frame[to] = arms[f * ARMS + i] / 1000; });
      OTHERS.forEach((to, i) => { frame[to] = others[f * REST + i] / 100; });
      return frame;
    });
  };
  const all = (found) => Object.fromEntries(Object.entries(found).map(([name, place]) => [name, read(place)]));
  return { signs: all(signs), letters: all(letters), rest: read(rest)[0], rate, version };
}

let loading = null;
/** Fetched once, when someone first asks for signs. */
export function loadSigns(fetch = globalThis.fetch.bind(globalThis)) {
  loading ??= (async () => {
    const index = await (await fetch('/static/signs.json')).json();
    return unpack(await (await fetch(`/static/signs.bin?${index.version}`)).arrayBuffer(), index);
  })().catch((problem) => { loading = null; throw problem; });
  return loading;
}

const soft = (x) => x * x * (3 - 2 * x);
const far = (a, b) => Math.max(...[3, 69].map((i) => Math.hypot(a[i] - b[i], a[i + 1] - b[i + 1], a[i + 2] - b[i + 2])));

/** All of what is signed, on one line of time. `at(ms)` gives the frame to draw and which item it belongs to. */
export function createTimeline(sentences, { signs, letters, rest, rate }) {
  const keys = [{ t: 0, frame: rest }], items = [], step = 1000 / rate;
  let now = 0;
  const reach = (frame) => { // hands travel to where the next sign begins, longer when it is far
    const last = keys.at(-1).frame;
    now += Math.min(SLOWEST, Math.max(QUICKEST, 130 + far(last, frame) * 210));
    keys.push({ t: now, frame, travel: true });
  };
  const hold = (time) => { now += time; keys.push({ t: now, frame: keys.at(-1).frame }); };
  sentences.forEach(({ face, items: found }, sentence) => {
    if (sentence) hold(BETWEEN);
    for (const item of found) {
      const start = now, movement = signs[item.sign], spelled = item.spell && [...item.spell].every((letter) => letters[letter]);
      let from = null;
      if (movement) {
        reach(movement[0]);
        from = now;
        movement.slice(1).forEach((frame) => { now += step; keys.push({ t: now, frame }); });
        if (movement.length < 5) hold(LETTER);
      } else if (spelled) {
        for (const letter of item.spell) {
          reach(letters[letter][0]);
          from ??= now;
          letters[letter].slice(1).forEach((frame) => { now += step; keys.push({ t: now, frame }); });
          if (letters[letter].length < 5) hold(LETTER);
        }
      } else {
        reach(rest);
        from = start;
        hold(NO_SIGN);
      }
      items.push({ ...item, sentence, face, from: movement || spelled ? start + (from - start) / 2 : from, to: now, signed: Boolean(movement || spelled) });
    }
  });
  reach(rest);

  function at(time) {
    const t = Math.min(Math.max(time, 0), now);
    let low = 0, high = keys.length - 1;
    while (high - low > 1) { const middle = (low + high) >> 1; if (keys[middle].t <= t) low = middle; else high = middle; }
    const a = keys[low], b = keys[high] ?? a, part = b.t > a.t ? (t - a.t) / (b.t - a.t) : 1, mix = b.travel ? soft(part) : part;
    const frame = a.frame.map((v, i) => v + (b.frame[i] - v) * mix);
    const item = items.findIndex(({ from, to }) => t >= from && t < to), here = items[item];
    if (here?.face) { // these come from us, not from a recording, so they are kept gentle
      const strength = Math.min(1, (t - here.from) / 150, (here.to - t) / 150);
      if (here.face === 'no') { // only with the "no" itself: a whole sentence of it looks angry
        if (/\b(NOT|NEVER|NO|NOTHING|NONE)\b/.test(here.sign ?? '')) frame[134] += Math.sin(((t - here.from) / 420) * Math.PI * 2) * 0.22 * strength;
      } else { frame[137] = Math.min(1, frame[137] + 0.6 * strength); frame[135] += 0.06 * strength; }
    }
    return { frame, item: item < 0 ? null : item };
  }
  return { length: now, items, at };
}
