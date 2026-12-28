// The shape of the person who signs. The head, hair and body are modelled once as smooth volumes that melt into each other, and
// turned into a surface. The arms and hands are made again for every frame, straight from the finger positions of real signers:
// nothing is fitted to a ready-made skeleton, so the fingers are exactly where the signer's were.
// One frame is 145 numbers: right arm (elbow, wrist) and 20 hand points, the same for the left, head (5), face (8).
// Shoulder width is 1, the middle of the shoulders is 0, y is up, z is towards the viewer.

export const SIZE = 145, PER_POINT = 13; // numbers for one point of a surface: where, facing, own place, colour, kind
export const PLAIN = 0, FACE = 1, TIP = 2, SHIRT = 3, HAIRY = 4;
const SKIN = [0.62, 0.395, 0.275], HAIR = [0.075, 0.058, 0.066], CLOTH = [0.145, 0.185, 0.44], EDGE = [0.80, 0.11, 0.38];
const UPPER = 0.86, FORE = 0.80, HEAD = 1.12;

const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const less = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const long = (a) => Math.hypot(a[0], a[1], a[2]);
const unit = (a) => { const n = long(a) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
const clamp = (v, low, high) => Math.min(high, Math.max(low, v));

/** Where the elbow is, for a shoulder and a wrist, bending towards where the signer's elbow was. The wrist stays in reach. */
export function bend(shoulder, wrist, hint) {
  let way = less(wrist, shoulder);
  const far = clamp(long(way), 0.25, UPPER + FORE - 0.01);
  way = unit(way);
  const end = add(shoulder, way, far), along = (UPPER ** 2 - FORE ** 2 + far ** 2) / (2 * far);
  let side = less(hint, shoulder);
  side = add(side, way, -dot(side, way));
  if (long(side) < 0.05) side = [Math.sign(shoulder[0]) * 0.6, -1, -0.3];
  return { elbow: add(add(shoulder, way, along), unit(add(side, way, -dot(side, way))), Math.sqrt(Math.max(0, UPPER ** 2 - along ** 2))), wrist: end };
}

/** Hands stay in front of the body and the face, never inside them. */
export function inFront([x, y, z]) {
  let need = -9;
  const chest = 1 - (x / 0.56) ** 2;
  if (y < 0.12 && y > -1.9 && chest > 0) need = 0.10 + 0.20 * Math.sqrt(chest);
  const head = 1 - (x / 0.36) ** 2 - ((y - 0.66) / 0.46) ** 2;
  if (head > 0) need = Math.max(need, 0.12 + 0.36 * Math.sqrt(head));
  return [x, y, Math.max(z, need)];
}

// ---------- volumes: how far a place is from a surface, less than 0 inside ----------
const melt = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * 0.25; };
const carve = (a, b, k) => -melt(-a, b, k); // a without b
const egg = (x, y, z, cx, cy, cz, rx, ry, rz) => {
  const px = x - cx, py = y - cy, pz = z - cz, a = Math.hypot(px / rx, py / ry, pz / rz);
  return a < 1e-6 ? -Math.min(rx, ry, rz) : (a * (a - 1)) / Math.hypot(px / (rx * rx), py / (ry * ry), pz / (rz * rz));
};
const rod = (x, y, z, a, b, ra, rb) => {
  const vx = b[0] - a[0], vy = b[1] - a[1], vz = b[2] - a[2], px = x - a[0], py = y - a[1], pz = z - a[2];
  const t = clamp((px * vx + py * vy + pz * vz) / (vx * vx + vy * vy + vz * vz), 0, 1);
  return Math.hypot(px - vx * t, py - vy * t, pz - vz * t) - ra - (rb - ra) * t;
};

function headAt(x, y, z) { // the same on both sides
  const s = Math.abs(x);
  let d = egg(s, y, z, 0, 0.105, -0.045, 0.268, 0.285, 0.305);
  d = melt(d, egg(s, y, z, 0, -0.055, 0.045, 0.222, 0.265, 0.228), 0.10);
  d = melt(d, egg(s, y, z, 0, -0.245, 0.120, 0.105, 0.078, 0.098), 0.13);
  d = melt(d, egg(s, y, z, 0.118, -0.070, 0.150, 0.095, 0.095, 0.092), 0.09);
  d = melt(d, rod(s, y, z, [0, 0.105, 0.236], [0.17, 0.095, 0.185], 0.022, 0.020), 0.08);
  d = carve(d, egg(s, y, z, 0.122, 0.030, 0.335, 0.078, 0.050, 0.075), 0.06);
  d = melt(d, rod(s, y, z, [0, 0.050, 0.262], [0, -0.052, 0.318], 0.016, 0.028), 0.045);
  d = melt(d, egg(s, y, z, 0.027, -0.060, 0.290, 0.021, 0.017, 0.026), 0.035);
  d = melt(d, rod(s, y, z, [0, -0.146, 0.268], [0.050, -0.153, 0.245], 0.014, 0.007), 0.030);
  d = melt(d, rod(s, y, z, [0, -0.174, 0.264], [0.036, -0.170, 0.248], 0.017, 0.009), 0.030);
  const ear = carve(egg(s, y, z, 0.272 + (y + 0.01) * 0.16, -0.005, -0.030, 0.026, 0.078, 0.050), egg(s, y, z, 0.315, 0.004, -0.012, 0.024, 0.046, 0.028), 0.02);
  return melt(d, ear, 0.025);
}

function hairAt(x, y, z) {
  let d = egg(x, y, z, 0, 0.128, -0.062, 0.284, 0.312, 0.326);
  d = melt(d, egg(x, y, z, -0.045, 0.318, 0.075, 0.160, 0.105, 0.165), 0.17);
  d = melt(d, egg(x, y, z, 0.100, 0.300, 0.075, 0.100, 0.090, 0.140), 0.13);
  // Combed to one side, away from a parting
  const comb = Math.sin((z * 0.95 + y * 0.75 + x * 0.42) * 44), top = clamp((y - 0.02) / 0.2, 0, 1);
  d -= 0.0052 * comb * (0.45 + 0.55 * top) - 0.020 * Math.exp(-(((x + 0.135 + z * 0.10) / 0.018) ** 2)) * clamp((y - 0.22) / 0.08, 0, 1) * clamp((z + 0.10) / 0.12, 0, 1);
  // It ends at a line that runs from the forehead, in front of the ears and around the neck
  const s = Math.abs(x), front = clamp((z - 0.03) / 0.17, 0, 1), back = clamp((-0.03 - z) / 0.12, 0, 1);
  const line = 0.015 + front * front * (3 - 2 * front) * (0.210 + 0.034 * Math.cos((x + 0.10) * 9) + 0.007 * comb) - back * back * (3 - 2 * back) * 0.215;
  return -melt(-d, y - line - s * 0.02, 0.035);
}

function shirtAt(x, y, z) {
  const s = Math.abs(x);
  let d = egg(s, y, z, 0, -0.37, -0.02, 0.415, 0.52, 0.245);
  const low = clamp((-0.95 - y) / 0.75, 0, 1), wide = 0.372 + 0.055 * low * low * (3 - 2 * low), waist = (Math.hypot(s / wide, (z + 0.02) / 0.225) - 1) * 0.225;
  d = melt(d, -melt(-waist, -(y + 0.52), 0.30), 0.34);
  d = melt(d, rod(s, y, z, [0.08, -0.060, -0.045], [0.450, -0.130, -0.045], 0.110, 0.124), 0.16);
  d = melt(d, rod(s, y, z, [0, 0.085, -0.055], [0.38, -0.045, -0.050], 0.105, 0.080), 0.12);
  return d;
}
const neckAt = (x, y, z) => melt(rod(x, y, z, [0, -0.15, -0.045], [0, 0.40, 0.0], 0.128, 0.116), egg(x, y, z, 0, -0.12, 0.0, 0.22, 0.10, 0.17), 0.10);

/** The surface of a volume, as triangles. Every point is then moved exactly onto the surface, so that it is smooth. */
export function surface(at, low, high, step, colour, kind) {
  const n = [0, 1, 2].map((i) => Math.ceil((high[i] - low[i]) / step) + 1), [nx, ny, nz] = n, value = new Float32Array(nx * ny * nz), cell = new Int32Array(nx * ny * nz).fill(-1);
  const id = (i, j, k) => i + nx * (j + ny * k);
  const BLOCK = 4, clear = BLOCK * step * 1.6; // most of the space is far from the surface, and needs only one look for each block
  for (let k = 0; k < nz; k += BLOCK) for (let j = 0; j < ny; j += BLOCK) for (let i = 0; i < nx; i += BLOCK) {
    const middle = at(low[0] + (i + 1.5) * step, low[1] + (j + 1.5) * step, low[2] + (k + 1.5) * step), near = Math.abs(middle) < clear;
    for (let c = k; c < Math.min(k + BLOCK, nz); c += 1) for (let b = j; b < Math.min(j + BLOCK, ny); b += 1) for (let a = i; a < Math.min(i + BLOCK, nx); a += 1) value[id(a, b, c)] = near ? at(low[0] + a * step, low[1] + b * step, low[2] + c * step) : middle;
  }
  const points = [], index = [];
  for (let k = 0; k < nz - 1; k += 1) for (let j = 0; j < ny - 1; j += 1) for (let i = 0; i < nx - 1; i += 1) {
    const o = id(i, j, k), nought = value[o] < 0;
    if (nought === value[o + 1] < 0 && nought === value[o + nx] < 0 && nought === value[o + nx + 1] < 0 && nought === value[o + nx * ny] < 0
      && nought === value[o + nx * ny + 1] < 0 && nought === value[o + nx * ny + nx] < 0 && nought === value[o + nx * ny + nx + 1] < 0) continue;
    let sx = 0, sy = 0, sz = 0, count = 0;
    for (let axis = 0; axis < 3; axis += 1) for (let u = 0; u < 2; u += 1) for (let v = 0; v < 2; v += 1) {
      const c = axis === 0 ? [0, u, v] : axis === 1 ? [u, 0, v] : [u, v, 0], e = [...c];
      e[axis] = 1;
      const a = value[id(i + c[0], j + c[1], k + c[2])], b = value[id(i + e[0], j + e[1], k + e[2])];
      if ((a < 0) === (b < 0)) continue;
      const t = a / (a - b);
      sx += c[0] + (e[0] - c[0]) * t; sy += c[1] + (e[1] - c[1]) * t; sz += c[2] + (e[2] - c[2]) * t; count += 1;
    }
    let p = [low[0] + (i + sx / count) * step, low[1] + (j + sy / count) * step, low[2] + (k + sz / count) * step], facing;
    for (let again = 0; again < 2; again += 1) {
      const h = 0.0015, g = [at(p[0] + h, p[1], p[2]) - at(p[0] - h, p[1], p[2]), at(p[0], p[1] + h, p[2]) - at(p[0], p[1] - h, p[2]), at(p[0], p[1], p[2] + h) - at(p[0], p[1], p[2] - h)], steep = long(g) / (2 * h) || 1;
      facing = unit(g);
      if (again < 1) p = add(p, facing, -clamp(at(p[0], p[1], p[2]) / steep, -step * 0.6, step * 0.6));
    }
    cell[id(i, j, k)] = points.length / PER_POINT;
    points.push(...p, ...facing, ...p, ...colour, kind);
  }
  for (let k = 1; k < nz - 1; k += 1) for (let j = 1; j < ny - 1; j += 1) for (let i = 1; i < nx - 1; i += 1) {
    const a = value[id(i, j, k)] < 0;
    for (const [next, q] of [[id(i + 1, j, k), [id(i, j - 1, k - 1), id(i, j, k - 1), id(i, j, k), id(i, j - 1, k)]], [id(i, j + 1, k), [id(i - 1, j, k - 1), id(i - 1, j, k), id(i, j, k), id(i, j, k - 1)]], [id(i, j, k + 1), [id(i - 1, j - 1, k), id(i, j - 1, k), id(i, j, k), id(i - 1, j, k)]]]) {
      if ((value[next] < 0) === a) continue;
      const [p, r, s, t] = a ? q.map((c) => cell[c]) : q.map((c) => cell[c]).reverse();
      index.push(p, r, s, p, s, t);
    }
  }
  return { points: new Float32Array(points), index: new Uint16Array(index) };
}

/** What never changes shape. The head is upright, around its own middle. */
export const still = () => ({
  body: [surface(shirtAt, [-0.70, -2.0, -0.42], [0.70, 0.26, 0.42], 0.031, CLOTH, SHIRT), surface(neckAt, [-0.28, -0.34, -0.26], [0.28, 0.58, 0.26], 0.026, SKIN, PLAIN)],
  head: [surface(headAt, [-0.36, -0.38, -0.42], [0.36, 0.46, 0.42], 0.0165, SKIN, FACE), surface(hairAt, [-0.36, -0.30, -0.46], [0.36, 0.50, 0.38], 0.0155, HAIR, HAIRY)],
});

/** How the head stands in this frame, as a 4 by 4 table of columns. */
export function headPlace(f) {
  const [hx, hy, yaw, pitch, roll] = f.slice(132, 137), cy = Math.cos(yaw), sy = Math.sin(yaw), cx = Math.cos(pitch), sx = Math.sin(pitch), cz = Math.cos(roll), sz = Math.sin(roll);
  const turn = ([x, y, z]) => {
    const b = y * cx - z * sx, c = y * sx + z * cx, a = x * cy + c * sy;
    return [a * cz - b * sz, a * sz + b * cz, -x * sy + c * cy];
  };
  const big = HEAD; // a little larger than life, so that the face can be read on a phone
  return new Float32Array([...turn([big, 0, 0]), 0, ...turn([0, big, 0]), 0, ...turn([0, 0, big]), 0, clamp(hx, -0.25, 0.25), 0.62 + clamp(hy, -0.12, 0.10), 0.02, 1]);
}

// ---------- arms and hands ----------
const curve = (a, b, c, d, t) => 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
const AROUND = 20, RING = Array.from({ length: AROUND + 1 }, (_, i) => [Math.cos((i / AROUND) * Math.PI * 2), Math.sin((i / AROUND) * Math.PI * 2)]);

/** Grows by whole surfaces, and is emptied for the next frame. */
function pile() {
  const points = [], index = [];
  const point = (p, facing, own, colour, kind) => { points.push(p[0], p[1], p[2], facing[0], facing[1], facing[2], own[0], own[1], own[2], colour[0], colour[1], colour[2], kind); };
  const weave = (start, rows, across) => {
    for (let r = 0; r < rows - 1; r += 1) for (let i = 0; i < across - 1; i += 1) {
      const a = start + r * across + i, b = a + across;
      index.push(a, a + 1, b, a + 1, b + 1, b);
    }
  };
  /** A soft tube through some points, with round ends. `back` is the side of the nail. */
  const tube = (through, widths, colour, { back = null, cuff = null, steps = 5 } = {}) => {
    const start = points.length / PER_POINT, last = through.length - 1, line = [], get = (i) => through[clamp(i, 0, last)], thick = (i) => widths[clamp(i, 0, last)];
    for (let i = 0; i < last; i += 1) for (let s = 0; s < steps; s += 1) {
      const t = s / steps;
      line.push({ p: [0, 1, 2].map((k) => curve(get(i - 1)[k], get(i)[k], get(i + 1)[k], get(i + 2)[k], t)), r: curve(thick(i - 1), thick(i), thick(i + 1), thick(i + 2), t), at: (i + t) / last });
    }
    line.push({ p: through[last], r: widths[last], at: 1 });
    const way = line.map((_, i) => unit(less(line[Math.min(i + 1, line.length - 1)].p, line[Math.max(i - 1, 0)].p)));
    let x = back ? unit(add(back, way[0], -dot(back, way[0]))) : unit(cross(way[0], Math.abs(way[0][1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), rows = 0;
    const tip = line.at(-1);
    const ring = (p, r, z, lean, tint) => { // lean: 1 looks straight along the tube, 0 straight out of it
      const y = cross(z, x), out = Math.sqrt(1 - lean * lean);
      for (const [c, s] of RING) {
        const n = [x[0] * c + y[0] * s, x[1] * c + y[1] * s, x[2] * c + y[2] * s], q = add(p, n, r);
        const own = back ? [s * r / tip.r, dot(less(q, tip.p), way.at(-1)) / tip.r, c] : [0, 0, 0];
        point(q, [n[0] * out + z[0] * lean, n[1] * out + z[1] * lean, n[2] * out + z[2] * lean], own, tint, back ? TIP : PLAIN);
      }
      rows += 1;
    };
    for (const a of [1, 0.84, 0.68, 0.52, 0.36, 0.18]) { const e = a * Math.PI / 2; ring(add(line[0].p, way[0], -Math.sin(e) * line[0].r), Math.cos(e) * line[0].r, way[0], -Math.sin(e), colour); }
    let was = colour;
    line.forEach(({ p, r, at }, i) => {
      x = unit(add(x, way[i], -dot(x, way[i])));
      const tint = cuff && at > cuff ? EDGE : colour, grown = cuff && at > cuff ? r + 0.006 : r;
      if (tint !== was) { ring(p, r, way[i], 0, was); was = tint; }
      const near = line[Math.max(0, i - 1)], next = line[Math.min(line.length - 1, i + 1)];
      ring(p, grown, way[i], clamp((near.r - next.r) / (long(less(next.p, near.p)) || 1), -0.6, 0.6), tint);
    });
    for (const a of [0.18, 0.36, 0.52, 0.68, 0.84, 1]) { const e = a * Math.PI / 2, flat = cuff ? 0.25 : 1; ring(add(tip.p, way.at(-1), Math.sin(e) * tip.r * flat), Math.cos(e) * (tip.r + (cuff ? 0.006 : 0)), way.at(-1), Math.sin(e), was); }
    weave(start, rows, AROUND + 1);
  };
  /** The flat of the hand: from the wrist to the four knuckles, thicker in the middle. */
  const palm = (hand, across, back) => {
    const ACROSS = 24, ROWS = [-0.10, 0, 0.12, 0.28, 0.45, 0.62, 0.78, 0.92, 1.0, 1.05], start = points.length / PER_POINT, k = [hand[5], hand[9], hand[13], hand[17]], grid = [];
    const knuckle = (u) => { const t = clamp(u, 0, 1) * 3, i = Math.min(2, Math.floor(t)), g = (j) => k[clamp(j, 0, 3)]; return [0, 1, 2].map((c) => curve(g(i - 1)[c], g(i)[c], g(i + 1)[c], g(i + 2)[c], t - i)); };
    const power = (v, e) => Math.sign(v) * Math.abs(v) ** e;
    for (const t of ROWS) {
      const end = t > 1 ? 0.55 : t < 0 ? 0.8 : 1, row = [];
      for (let i = 0; i <= ACROSS; i += 1) {
        const a = (i / ACROSS) * Math.PI * 2, u = 0.5 - 0.5 * power(Math.cos(a), 0.75), wrist = add(hand[0], across, (u - 0.5) * 0.115);
        const flare = Math.sin(clamp(t, 0, 1) * Math.PI) * 0.018, side = (u - 0.5) * 2;
        let p = mix(wrist, knuckle(u), t);
        p = add(p, across, side * (0.030 * clamp(t * 1.5, 0, 1) + flare) * end);
        row.push(add(p, back, power(Math.sin(a), 0.85) * (0.050 - 0.012 * t) * end));
      }
      grid.push(row);
    }
    grid.forEach((row, r) => row.forEach((p, i) => {
      const n = cross(less(row[i === ACROSS ? 1 : i + 1], row[i === 0 ? ACROSS - 1 : i - 1]), less(grid[Math.min(r + 1, grid.length - 1)][i], grid[Math.max(r - 1, 0)][i]));
      const out = add(back, back, 0), middle = mix(row[0], row[ACROSS / 2], 0.5), good = dot(n, less(p, middle)) < 0 ? -1 : 1;
      point(p, long(n) > 1e-9 ? unit([n[0] * good, n[1] * good, n[2] * good]) : out, [0, 0, 0], SKIN, PLAIN);
    }));
    const first = grid[4], turns = dot(cross(less(first[1], first[0]), less(grid[5][0], first[0])), less(first[0], first[ACROSS / 2])) > 0, from = index.length;
    weave(start, ROWS.length, ACROSS + 1);
    if (!turns) for (let i = from; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]];
  };
  return { points, index, tube, palm };
}

/** Both arms and hands in this frame. */
export function limbs(f) {
  const all = pile();
  for (const [side, at] of [[-1, 0], [1, 66]]) {
    const shoulder = [side * 0.468, -0.130, -0.045], wanted = inFront([f[at + 3], f[at + 4], clamp(f[at + 5], -0.1, 1.3)]);
    const { elbow, wrist } = bend(shoulder, wanted, [f[at], f[at + 1], clamp(f[at + 2], -0.5, 0.6)]);
    const cuff = mix(elbow, wrist, 0.44);
    all.tube([shoulder, mix(shoulder, elbow, 0.45), mix(shoulder, elbow, 0.82), mix(elbow, wrist, 0.17), cuff], [0.122, 0.112, 0.103, 0.102, 0.097], CLOTH, { cuff: 0.955, steps: 8 });
    all.tube([mix(elbow, wrist, 0.30), mix(elbow, wrist, 0.62), mix(elbow, wrist, 0.90), wrist], [0.080, 0.074, 0.057, 0.054], SKIN);
    const hand = [wrist];
    let sunk = 0;
    for (let i = 0; i < 20; i += 1) { hand.push(add(wrist, [f[at + 6 + i * 3], f[at + 7 + i * 3], f[at + 8 + i * 3]])); sunk = Math.max(sunk, inFront(hand[i + 1])[2] - hand[i + 1][2]); }
    if (sunk > 0) for (let i = 1; i < 21; i += 1) hand[i] = add(hand[i], [0, 0, Math.min(sunk, 0.35)]);
    const across = unit(less(hand[17], hand[5])), up = less(hand[9], hand[0]);
    const back = unit(cross(across, up).map((v) => v * side));
    all.palm(hand, across, back);
    [[5, 0.041], [9, 0.042], [13, 0.040], [17, 0.036]].forEach(([k, w]) => {
      all.tube([mix(hand[0], hand[k], 0.62), hand[k], hand[k + 1], hand[k + 2], hand[k + 3]], [w * 0.9, w * 1.04, w * 0.94, w * 0.86, w * 0.74], SKIN, { back });
    });
    const thumb = unit(less(hand[3], hand[2])), nail = unit(add(across, thumb, -dot(across, thumb))).map((v) => -v);
    all.tube([mix(hand[0], hand[1], 0.35), hand[1], hand[2], hand[3], hand[4]], [0.046, 0.055, 0.050, 0.044, 0.035], SKIN, { back: nail });
    all.tube([mix(hand[1], hand[2], 0.45), mix(hand[5], hand[0], 0.36)], [0.042, 0.036], SKIN); // between thumb and first finger
  }
  return { points: new Float32Array(all.points), index: new Uint16Array(all.index) };
}
