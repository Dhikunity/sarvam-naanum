// Draws the person who signs (person.js) with the phone's own 3D graphics, without a 3D library: skin and cloth from pictures,
// light from the front and from behind, and soft shadows, so that every finger can be told from the next.

import { loadPerson, pose } from './person.js';

const BONES = 49;
const VERTEX = `#version 300 es
in vec3 at, facing; in vec2 where; in vec4 weights; in uvec4 bones;
uniform mat4 view, light; uniform vec4 rows[${BONES * 3}]; uniform float far;
out vec3 normal, spot; out vec2 uv; out vec4 shade;
void main(){
  vec4 a=vec4(0), b=vec4(0), c=vec4(0);
  for(int i=0;i<4;i++){ int k=int(bones[i])*3; float w=weights[i]; a+=rows[k]*w; b+=rows[k+1]*w; c+=rows[k+2]*w; }
  vec4 p=vec4(at*far,1); spot=vec3(dot(a,p),dot(b,p),dot(c,p)); normal=vec3(dot(a.xyz,facing),dot(b.xyz,facing),dot(c.xyz,facing));
  uv=where; shade=light*vec4(spot+normalize(normal)*.012,1); gl_Position=view*vec4(spot,1);
}`;

const FRAGMENT = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 normal, spot; in vec2 uv; in vec4 shade;
uniform sampler2D paint, shape; uniform sampler2DShadow dark; uniform vec3 eye; uniform float head; out vec4 pixel;
float shine(vec3 n, vec3 l, vec3 v, float rough){ // how much light a rough surface throws back
  vec3 h=normalize(l+v); float a=rough*rough, nh=max(dot(n,h),0.), nl=max(dot(n,l),0.), nv=max(dot(n,v),1e-3), q=nh*nh*(a*a-1.)+1., k=a*.5;
  return a*a/(3.1416*q*q)*(.04+.96*pow(1.-max(dot(h,v),0.),5.))*.25/((nl*(1.-k)+k)*(nv*(1.-k)+k))*nl;
}
void main(){
  vec3 c=pow(texture(paint,uv).rgb,vec3(2.2)), s=texture(shape,uv).rgb;
  // The folds and pores of the picture, laid on the surface
  vec3 n=normalize(normal), px=dFdx(spot), py=dFdy(spot); vec2 ux=dFdx(uv), uy=dFdy(uv);
  vec3 y=cross(py,n), x=cross(n,px), t=y*ux.x+x*uy.x, b=y*ux.y+x*uy.y; float big=inversesqrt(max(max(dot(t,t),dot(b,b)),1e-12));
  vec2 bump=(s.xy*2.-1.)*mix(.9,.8,head); n=normalize(mat3(t*big,-b*big,n)*vec3(bump,sqrt(max(.05,1.-dot(bump,bump)))));
  float skin=clamp(smoothstep(.02,.10,c.r-c.b)*smoothstep(.02,.07,c.r),0.,1.), rough=mix(mix(.82,.52,skin),clamp(s.z*1.02,.30,.95),head);
  vec3 v=normalize(eye-spot), key=normalize(vec3(-.45,.62,.80)), side=normalize(vec3(.85,.15,.55)), behind=normalize(vec3(.55,.55,-.75));
  vec3 q=shade.xyz*.5+.5; float lit=0.;
  for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++) lit+=texture(dark,vec3(q.xy+vec2(i,j)*.0016,q.z-.0035)); lit/=25.;
  float nk=dot(n,key), wrap=mix(0.,.28,skin);
  vec3 soft=vec3(max(0.,(nk+wrap)/(1.+wrap)),max(0.,(nk+wrap*.45)/(1.+wrap*.45)),max(0.,(nk+wrap*.30)/(1.+wrap*.30))); // light goes a little way into skin
  vec3 sky=mix(vec3(.30,.27,.30),vec3(.56,.58,.66),n.y*.5+.5);
  if(head<.5) c*=mix(vec3(1),vec3(.74,.66,.60),skin); // the hands as brown as the face
  c=mix(c,vec3(dot(c,vec3(.3,.6,.1))),.16*skin)*mix(vec3(.92),vec3(1.06,.96,1.02),skin);
  vec3 o=c*(sky+vec3(1.62,1.54,1.46)*soft*mix(.10,1.,lit)+vec3(.34,.36,.44)*max(0.,dot(n,side)));
  o+=vec3(2.2,2.1,2.)*shine(n,key,v,rough)*lit+vec3(1.1,1.2,1.5)*shine(n,behind,v,max(rough,.45))*1.2+(c*.5+.03)*pow(1.-max(dot(n,v),0.),4.)*vec3(.55,.60,.75);
  o=1.-exp(-o*1.22); o=mix(o,o*o*(3.-2.*o),.22); // bright places stay soft
  pixel=vec4(pow(clamp(o,0.,1.),vec3(1./2.2)),1);
}`;

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c += 1) for (let r = 0; r < 4; r += 1) for (let k = 0; k < 4; k += 1) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const unit = (a) => { const n = Math.hypot(...a) || 1; return a.map((v) => v / n); };
function look(eye, to) { const z = unit([eye[0] - to[0], eye[1] - to[1], eye[2] - to[2]]), x = unit([z[2], 0, -z[0]]), y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]; return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]); }
const lens = (t, aspect, near, far) => new Float32Array([1 / (t * aspect), 0, 0, 0, 0, 1 / t, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]);
const flatLens = (w, h, near, far) => new Float32Array([1 / w, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, -2 / (far - near), 0, 0, 0, -(far + near) / (far - near), 1]);

/** The face of one frame: the points and directions of the head, moved by its shapes. */
export function faceOf(part, mood) {
  const at = part.at.slice(), facing = part.facing.slice(), n = part.points;
  part.shapes.forEach(({ big, turn, by }, i) => {
    const k = Math.min(1, Math.max(0, mood[i])), move = (k * big * 32767) / (127 * part.far), lean = k * turn;
    if (k < 0.01) return;
    for (let v = 0; v < n; v += 1) for (let c = 0; c < 3; c += 1) {
      const o = v * 4 + c;
      if (by[v * 6 + c]) at[o] += by[v * 6 + c] * move;
      if (by[v * 6 + 3 + c]) facing[o] = Math.max(-127, Math.min(127, facing[o] + by[v * 6 + 3 + c] * lean));
    }
  });
  return { at, facing };
}

/** Draws on a canvas. Gives null where 3D isn't available. `draw(frame, turn)`: turn is how far we look from the side. */
export async function createSigner(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: true, alpha: true, preserveDrawingBuffer: true });
  if (!gl) return null;
  const person = await loadPerson();
  const make = (kind, source) => { const s = gl.createShader(kind); gl.shaderSource(s, source); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const program = gl.createProgram();
  gl.attachShader(program, make(gl.VERTEX_SHADER, VERTEX)); gl.attachShader(program, make(gl.FRAGMENT_SHADER, FRAGMENT));
  gl.linkProgram(program); gl.useProgram(program);
  const set = Object.fromEntries(['view', 'light', 'rows', 'far', 'eye', 'head', 'paint', 'shape', 'dark'].map((name) => [name, gl.getUniformLocation(program, name)]));
  gl.uniform1i(set.dark, 0); gl.uniform1i(set.paint, 1); gl.uniform1i(set.shape, 2);
  const fine = gl.getExtension('EXT_texture_filter_anisotropic');
  const picture = (image) => {
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, image); gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    if (fine) gl.texParameteri(gl.TEXTURE_2D, fine.TEXTURE_MAX_ANISOTROPY_EXT, 8);
    return texture;
  };
  gl.activeTexture(gl.TEXTURE1);
  const parts = person.parts.map((part) => {
    const array = gl.createVertexArray(), pictures = person.pictures[part.name].map(picture);
    gl.bindVertexArray(array);
    const load = (name, data, size, kind, plain) => {
      const buffer = gl.createBuffer(), w = gl.getAttribLocation(program, name);
      gl.bindBuffer(gl.ARRAY_BUFFER, buffer); gl.bufferData(gl.ARRAY_BUFFER, data, part.shapes.length ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW); gl.enableVertexAttribArray(w);
      if (plain) gl.vertexAttribIPointer(w, size, kind, 0, 0); else gl.vertexAttribPointer(w, size, kind, true, 0, 0);
      return buffer;
    };
    const at = load('at', part.at, 4, gl.SHORT), facing = load('facing', part.facing, 4, gl.BYTE);
    load('where', part.where, 2, gl.UNSIGNED_SHORT); load('weights', part.weights, 4, gl.UNSIGNED_BYTE); load('bones', part.bones, 4, gl.UNSIGNED_BYTE, true);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, part.index, gl.STATIC_DRAW);
    return { ...part, array, pictures, buffers: { at, facing } };
  });
  gl.activeTexture(gl.TEXTURE0);
  const shadow = gl.createTexture(), board = gl.createFramebuffer(), SHADOW = 1024;
  gl.bindTexture(gl.TEXTURE_2D, shadow); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SHADOW, SHADOW);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, board); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0);
  const light = times(flatLens(1.7, 1.7, 0.5, 8), look([-1.7, 2.3, 3.2], [0, -0.2, 0.1]));
  gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
  let last = 0, slow = 0, share = 1, worn = '';

  return {
    draw(frame, turn = 0) {
      // A phone that can't keep up gets fewer dots, because smooth signing matters more than sharp edges
      const now = performance.now(), gap = now - last;
      last = now;
      if (gap < 250) slow = gap > 45 ? slow + 1 : Math.max(0, slow - 1);
      if (slow > 12 && share > 0.5) { share -= 0.25; slow = 0; }
      // At least two dots for every dot on the screen: that is what keeps the edges clean on ordinary screens too
      const ratio = Math.min(3, Math.max(2, globalThis.devicePixelRatio || 1)) * share, w = Math.round(canvas.clientWidth * ratio), h = Math.round(canvas.clientHeight * ratio);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.uniform4fv(set.rows, pose(person, frame).rows);
      const [up, down, blinkL, blinkR, jaw, smile, pucker, frown] = frame.slice(137, 145), mood = [up, down, 0.10 + blinkL, 0.10 + blinkR, jaw * 0.75, 0.42 + smile * 0.58 - frown * 0.42, pucker, frown * 0.8], face = mood.map((v) => v.toFixed(2)).join();
      if (face !== worn) {
        worn = face;
        for (const part of parts) if (part.shapes.length) { const now = faceOf(part, mood); for (const k of ['at', 'facing']) { gl.bindBuffer(gl.ARRAY_BUFFER, part.buffers[k]); gl.bufferSubData(gl.ARRAY_BUFFER, 0, now[k]); } }
      }
      const pass = (coloured) => {
        for (const part of parts) {
          if (coloured) { part.pictures.forEach((texture, i) => { gl.activeTexture(gl.TEXTURE1 + i); gl.bindTexture(gl.TEXTURE_2D, texture); }); gl.uniform1f(set.head, part.name === 'head' ? 1 : 0); }
          gl.uniform1f(set.far, part.far); gl.bindVertexArray(part.array); gl.drawElements(gl.TRIANGLES, part.triangles * 3, gl.UNSIGNED_SHORT, 0);
        }
        gl.activeTexture(gl.TEXTURE0);
      };
      gl.uniformMatrix4fv(set.light, false, light);
      gl.bindTexture(gl.TEXTURE_2D, null); gl.bindFramebuffer(gl.FRAMEBUFFER, board); gl.viewport(0, 0, SHADOW, SHADOW); gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(set.view, false, light); gl.disable(gl.CULL_FACE); pass(false); gl.enable(gl.CULL_FACE);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.bindTexture(gl.TEXTURE_2D, shadow); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const eye = [Math.sin(turn) * 9, 0.1, Math.cos(turn) * 9], tall = Math.max(0.162, 0.162 * h / w);
      gl.uniform3fv(set.eye, eye); gl.uniformMatrix4fv(set.view, false, times(lens(tall, w / h, 4, 14), look(eye, [0, -0.19, 0])));
      pass(true);
    },
  };
}
