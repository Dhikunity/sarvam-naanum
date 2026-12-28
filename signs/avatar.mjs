// Makes the person who signs from one of Microsoft's Rocketbox characters (MIT licence), small enough for a phone.
// Usage: node signs/avatar.mjs Male_Adult_17.mid.glb meshopt_decoder.mjs naanum/static [folder for the pictures]
// The character: https://ch-bas.github.io/rocketbox-threejs/Male_Adult_17.mid.glb, the reader: npm meshoptimizer 1.3.0.
// It keeps what is above the hips, the bones we move and eight shapes of the face. Afterwards: signs/avatar_pictures.py.

import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [file, reader, out, pictures] = process.argv.slice(2);
const { MeshoptDecoder } = await import(pathToFileURL(path.resolve(reader)));
await MeshoptDecoder.ready;

// ---------- reading the file ----------
const bytes = fs.readFileSync(file), head = bytes.readUInt32LE(12), g = JSON.parse(bytes.subarray(20, 20 + head)), bin = bytes.subarray(28 + head);
const views = g.bufferViews.map((v) => {
  const packed = v.extensions?.EXT_meshopt_compression;
  if (!packed) return { data: bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength), stride: v.byteStride };
  const data = new Uint8Array(packed.count * packed.byteStride);
  MeshoptDecoder.decodeGltfBuffer(data, packed.count, packed.byteStride, bin.subarray(packed.byteOffset ?? 0, (packed.byteOffset ?? 0) + packed.byteLength), packed.mode, packed.filter);
  return { data, stride: packed.byteStride };
});
const KIND = { 5120: ['getInt8', 1, 127], 5121: ['getUint8', 1, 255], 5122: ['getInt16', 2, 32767], 5123: ['getUint16', 2, 65535], 5125: ['getUint32', 4, 1], 5126: ['getFloat32', 4, 1] };
const WIDE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
function read(i) {
  const a = g.accessors[i], n = WIDE[a.type], [get, size, most] = KIND[a.componentType], rows = [];
  if (a.bufferView === undefined) { for (let r = 0; r < a.count; r += 1) rows.push(new Array(n).fill(0)); } else {
    const { data, stride } = views[a.bufferView], see = new DataView(data.buffer, data.byteOffset, data.byteLength);
    for (let r = 0; r < a.count; r += 1) rows.push(Array.from({ length: n }, (_, c) => { const v = see[get]((a.byteOffset ?? 0) + r * (stride || n * size) + c * size, true); return a.normalized ? Math.max(-1, v / most) : v; }));
  }
  if (a.sparse) {
    const { count, indices, values } = a.sparse, [iget, isize] = KIND[indices.componentType], iv = views[indices.bufferView], vv = views[values.bufferView];
    const is = new DataView(iv.data.buffer, iv.data.byteOffset, iv.data.byteLength), vs = new DataView(vv.data.buffer, vv.data.byteOffset, vv.data.byteLength);
    for (let k = 0; k < count; k += 1) rows[is[iget]((indices.byteOffset ?? 0) + k * isize, true)] = Array.from({ length: n }, (_, c) => { const v = vs[get]((values.byteOffset ?? 0) + (k * n + c) * size, true); return a.normalized ? Math.max(-1, v / most) : v; });
  }
  return rows;
}

// ---------- how it stands ----------
const mul = (a, b) => { const o = new Array(16).fill(0); for (let c = 0; c < 4; c += 1) for (let r = 0; r < 4; r += 1) for (let k = 0; k < 4; k += 1) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const table = ({ translation: t = [0, 0, 0], rotation: [x, y, z, w] = [0, 0, 0, 1], scale: s = [1, 1, 1] }) => [(1 - 2 * (y * y + z * z)) * s[0], 2 * (x * y + z * w) * s[0], 2 * (x * z - y * w) * s[0], 0, 2 * (x * y - z * w) * s[1], (1 - 2 * (x * x + z * z)) * s[1], 2 * (y * z + x * w) * s[1], 0, 2 * (x * z + y * w) * s[2], 2 * (y * z - x * w) * s[2], (1 - 2 * (x * x + y * y)) * s[2], 0, ...t, 1];
const parent = new Array(g.nodes.length).fill(-1);
g.nodes.forEach((node, i) => node.children?.forEach((c) => { parent[c] = i; }));
const whole = g.nodes.map(() => null), place = (i) => (whole[i] ??= parent[i] < 0 ? table(g.nodes[i]) : mul(place(parent[i]), table(g.nodes[i])));
g.nodes.forEach((_, i) => place(i));
const node = (name) => g.nodes.findIndex((x) => x.name === name), at = (name) => whole[node(name)].slice(12, 15), along = (name) => whole[node(name)].slice(0, 3);

// Our own measure (see signs.js for a frame): the nose is 0.58 above the middle of the shoulders, as in the recordings.
const right = at('Bip01 R UpperArm'), left = at('Bip01 L UpperArm'), unit = 0.36;
const middle = [(left[0] + right[0]) / 2, (left[1] + right[1]) / 2 + 0.06 * unit, (left[2] + right[2]) / 2 + 0.045 * unit];
const ours = (p) => p.map((v, i) => (v - middle[i]) / unit);

// ---------- which bones move ----------
const FINGERS = [0, 1, 2, 3, 4].flatMap((f) => ['', '1', '2'].map((j) => `Finger${f}${j}`));
const bones = [{ name: 'Body', from: 'Bip01 Spine2' }, { name: 'Neck', from: 'Bip01 Neck' }, { name: 'Head', from: 'Bip01 Head' }];
for (const s of ['R', 'L']) for (const b of ['Clavicle', 'UpperArm', 'Forearm', 'Hand', ...FINGERS]) bones.push({ name: `${s} ${b}`, from: `Bip01 ${s} ${b}` });
const number = new Map(bones.map(({ from }, i) => [node(from), i]));
const moved = (i) => { for (let n = i; n >= 0; n = parent[n]) if (number.has(n)) return number.get(n); return 0; };

// ---------- the surface ----------
const SHAPES = { up: ['AK_03_BrowInnerUp', 'AK_04_BrowOuterUpLeft', 'AK_05_BrowOuterUpRight'], down: ['AK_01_BrowDownLeft', 'AK_02_BrowDownRight'], blinkL: ['AK_09_EyeBlinkLeft'], blinkR: ['AK_10_EyeBlinkRight'], jaw: ['AK_25_JawOpen'], smile: ['AK_44_MouthSmileLeft', 'AK_45_MouthSmileRight'], pucker: ['AK_38_MouthPucker'], frown: ['AK_30_MouthFrownLeft', 'AK_31_MouthFrownRight'] };
const LOWEST = -1.7; // everything below is outside the picture
const parts = g.nodes.filter((x) => x.mesh !== undefined).map((x) => {
  const skin = g.skins[x.skin], undo = read(skin.inverseBindMatrices), pull = skin.joints.map((j, i) => mul(whole[j], undo[i])), [mesh] = g.meshes[x.mesh].primitives, names = g.meshes[x.mesh].extras?.targetNames ?? [];
  const spots = read(mesh.attributes.POSITION), ways = read(mesh.attributes.NORMAL), where = read(mesh.attributes.TEXCOORD_0), joints = read(mesh.attributes.JOINTS_0), weights = read(mesh.attributes.WEIGHTS_0), index = read(mesh.indices).flat();
  const mixed = joints.map((js, v) => { const o = new Array(16).fill(0); js.forEach((j, k) => { if (weights[v][k]) for (let i = 0; i < 16; i += 1) o[i] += pull[j][i] * weights[v][k]; }); return o; });
  const put = (m, [a, b, c], w) => [0, 1, 2].map((r) => m[r] * a + m[4 + r] * b + m[8 + r] * c + m[12 + r] * w);
  const points = spots.map((p, v) => ours(put(mixed[v], p, 1))), facing = ways.map((p, v) => { const n = put(mixed[v], p, 0), l = Math.hypot(...n) || 1; return n.map((q) => q / l); });
  const held = joints.map((js, v) => { const sum = new Map(); js.forEach((j, k) => { if (weights[v][k]) { const b = moved(skin.joints[j]); sum.set(b, (sum.get(b) ?? 0) + weights[v][k]); } }); return sum; });
  const shapes = !mesh.targets ? [] : Object.values(SHAPES).map((from) => {
    const o = spots.map(() => [0, 0, 0, 0, 0, 0]);
    for (const name of from) { const t = mesh.targets[names.indexOf(name)], dp = read(t.POSITION), dn = read(t.NORMAL); o.forEach((row, v) => { const a = put(mixed[v], dp[v], 0), b = put(mixed[v], dn[v], 0); for (let c = 0; c < 3; c += 1) { row[c] += a[c] / unit; row[3 + c] += b[c] / (Math.hypot(...put(mixed[v], ways[v], 0)) || 1); } }); }
    return o;
  });
  const keep = [];
  for (let i = 0; i < index.length; i += 3) if (index.slice(i, i + 3).some((v) => points[v][1] > LOWEST)) keep.push(...index.slice(i, i + 3));
  const used = [...new Set(keep)], now = new Map(used.map((v, i) => [v, i]));
  return { name: g.materials[mesh.material].name.replace(/^.*_/, ''), index: keep.map((v) => now.get(v)), points: used.map((v) => points[v]), facing: used.map((v) => facing[v]), where: used.map((v) => where[v]), held: used.map((v) => held[v]), shapes: shapes.map((s) => used.map((v) => s[v])) };
});

// The arm turns around itself bit by bit, from the elbow to the wrist and from the shoulder to the elbow. Without this a turned hand would wring the sleeve.
const joints = bones.map(({ from }) => ours(at(from)));
for (const s of ['R', 'L']) for (const [b, next] of [['UpperArm', 'Forearm'], ['Forearm', 'Hand']]) {
  const i = bones.findIndex(({ name }) => name === `${s} ${b}`), j = bones.findIndex(({ name }) => name === `${s} ${next}`), a = joints[i], z = joints[j], way = z.map((v, k) => v - a[k]), long = way.reduce((n, v) => n + v * v, 0);
  const half = bones.push({ name: `${s} ${b} half`, from: `Bip01 ${s} ${b}` }) - 1, full = bones.push({ name: `${s} ${b} full`, from: `Bip01 ${s} ${b}` }) - 1;
  joints.push(a, a);
  for (const part of parts) part.points.forEach((p, v) => {
    const w = part.held[v].get(i);
    if (!w) return;
    const t = 2 * Math.min(1, Math.max(0, way.reduce((n, d, k) => n + d * (p[k] - a[k]), 0) / long));
    part.held[v].delete(i);
    for (const [bone, share] of t < 1 ? [[i, 1 - t], [half, t]] : [[half, 2 - t], [full, t - 1]]) if (share) part.held[v].set(bone, w * share);
  });
}

// How far forward the body and the face come at every place, so that hands stay in front of them
const REACH = { low: [-0.96, -1.8], high: [0.96, 1.2], n: [49, 76] }, depth = new Float32Array(REACH.n[0] * REACH.n[1]).fill(-2);
for (const part of parts) for (let i = 0; i < part.index.length; i += 3) {
  const three = part.index.slice(i, i + 3), arm = three.some((v) => [...part.held[v]].some(([b, w]) => w > 0.35 && /UpperArm|Forearm|Hand|Finger/.test(bones[b].name)));
  if (arm) continue;
  const [a, b, c] = three.map((v) => part.points[v]), area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]);
  if (area <= 1e-9) continue;
  const step = [0, 1].map((k) => (REACH.high[k] - REACH.low[k]) / (REACH.n[k] - 1)), cell = (v, k) => (v - REACH.low[k]) / step[k];
  for (let y = Math.max(0, Math.ceil(cell(Math.min(a[1], b[1], c[1]), 1))); y <= Math.min(REACH.n[1] - 1, cell(Math.max(a[1], b[1], c[1]), 1)); y += 1) for (let x = Math.max(0, Math.ceil(cell(Math.min(a[0], b[0], c[0]), 0))); x <= Math.min(REACH.n[0] - 1, cell(Math.max(a[0], b[0], c[0]), 0)); x += 1) {
    const px = REACH.low[0] + x * step[0], py = REACH.low[1] + y * step[1], u = ((px - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (py - a[1])) / area, w = ((b[0] - a[0]) * (py - a[1]) - (px - a[0]) * (b[1] - a[1])) / area;
    if (u < 0 || w < 0 || u + w > 1) continue;
    const z = a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2]), o = y * REACH.n[0] + x;
    depth[o] = Math.max(depth[o], z);
  }
}

// ---------- writing ----------
const pieces = [], index = { bones: bones.map(({ name, from }, i) => ({ name, at: joints[i].map((v) => +v.toFixed(4)), way: along(from).map((v) => +v.toFixed(4)) })), reach: { ...REACH }, parts: [] };
let size = 0;
const add = (array) => { const from = size; pieces.push(Buffer.from(array.buffer, array.byteOffset, array.byteLength)); size += array.byteLength; const rest = (4 - (size % 4)) % 4; pieces.push(Buffer.alloc(rest)); size += rest; return from; };
const FAR = 2.5, round = (v, most) => Math.max(-most, Math.min(most, Math.round(v * most)));
for (const p of parts) {
  const n = p.points.length, one = { name: p.name, points: n, triangles: p.index.length / 3, far: FAR };
  one.at = add(Int16Array.from(p.points.flatMap((v) => [...v.map((c) => round(c / FAR, 32767)), 0])));
  one.facing = add(Int8Array.from(p.facing.flatMap((v) => [...v.map((c) => round(c, 127)), 0])));
  one.where = add(Uint16Array.from(p.where.flatMap((v) => v.map((c) => Math.round(Math.min(1, Math.max(0, c)) * 65535)))));
  const most = p.held.map((h) => { const top = [...h].sort((a, b) => b[1] - a[1]).slice(0, 4), sum = top.reduce((s, [, w]) => s + w, 0); while (top.length < 4) top.push([0, 0]); const w = top.map((t) => Math.round((t[1] / sum) * 255)); w[0] += 255 - w.reduce((s, v) => s + v, 0); return { bones: top.map((t) => t[0]), w }; });
  one.bones = add(Uint8Array.from(most.flatMap((m) => m.bones))); one.weights = add(Uint8Array.from(most.flatMap((m) => m.w)));
  one.index = add(Uint16Array.from(p.index));
  one.shapes = p.shapes.map((s) => { const big = Math.max(...s.map((r) => Math.max(...r.slice(0, 3).map(Math.abs)))), turn = Math.max(...s.map((r) => Math.max(...r.slice(3).map(Math.abs)))); return { big: +big.toFixed(5), turn: +turn.toFixed(5), at: add(Int8Array.from(s.flatMap((r) => r.map((v, c) => round(v / (c < 3 ? big : turn), 127))))) }; });
  index.parts.push(one);
}
index.reach.at = add(Int16Array.from(depth, (v) => Math.round(v * 1000)));
index.copyright = g.asset.copyright;
fs.writeFileSync(path.join(out, 'person.bin'), Buffer.concat(pieces));
fs.writeFileSync(path.join(out, 'person.json'), JSON.stringify(index));
if (pictures) g.images.forEach(({ name, bufferView }) => fs.writeFileSync(path.join(pictures, `${name.replace(/^m\d+_/, '')}.webp`), views[bufferView].data));
console.log(`${index.bones.length} bones, ${parts.map((p) => `${p.name} ${p.points.length} points ${p.index.length / 3} triangles`).join(', ')}, ${(size / 1000).toFixed(0)} kB, one measure is ${unit.toFixed(3)} m`);
if (process.env.LOOK) { const by = (n) => joints[bones.findIndex((b) => b.name === n)].map((v) => v.toFixed(3)).join(' '); for (const n of ['Neck', 'Head', 'R Clavicle', 'R UpperArm', 'R Forearm', 'R Hand', 'R Finger1', 'R Finger4', 'R Finger0', 'L UpperArm']) console.log(n, by(n)); console.log('nose', ours(at('Bip01 MNose')), 'eye', ours(at('Bip01 LEye')), 'top', Math.max(...parts.flatMap((p) => p.points.map((v) => v[1])))); for (let y = 0; y < REACH.n[1]; y += 6) console.log((REACH.low[1] + y * (REACH.high[1] - REACH.low[1]) / (REACH.n[1] - 1)).toFixed(2), [4, 8, 12, 14, 16, 18, 20, 24, 28].map((x) => depth[y * REACH.n[0] + x].toFixed(2)).join(' ')); }
