// The person who signs: a ready-made character (Microsoft Rocketbox, MIT licence) and how their bones follow a real signer.
// signs/avatar.mjs made the file. One frame of movement is described in signs.js. The middle of the shoulders is 0, y is up,
// z is towards the viewer, and 1 is 36 centimetres.

const HANDS = 1.09; // hands a little larger than life, because they carry the words
const SKIN = 0.045; // from the middle of a hand to its skin

const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const less = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const long = (a) => Math.hypot(a[0], a[1], a[2]);
const unit = (a) => { const n = long(a) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
const clamp = (v, low, high) => Math.min(high, Math.max(low, v));

// A turn is three columns: where the x, y and z of before have gone
const STILL = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
const apply = (m, v) => [m[0][0] * v[0] + m[1][0] * v[1] + m[2][0] * v[2], m[0][1] * v[0] + m[1][1] * v[1] + m[2][1] * v[2], m[0][2] * v[0] + m[1][2] * v[1] + m[2][2] * v[2]];
const after = (a, b) => b.map((column) => apply(a, column)); // first b, then a
const back = (m) => [0, 1, 2].map((r) => [m[0][r], m[1][r], m[2][r]]);
const around = (axis, angle) => { const c = Math.cos(angle), s = Math.sin(angle); return STILL.map((v) => add(add([v[0] * c, v[1] * c, v[2] * c], cross(axis, v), s), axis, dot(axis, v) * (1 - c))); };
/** The shortest turn from one direction to another. */
const swing = (from, to) => { const a = unit(from), b = unit(to), axis = cross(a, b), s = long(axis), c = dot(a, b); return s < 1e-6 ? STILL : around([axis[0] / s, axis[1] / s, axis[2] / s], Math.atan2(s, c)); };
/** Three directions that belong together: the first exactly, the second as nearly as possible. */
const frameOf = (first, second) => { const x = unit(first), z = unit(cross(x, second)); return [x, cross(z, x), z]; };
const between = (from, to) => after(to, back(from));
/** How far something is turned around an axis, seen along it. */
const twist = (axis, was, is) => { const a = unit(add(was, axis, -dot(axis, was))), b = unit(add(is, axis, -dot(axis, is))); return Math.atan2(dot(axis, cross(a, b)), dot(a, b)); };

/** The character from the file they are kept in. */
export function unpackPerson(buffer, { bones, parts, reach }) {
  const numbers = new Map(bones.map(({ name }, i) => [name, i])), depth = new Int16Array(buffer, reach.at, reach.n[0] * reach.n[1]);
  const step = [0, 1].map((k) => (reach.high[k] - reach.low[k]) / (reach.n[k] - 1));
  return {
    bones,
    number: (name) => numbers.get(name),
    bone: (name) => bones[numbers.get(name)],
    /** How far forward the body or the face comes at this place, or -2 beside them. */
    front(x, y) {
      const i = Math.round((x - reach.low[0]) / step[0]), j = Math.round((y - reach.low[1]) / step[1]);
      return i < 0 || j < 0 || i >= reach.n[0] || j >= reach.n[1] ? -2 : depth[j * reach.n[0] + i] / 1000;
    },
    parts: parts.map((part) => ({
      ...part,
      at: new Int16Array(buffer, part.at, part.points * 4), facing: new Int8Array(buffer, part.facing, part.points * 4), where: new Uint16Array(buffer, part.where, part.points * 2),
      bones: new Uint8Array(buffer, part.bones, part.points * 4), weights: new Uint8Array(buffer, part.weights, part.points * 4), index: new Uint16Array(buffer, part.index, part.triangles * 3),
      shapes: part.shapes.map(({ big, turn, at }) => ({ big, turn, by: new Int8Array(buffer, at, part.points * 6) })),
    })),
  };
}

/** Every triangle becomes four, and the new points lie on a curve instead of on a straight line, so that shoulders and sleeves are round. */
export function rounder(part) {
  const { points: n, index, far } = part, same = new Map(), group = new Uint32Array(n), lean = [];
  for (let v = 0; v < n; v += 1) { // points in the same place, on two sides of a seam, have to stay together
    const key = `${part.at[v * 4]} ${part.at[v * 4 + 1]} ${part.at[v * 4 + 2]}`;
    if (!same.has(key)) { same.set(key, lean.length); lean.push([0, 0, 0]); }
    group[v] = same.get(key);
    for (let c = 0; c < 3; c += 1) lean[group[v]][c] += part.facing[v * 4 + c];
  }
  const ways = lean.map(unit), pairs = [], known = new Map(), next = [];
  const middle = (a, b) => {
    const [p, q] = a < b ? [a, b] : [b, a], key = p * 65536 + q;
    if (!known.has(key)) { known.set(key, n + pairs.length); pairs.push(group[p] < group[q] ? [p, q] : [q, p]); }
    return known.get(key);
  };
  for (let i = 0; i < index.length; i += 3) {
    const [a, b, c] = index.subarray(i, i + 3), ab = middle(a, b), bc = middle(b, c), ca = middle(c, a);
    next.push(a, ab, ca, ab, b, bc, ca, bc, c, ab, bc, ca);
  }
  const grow = (from, wide) => { const o = new from.constructor((n + pairs.length) * wide); o.set(from); pairs.forEach(([p, q], i) => { for (let c = 0; c < wide; c += 1) o[(n + i) * wide + c] = Math.round((from[p * wide + c] + from[q * wide + c]) / 2); }); return o; };
  const at = grow(part.at, 4), facing = grow(part.facing, 4), bones = new Uint8Array(at.length), weights = new Uint8Array(at.length);
  bones.set(part.bones); weights.set(part.weights);
  pairs.forEach(([p, q], i) => {
    const o = (n + i) * 4, a = ways[group[p]], b = ways[group[q]], d = [0, 1, 2].map((c) => part.at[q * 4 + c] - part.at[p * 4 + c]), da = dot(d, a), db = dot(d, b);
    for (let c = 0; c < 3; c += 1) at[o + c] = Math.round((part.at[p * 4 + c] + part.at[q * 4 + c]) / 2 - (da * a[c] - db * b[c]) / 8);
    const way = unit([facing[o], facing[o + 1], facing[o + 2]]);
    for (let c = 0; c < 3; c += 1) facing[o + c] = Math.round(way[c] * 127);
    const held = new Map();
    for (const v of [p, q]) for (let k = v * 4; k < v * 4 + 4; k += 1) if (part.weights[k]) held.set(part.bones[k], (held.get(part.bones[k]) ?? 0) + part.weights[k]);
    const most = [...held].sort((x, y) => y[1] - x[1] || x[0] - y[0]).slice(0, 4), sum = most.reduce((s, [, w]) => s + w, 0);
    let left = 255;
    most.forEach(([bone, w], k) => { bones[o + k] = bone; weights[o + k] = Math.floor((w / sum) * 255); left -= weights[o + k]; });
    weights[o] += left;
  });
  return { ...part, far, points: n + pairs.length, triangles: next.length / 3, index: new Uint16Array(next), at, facing, where: grow(part.where, 2), bones, weights, shapes: part.shapes.map((shape) => ({ ...shape, by: grow(shape.by, 6) })) };
}

let loading = null;
/** Fetched once, with the pictures of the skin and the clothes. */
export function loadPerson() {
  loading ??= (async () => {
    const index = await (await fetch('/static/person.json')).json(), from = (name) => fetch(`/static/${name}?${index.version}`);
    const picture = async (name) => createImageBitmap(await (await from(`person-${name}.webp`)).blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const [bytes, ...pictures] = await Promise.all([from('person.bin').then((r) => r.arrayBuffer()), ...['head', 'head-shape', 'body', 'body-shape'].map(picture)]);
    const person = unpackPerson(bytes, index);
    return { ...person, parts: person.parts.map((part) => (part.name === 'body' ? rounder(rounder(part)) : rounder(part))), pictures: { head: pictures.slice(0, 2), body: pictures.slice(2) } };
  })().catch((problem) => { loading = null; throw problem; });
  return loading;
}

/** Where the elbow is, for a shoulder and a wrist, bending towards where the signer's elbow was. The wrist stays in reach. */
function bend(shoulder, wrist, hint, upper, fore) {
  let way = less(wrist, shoulder);
  const far = clamp(long(way), 0.30, upper + fore - 0.012);
  way = unit(way);
  const along = (upper ** 2 - fore ** 2 + far ** 2) / (2 * far);
  let side = less(hint, shoulder);
  side = add(side, way, -dot(side, way));
  if (long(side) < 0.05) side = [Math.sign(shoulder[0]) * 0.6, -1, -0.3];
  side = unit(add(side, way, -dot(side, way)));
  return { elbow: add(add(shoulder, way, along), side, Math.sqrt(Math.max(0, upper ** 2 - along ** 2))), wrist: add(shoulder, way, far), hinge: unit(cross(side, way)) };
}

/** All bones in one frame. `rows`: three rows of four numbers for each bone, for the graphics chip. `at(name)`: where a joint is. */
export function pose(person, f) {
  const { bones } = person, turns = bones.map(() => STILL), places = bones.map(({ at }) => at), size = bones.map(() => 1);
  const put = (name, turn, at, big = 1) => { const i = person.number(name); turns[i] = turn; places[i] = at; size[i] = big; };

  // The head turns, and the neck goes half of the way with it
  const [hx, , yaw, pitch, roll] = f.slice(132, 137), nod = (k) => after(around([0, 0, 1], roll * k - clamp(hx, -0.25, 0.25) * 0.35), after(around([0, 1, 0], yaw * k), around([1, 0, 0], pitch * k)));
  const neck = nod(0.45), skull = nod(1), from = person.bone('Neck').at;
  put('Neck', neck, from);
  put('Head', skull, add(from, apply(neck, less(person.bone('Head').at, from))));

  for (const [s, side, at] of [['R', -1, 0], ['L', 1, 66]]) {
    const rest = (name) => person.bone(`${s} ${name}`), collar = rest('Clavicle').at, upper0 = less(rest('Forearm').at, rest('UpperArm').at), fore0 = less(rest('Hand').at, rest('Forearm').at), upper = long(upper0), fore = long(fore0);
    const spot = (i) => [f[at + 3 + i * 3], f[at + 4 + i * 3], f[at + 5 + i * 3]]; // 1 to 20: a point of the hand, seen from the wrist
    const hint = [f[at], f[at + 1], clamp(f[at + 2], -0.5, 0.6)];

    // The hand first: how it is held doesn't depend on the arm
    const knuckles = (across, up) => frameOf(up, across), held = between(knuckles(less(rest('Finger4').at, rest('Finger1').at), less(rest('Finger2').at, rest('Hand').at)), knuckles(less(spot(17), spot(5)), spot(9)));
    const fingers = [], reach = [[0, 0, 0]];
    for (let finger = 0; finger < 5; finger += 1) {
      let turn = held, joint = apply(held, less(rest(`Finger${finger}`).at, rest('Hand').at)).map((v) => v * HANDS);
      for (let j = 0; j < 3; j += 1) {
        const name = `Finger${finger}${j || ''}`, next = j < 2 ? less(rest(`Finger${finger}${j + 1}`).at, rest(name).at) : rest(name).way.map((v) => v * 0.062), k = 1 + finger * 4 + j;
        turn = after(swing(apply(turn, next), less(spot(k + 1), spot(k))), turn);
        fingers.push({ name, turn, joint });
        joint = add(joint, apply(turn, next), HANDS);
        reach.push(joint);
      }
    }

    // The hand stays in front of the body and the face, never inside them
    let wrist = [f[at + 3], f[at + 4], clamp(f[at + 5], -0.1, 1.3)];
    const ahead = (w) => Math.max(0, ...reach.map((p) => person.front(w[0] + p[0], w[1] + p[1]) + SKIN - w[2] - p[2]));
    const arm = (w) => {
      let shoulder = rest('UpperArm').at, found = bend(shoulder, w, hint, upper, fore);
      const lift = clamp((found.elbow[1] - shoulder[1] + 0.25) / upper, 0, 1) * 0.28; // the shoulder goes up with the elbow
      shoulder = add(collar, apply(around([0, 0, side], lift), less(shoulder, collar)));
      return { ...bend(shoulder, w, hint, upper, fore), shoulder, lift };
    };
    let found = arm(wrist);
    for (let again = 0; again < 3; again += 1) { // in reach, and in front
      const need = ahead(found.wrist);
      if (need < 0.002) break;
      wrist = add(found.wrist, [0, 0, need + 0.004]);
      found = arm(wrist);
    }
    const { shoulder, elbow, hinge, lift } = found, up = less(elbow, shoulder), down = less(found.wrist, elbow), turned = around([0, 0, side], lift);

    // The arm bends at the elbow like a hinge. What the shoulder and the hand turn is spread along the arm
    const hinge0 = cross(upper0, fore0), whole = between(frameOf(upper0, hinge0), frameOf(up, hinge)), first = after(swing(apply(turned, upper0), up), turned), axis = unit(up);
    const by = twist(axis, apply(first, unit(hinge0)), hinge);
    put(`${s} Clavicle`, turned, collar);
    put(`${s} UpperArm`, first, shoulder); put(`${s} UpperArm half`, after(around(axis, by / 2), first), shoulder); put(`${s} UpperArm full`, whole, shoulder);
    const low = between(frameOf(fore0, hinge0), frameOf(down, hinge)), pole = unit(down), across = unit(cross(fore0, hinge0));
    const flat = after(swing(apply(held, fore0), down), held), wring = twist(pole, apply(low, across), apply(flat, across));
    const half = Math.abs(wring) < 2.3 ? wring / 2 : (Math.sign(wring) * 1.15 * (Math.PI - Math.abs(wring))) / (Math.PI - 2.3); // no sudden flip when the hand is turned all the way
    put(`${s} Forearm`, low, elbow); put(`${s} Forearm half`, after(around(pole, half), low), elbow); put(`${s} Forearm full`, after(around(pole, wring), low), elbow);
    put(`${s} Hand`, held, found.wrist, HANDS);
    for (const { name, turn, joint } of fingers) put(`${s} ${name}`, turn, add(found.wrist, joint), HANDS);
  }

  const rows = new Float32Array(bones.length * 12);
  bones.forEach(({ at }, i) => {
    const m = turns[i], k = size[i], gone = apply(m, at);
    for (let r = 0; r < 3; r += 1) rows.set([m[0][r] * k, m[1][r] * k, m[2][r] * k, places[i][r] - gone[r] * k], i * 12 + r * 4);
  });
  return { rows, at: (name) => places[person.number(name)] };
}
