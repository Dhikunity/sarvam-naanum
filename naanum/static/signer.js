// The person who signs. Drawn in 3D from simple round shapes, straight from the finger positions of real signers: nothing is
// fitted to a ready-made skeleton, so the fingers are exactly where the signer's were.
// One frame is 145 numbers: right arm (elbow, wrist) and 20 hand points, the same for the left, head (5), face (8).
// Shoulder width is 1, the middle of the shoulders is 0, y is up, z is towards the viewer.

const SKIN = [0.62, 0.39, 0.26], NAIL = [0.80, 0.58, 0.47], HAIR = [0.10, 0.08, 0.10], CLOTH = [0.13, 0.16, 0.40], EDGE = [0.77, 0.09, 0.36];
const WHITE = [0.97, 0.96, 0.94], DARK = [0.09, 0.05, 0.06], LIP = [0.52, 0.22, 0.20], BROW = [0.09, 0.07, 0.08];
const PARENT = [0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19];
const WIDTH = [0.085, 0.068, 0.056, 0.046, 0.040, 0.060, 0.046, 0.041, 0.036, 0.060, 0.047, 0.042, 0.037, 0.057, 0.045, 0.040, 0.035, 0.051, 0.039, 0.035, 0.031];
const UPPER = 0.86, FORE = 0.80;
export const SIZE = 145;

const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const less = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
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
  const chest = 1 - (x / 0.62) ** 2;
  if (y < 0.12 && y > -1.9 && chest > 0) need = 0.10 + 0.22 * Math.sqrt(chest);
  const head = 1 - (x / 0.40) ** 2 - ((y - 0.66) / 0.50) ** 2;
  if (head > 0) need = Math.max(need, 0.12 + 0.40 * Math.sqrt(head));
  return [x, y, Math.max(z, need)];
}

/** Every round shape of one frame: [from, to, width at from, width at to, colour, kind]. */
export function shapes(f) {
  const out = [], rod = (a, b, ra, rb, colour, line = 1) => out.push([a, b, ra, rb, colour, line]);
  // Body. A line of 3 means: only half as deep as it is wide
  rod([0, -0.62, -0.02], [0, -1.9, -0.02], 0.56, 0.47, CLOTH, 3);
  for (const s of [-1, 1]) rod([s * 0.10, 0.045, -0.05], [s * 0.45, -0.10, -0.05], 0.115, 0.150, CLOTH);
  rod([-0.20, -0.44, -0.02], [0.20, -0.44, -0.02], 0.41, 0.41, CLOTH, 3);
  rod([0, 0.0, -0.01], [0, 0.28, 0.0], 0.150, 0.135, SKIN);
  for (const s of [-1, 1]) rod([s * 0.165, 0.12, 0.02], [0, -0.16, 0.205], 0.036, 0.030, EDGE, 0.5);
  rod([0, -0.16, 0.205], [0, -0.46, 0.245], 0.022, 0.022, EDGE, 0.4);
  // Arms and hands
  for (const [side, at] of [[-1, 0], [1, 66]]) {
    const shoulder = [side * 0.50, -0.06, -0.03], wanted = inFront([f[at + 3], f[at + 4], clamp(f[at + 5], -0.1, 1.3)]);
    const { elbow, wrist } = bend(shoulder, wanted, [f[at], f[at + 1], clamp(f[at + 2], -0.5, 0.6)]);
    rod(shoulder, elbow, 0.155, 0.125, CLOTH);
    const cuff = add(elbow, less(wrist, elbow), 0.42);
    rod(elbow, cuff, 0.125, 0.112, CLOTH); rod(add(elbow, less(wrist, elbow), 0.41), add(elbow, less(wrist, elbow), 0.45), 0.118, 0.118, EDGE, 0.6);
    rod(cuff, wrist, 0.092, 0.070, SKIN);
    const hand = [wrist];
    let sunk = 0;
    for (let i = 0; i < 20; i += 1) { hand.push(add(wrist, [f[at + 6 + i * 3], f[at + 7 + i * 3], f[at + 8 + i * 3]])); sunk = Math.max(sunk, inFront(hand[i + 1])[2] - hand[i + 1][2]); }
    if (sunk > 0) for (let i = 1; i < 21; i += 1) hand[i] = add(hand[i], [0, 0, Math.min(sunk, 0.35)]);
    for (let i = 0; i < 20; i += 1) if (i % 4) rod(hand[PARENT[i]], hand[i + 1], WIDTH[PARENT[i]], WIDTH[i + 1], SKIN);
    rod(hand[0], hand[1], 0.075, 0.074, SKIN);
    for (const k of [5, 9, 13, 17]) rod(add(hand[0], less(hand[k], hand[0]), 0.12), hand[k], 0.070, WIDTH[k] + 0.006, SKIN);
    for (const [p, q] of [[5, 9], [9, 13], [13, 17]]) rod(hand[p], hand[q], WIDTH[p], WIDTH[q], SKIN);
    rod(hand[1], add(hand[5], less(hand[0], hand[5]), 0.35), 0.066, 0.058, SKIN); // between thumb and first finger
    for (const k of [4, 8, 12, 16, 20]) { // nails show which way a finger faces
      const way = unit(less(hand[k], hand[k - 1])), across = unit(less(hand[17], hand[5])), up = [hand[9][0] - hand[0][0], hand[9][1] - hand[0][1], hand[9][2] - hand[0][2]];
      const back = unit([(across[1] * up[2] - across[2] * up[1]) * side, (across[2] * up[0] - across[0] * up[2]) * side, (across[0] * up[1] - across[1] * up[0]) * side]);
      if (k !== 4) rod(add(add(hand[k], back, WIDTH[k] * 0.62), way, -0.012), add(add(hand[k], back, WIDTH[k] * 0.50), way, 0.018), WIDTH[k] * 0.55, WIDTH[k] * 0.52, NAIL, 0);
    }
  }
  // Head: everything is placed on an upright head, then turned
  const [hx, hy, yaw, pitch, roll] = f.slice(132, 137), [up, down, blinkL, blinkR, jaw, smile, pucker, frown] = f.slice(137, 145);
  const middle = [clamp(hx, -0.25, 0.25), 0.64 + clamp(hy, -0.12, 0.10), 0.02], cy = Math.cos(yaw), sy = Math.sin(yaw), cx = Math.cos(pitch), sx = Math.sin(pitch), cz = Math.cos(roll), sz = Math.sin(roll);
  const turn = ([x, y, z]) => {
    let a = [x, y * cx - z * sx, y * sx + z * cx];
    a = [a[0] * cy + a[2] * sy, a[1], -a[0] * sy + a[2] * cy];
    return add(middle, [a[0] * cz - a[1] * sz, a[0] * sz + a[1] * cz, a[2]]);
  };
  const on = (a, b, ra, rb, colour, line = 0) => rod(turn(a), turn(b), ra, rb, colour, line);
  on([0, 0.09, -0.02], [0, -0.14 - jaw * 0.05, 0.03], 0.345, 0.268, SKIN, 1);
  on([-0.08, 0.16, -0.09], [0.08, 0.16, -0.09], 0.350, 0.350, HAIR, 1); on([0, 0.02, -0.16], [0, -0.16, -0.15], 0.33, 0.26, HAIR, 1);
  on([-0.20, 0.315, 0.10], [0.16, 0.375, 0.08], 0.105, 0.135, HAIR, 1);
  for (const s of [-1, 1]) {
    on([s * 0.340, 0.0, -0.02], [s * 0.340, -0.06, -0.01], 0.055, 0.045, SKIN, 1);
    const shut = clamp((s < 0 ? blinkR : blinkL) * 1.4 - 0.25, 0, 1);
    if (shut > 0.75) on([s * 0.085, 0.022, 0.312], [s * 0.175, 0.022, 0.285], 0.013, 0.013, DARK);
    else {
      const tall = 0.020 * (1 - shut);
      on([s * 0.130, 0.035 - tall, 0.262], [s * 0.130, 0.035 + tall, 0.262], 0.062, 0.062, WHITE);
      on([s * 0.126, 0.035 - tall * 0.5, 0.285], [s * 0.126, 0.035 + tall * 0.5, 0.285], 0.046, 0.046, DARK);
      on([s * 0.126 + 0.014, 0.058, 0.326], [s * 0.126 + 0.014, 0.059, 0.326], 0.010, 0.010, WHITE);
    }
    const lift = up * 0.10 - down * 0.05;
    on([s * 0.070, 0.150 + lift - down * 0.045, 0.308], [s * 0.190, 0.142 + lift, 0.272], 0.017, 0.012, BROW);
  }
  on([0, 0.0, 0.318], [0, -0.055, 0.345], 0.022, 0.036, SKIN);
  const wide = 0.090 * (1 - pucker * 0.55) + smile * 0.030, corner = -0.150 + smile * 0.030 - frown * 0.045, low = -0.176 - jaw * 0.11;
  if (jaw > 0.08) on([0, -0.178 - jaw * 0.02, 0.268], [0, low, 0.262], 0.050 * (1 - pucker * 0.4), 0.045 * (1 - pucker * 0.4), DARK);
  for (const s of [-1, 1]) { on([0, -0.172, 0.300], [s * wide, corner, 0.268], 0.015 + pucker * 0.012, 0.010, LIP); if (jaw > 0.08) on([0, low - 0.032, 0.286], [s * wide, corner, 0.268], 0.015, 0.010, LIP); }
  return out;
}

// ---------- drawing ----------
const VERTEX = `#version 300 es
in vec3 at; in vec4 from; in vec4 to; in vec4 tint;
uniform mat4 view; uniform mat4 light; uniform float grow;
out vec3 normal; out vec3 place; out vec3 colour; out vec4 shade; flat out float line;
void main(){
  vec3 way=to.xyz-from.xyz; float l=length(way); vec3 z=l>1e-5?way/l:vec3(0,1,0);
  vec3 x=normalize(abs(z.y)<.95?cross(z,vec3(0,1,0)):cross(z,vec3(1,0,0))); vec3 y=cross(z,x);
  float tilt=l>1e-5?clamp((from.w-to.w)/l,-.99,.99):0.; float s=at.z; // the round ends meet the cone smoothly
  float edge=tilt; bool far=s>0.; float up=far?mix(edge,1.,s):mix(-1.,edge,s+1.); if(at.z==0.) up=edge;
  float round=sqrt(max(0.,1.-up*up)); vec2 c=normalize(at.xy+vec2(1e-9)); 
  vec3 n=(x*c.x+y*c.y)*round+z*up; if(abs(at.z)>=1.) n=z*sign(at.z);
  far=at.z>0.||(at.z==0.&&length(at.xy)>1.5);
  bool wide=tint.a>2.; float r=(far?to.w:from.w)+grow*min(1.,tint.a); vec3 p=(far?to.xyz:from.xyz)+n*r; if(wide){ p.z*=.48; n=normalize(n*vec3(1,1,2.1)); }
  normal=n; place=p; colour=tint.rgb; line=tint.a; shade=light*vec4(p,1); gl_Position=view*vec4(p,1);
  if(grow>0.&&tint.a==0.) gl_Position=vec4(2,2,2,1);
}`;
const FRAGMENT = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 normal; in vec3 place; in vec3 colour; in vec4 shade; flat in float line;
uniform sampler2DShadow dark; uniform float grow; uniform vec3 eye; out vec4 pixel;
void main(){
  if(grow>0.){ pixel=vec4(colour*.36,1); return; }
  vec3 n=normalize(normal), l=normalize(vec3(-.45,.75,.85)), v=normalize(eye-place);
  vec3 q=shade.xyz*.5+.5; float s=0.; for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++) s+=texture(dark,vec3(q.xy+vec2(i,j)/900.,q.z-.004)); s/=9.;
  float d=max(0.,dot(n,l))*mix(.45,1.,s), rim=pow(1.-max(0.,dot(n,v)),3.);
  vec3 c=colour*(mix(vec3(.50,.47,.55),vec3(.66,.66,.70),n.y*.5+.5)+vec3(.78,.74,.68)*d)+colour*rim*.25+vec3(.06)*pow(max(0.,dot(n,normalize(l+v))),30.)*s;
  pixel=vec4(pow(c,vec3(.92)),1);
}`;

function ball(rings = 7, around = 16) { // two half balls and the cone between them; at.xy longer than 1.5 marks the far edge
  const at = [], index = [];
  const row = (z, wide) => { for (let i = 0; i < around; i += 1) { const a = (i / around) * Math.PI * 2; at.push(Math.cos(a) * wide, Math.sin(a) * wide, z); } };
  for (let r = 0; r <= rings; r += 1) row(-Math.cos((r / rings) * Math.PI / 2), 1);
  for (let r = 0; r <= rings; r += 1) row(Math.sin((r / rings) * Math.PI / 2), r === 0 ? 2 : 1);
  for (let i = 0; i < around; i += 1) { at[rings * around * 3 + i * 3 + 2] = 0; }
  for (let r = 0; r < rings * 2 + 1; r += 1) for (let i = 0; i < around; i += 1) { const a = r * around + i, b = r * around + ((i + 1) % around); index.push(a, b, a + around, b, b + around, a + around); }
  return { at: new Float32Array(at), index: new Uint16Array(index) };
}

const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c += 1) for (let r = 0; r < 4; r += 1) for (let k = 0; k < 4; k += 1) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
function look(eye, to) { const z = unit(less(eye, to)), x = unit([z[2], 0, -z[0]]), y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]; return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]); }
const lens = (t, aspect, near, far) => new Float32Array([1 / (t * aspect), 0, 0, 0, 0, 1 / t, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]);
const flatLens = (w, h, near, far) => new Float32Array([1 / w, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, -2 / (far - near), 0, 0, 0, -(far + near) / (far - near), 1]);

/** Draws on a canvas. Returns null where 3D isn't available. `draw(frame, turn)`: turn is how far we look from the side. */
export function createSigner(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: true, alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
  if (!gl) return null;
  const make = (kind, source) => { const s = gl.createShader(kind); gl.shaderSource(s, source); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const program = gl.createProgram();
  gl.attachShader(program, make(gl.VERTEX_SHADER, VERTEX)); gl.attachShader(program, make(gl.FRAGMENT_SHADER, FRAGMENT));
  gl.linkProgram(program); gl.useProgram(program);
  const mesh = ball(), where = (name) => gl.getAttribLocation(program, name), set = (name) => gl.getUniformLocation(program, name);
  gl.bindVertexArray(gl.createVertexArray());
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, mesh.at, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(where('at')); gl.vertexAttribPointer(where('at'), 3, gl.FLOAT, false, 0, 0);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.index, gl.STATIC_DRAW);
  const each = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, each);
  ['from', 'to', 'tint'].forEach((name, i) => { gl.enableVertexAttribArray(where(name)); gl.vertexAttribPointer(where(name), 4, gl.FLOAT, false, 48, i * 16); gl.vertexAttribDivisor(where(name), 1); });
  const shadow = gl.createTexture(), board = gl.createFramebuffer(), SHADOW = 1024;
  gl.bindTexture(gl.TEXTURE_2D, shadow); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SHADOW, SHADOW);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, board); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0);
  const light = times(flatLens(1.9, 1.9, 0.1, 8), look([-1.8, 2.7, 3.4], [0, -0.3, 0]));
  gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);

  return {
    draw(frame, turn = 0) {
      const ratio = Math.min(2, globalThis.devicePixelRatio || 1), w = Math.round(canvas.clientWidth * ratio), h = Math.round(canvas.clientHeight * ratio);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      const all = shapes(frame), data = new Float32Array(all.length * 12);
      all.forEach(([a, b, ra, rb, colour, line], i) => data.set([...a, ra, ...b, rb, ...colour, line], i * 12));
      gl.bindBuffer(gl.ARRAY_BUFFER, each); gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
      const pass = (grow, side) => { gl.uniform1f(set('grow'), grow); gl.cullFace(side); gl.drawElementsInstanced(gl.TRIANGLES, mesh.index.length, gl.UNSIGNED_SHORT, 0, all.length); };
      gl.uniformMatrix4fv(set('light'), false, light);
      gl.bindTexture(gl.TEXTURE_2D, null); gl.bindFramebuffer(gl.FRAMEBUFFER, board); gl.viewport(0, 0, SHADOW, SHADOW); gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(set('view'), false, light); pass(0, gl.FRONT);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.bindTexture(gl.TEXTURE_2D, shadow); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const eye = [Math.sin(turn) * 9, 0.1, Math.cos(turn) * 9], tall = Math.max(0.172, 0.172 * h / w);
      gl.uniform3fv(set('eye'), eye); gl.uniformMatrix4fv(set('view'), false, times(lens(tall, w / h, 4, 14), look(eye, [0, -0.02, 0])));
      pass(0, gl.BACK); pass(0.013, gl.FRONT);
    },
  };
}
