// Draws the person who signs (person.js) with the phone's own 3D graphics, without a 3D library. The eyes, brows, mouth, collar
// and nails are drawn for every dot of the screen, so their edges stay sharp at any size.

import { headPlace, limbs, PER_POINT, still } from './person.js';

export { SIZE } from './person.js';

const VERTEX = `#version 300 es
in vec3 at; in vec3 facing; in vec3 own; in vec4 tint;
uniform mat4 view, light, place; uniform float grow, jaw;
out vec3 normal, spot, mine, colour; out vec4 shade; flat out float kind;
void main(){
  vec3 p=at; kind=tint.a;
  if(kind==1.) p.y-=jaw*.062*smoothstep(-.10,-.26,p.y)*smoothstep(-.05,.12,p.z);
  p=(place*vec4(p,1)).xyz; normal=mat3(place)*facing; p+=normalize(normal)*grow*(kind==4.?.6:1.);
  spot=p; mine=own; colour=tint.rgb; shade=light*vec4(p,1); gl_Position=view*vec4(p,1);
}`;

const FRAGMENT = `#version 300 es
precision highp float; precision highp sampler2DShadow;
in vec3 normal, spot, mine, colour; in vec4 shade; flat in float kind;
uniform sampler2DShadow dark; uniform float grow, mood[8]; uniform vec3 eye; out vec4 pixel;
float ink(float d){ float w=max(fwidth(d),1e-5); return clamp(.5+d/w,0.,1.); } // 1 where d is above 0, with a soft edge one dot wide
vec3 face(vec3 c, vec3 p){
  float up=mood[0], down=mood[1], jaw=mood[4], smile=mood[5]+.22, pucker=mood[6], frown=mood[7], s=p.x<0.?-1.:1., x=abs(p.x);
  c=mix(c,c*vec3(1.10,.86,.82),.55*smoothstep(.085,.0,length((vec2(x,p.y)-vec2(.150,-.075))*vec2(1.,1.25)))); // cheeks
  // eyes
  float shut=clamp((s<0.?mood[3]:mood[2])*1.35-.22,0.,1.); vec2 e=vec2(x-.120,p.y-.030-(x-.120)*.10)/1.10;
  float q=e.x/.061, bow=max(0.,1.-q*q), low=-.023*bow, top=mix(.0345*pow(bow,.62),low+.001,shut);
  float inside=min(min(top-e.y,e.y-low),(1.-abs(q))*.05)-.0006;
  float fold=e.y-.013-.040*pow(max(0.,1.-q*q*.80),.6); c=mix(c,c*.72,.55*smoothstep(.0035,.0008,abs(fold))*smoothstep(1.,.7,abs(q))); // above the eye
  vec2 r=vec2(p.x-s*.117,e.y-.006); float far=length(r);
  vec3 ball=mix(vec3(.95,.93,.91),vec3(.73,.70,.71),smoothstep(-.012,.0,e.y-top+.006));
  ball=mix(ball,mix(vec3(.30,.165,.09),vec3(.13,.07,.045),smoothstep(.016,.031,far)),ink(.0305-far));
  ball=mix(ball,vec3(.02),ink(.0145-far));
  ball=mix(ball,vec3(1.),ink(.0085-length(r-vec2(-.010,.012)))+.5*ink(.004-length(r-vec2(.011,-.011))));
  c=mix(c,ball,ink(inside));
  float lash=.0062+.0022*smoothstep(-.3,1.,q);
  c=mix(c,vec3(.055,.03,.03),smoothstep(.0012,-.0012,abs(e.y-top-.002)-lash*smoothstep(1.10,.80,abs(q)))*step(abs(q),1.10));
  c=mix(c,c*.62,.5*smoothstep(.0030,.0010,abs(e.y-low+.001))*smoothstep(1.,.8,abs(q)));
  // brows
  float b=(x-.052)/.140, lift=up*.075-down*.035, mid=.108+lift+.024*sin(clamp(b,0.,1.)*2.3)-.010*b-down*.040*(1.-b)+frown*.012*(1.-b);
  float thick=.0128*sqrt(clamp(b*7.,0.,1.)*clamp((1.-b)*1.25,0.,1.));
  c=mix(c,vec3(.075,.05,.05),.94*smoothstep(-.0014,.0014,thick-abs(p.y-mid))*step(0.,min(b,1.-b)));
  // mouth
  float wide=.078*(1.-pucker*.45)+smile*.026, m=p.x/wide, a=max(0.,1.-m*m), open=jaw*.074*pow(a,.55)*(1.-.2*pucker), y=p.y+.158-(smile*.034-frown*.040+.006)*m*m;
  float full=1.+pucker*.35, upper=(.0165*a-.004*exp(-m*m*60.)*(1.-pucker))*full, lower=.0195*pow(a,.8)*full, lid=open*.18;
  vec3 lip=mix(c,vec3(.56,.20,.19),.62);
  c=mix(c,lip,ink(min(upper-(y-lid),y+open+lower))*ink(1.-abs(m)));
  float gap=min(lid-y,y+open);
  vec3 in_=mix(vec3(.17,.035,.045),vec3(.62,.24,.24),smoothstep(.45,.9,-y/max(open,.001))*.9);
  in_=mix(in_,vec3(.93,.91,.88),ink(y-lid+min(.014,open*.34))*ink(.80-abs(m)));
  c=mix(c,in_,ink(gap)*step(.012,open)*ink(1.-abs(m)));
  if(open<.03) c=mix(c,vec3(.24,.075,.07),(1.-open/.03)*ink(.0026*(.45+a)-abs(y-lid+open*.5))*ink(1.04-abs(m)));
  return c;
}
void main(){
  if(grow>0.){ pixel=vec4(colour*(kind==4.?.5:.33),1); return; }
  vec3 n=normalize(normal), l=normalize(vec3(-.42,.62,.85)), v=normalize(eye-spot), h=normalize(l+v), c=colour;
  float gloss=.05, tight=24., skin=1.;
  if(kind==1.&&mine.z>.0) c=face(c,mine);
  if(kind==2.){ // the nail, on the back of the last joint
    vec2 t=vec2(mine.x/.70,(mine.y+.12)/.80); float nail=ink(1.-dot(t,t)*(.8+.2*t.y*t.y))*step(.25,mine.z); c=mix(c,vec3(.84,.60,.49),nail*.75); gloss+=nail*.12;
  }
  if(kind==3.){ // the neck shows above a V with a coloured edge
    float x=abs(mine.x), front=smoothstep(-.04,.10,mine.z), v0=mix(.105,-.205,front), g=(x*mix(.35,1.62,front)-(mine.y-v0))/mix(1.06,1.90,front);
    float band=ink(g)*ink(.030-g), line=front*ink(.014-x)*ink(-.20-mine.y)*ink(mine.y+.50);
    c=mix(c,vec3(.80,.11,.38),max(band,line)); 
    for(int i=0;i<3;i++) c=mix(c,vec3(.97,.90,.80),front*ink(.0085-length(vec2(mine.x,mine.y+.275+float(i)*.082))));
    float bare=ink(-g); c=mix(c,vec3(.62,.395,.275),bare); skin=bare; gloss=.02+.03*bare;
  }
  if(kind==4.){ skin=0.; gloss=.085; tight=14.; float along=mine.z*.95+mine.y*.75+mine.x*.42, strand=sin(along*150.)*.6+sin(along*283.+mine.x*20.)*.4; n=normalize(n+vec3(.2,.6,.7)*strand*.07); }
  if(c.b>c.r&&kind==0.) skin=0.;
  vec3 q=shade.xyz*.5+.5; float s=0.;
  for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++) s+=texture(dark,vec3(q.xy+vec2(i,j)*.0021,q.z-.007)); s/=25.;
  float nl=dot(n,l), d=smoothstep(-.18,1.,nl)*mix(.68,1.,s), rim=pow(1.-max(0.,dot(n,v)),3.2);
  vec3 sky=mix(vec3(.47,.43,.50),vec3(.66,.67,.72),n.y*.5+.5)+skin*vec3(.10,.07,.06);
  vec3 warm=skin*vec3(.11,.028,.012)*smoothstep(.55,.0,abs(nl-.08)); // light goes a little way into skin
  vec3 o=c*(sky+vec3(.80,.75,.69)*d*mix(1.,.88,skin))+warm*colour.r+c*rim*.30*(.5+.5*n.y)+vec3(gloss)*pow(max(0.,dot(n,h)),tight)*s;
  pixel=vec4(o,1);
}`;

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const times = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c += 1) for (let r = 0; r < 4; r += 1) for (let k = 0; k < 4; k += 1) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const unit = (a) => { const n = Math.hypot(...a) || 1; return a.map((v) => v / n); };
function look(eye, to) { const z = unit([eye[0] - to[0], eye[1] - to[1], eye[2] - to[2]]), x = unit([z[2], 0, -z[0]]), y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]]; return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]); }
const lens = (t, aspect, near, far) => new Float32Array([1 / (t * aspect), 0, 0, 0, 0, 1 / t, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0]);
const flatLens = (w, h, near, far) => new Float32Array([1 / w, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, -2 / (far - near), 0, 0, 0, -(far + near) / (far - near), 1]);
const UPRIGHT = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);

/** Draws on a canvas. Returns null where 3D isn't available. `draw(frame, turn)`: turn is how far we look from the side. */
export function createSigner(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: true, alpha: true, preserveDrawingBuffer: true });
  if (!gl) return null;
  const make = (kind, source) => { const s = gl.createShader(kind); gl.shaderSource(s, source); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const program = gl.createProgram();
  gl.attachShader(program, make(gl.VERTEX_SHADER, VERTEX)); gl.attachShader(program, make(gl.FRAGMENT_SHADER, FRAGMENT));
  gl.linkProgram(program); gl.useProgram(program);
  const set = Object.fromEntries(['view', 'light', 'place', 'grow', 'jaw', 'eye', 'mood'].map((name) => [name, gl.getUniformLocation(program, name)]));
  const part = (shape) => { // one surface on the graphics chip
    const array = gl.createVertexArray(), points = gl.createBuffer(), index = gl.createBuffer(), own = { size: 0 };
    gl.bindVertexArray(array); gl.bindBuffer(gl.ARRAY_BUFFER, points); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, index);
    [['at', 3, 0], ['facing', 3, 3], ['own', 3, 6], ['tint', 4, 9]].forEach(([name, size, from]) => { const w = gl.getAttribLocation(program, name); gl.enableVertexAttribArray(w); gl.vertexAttribPointer(w, size, gl.FLOAT, false, PER_POINT * 4, from * 4); });
    own.fill = (found, how) => { gl.bindVertexArray(array); gl.bindBuffer(gl.ARRAY_BUFFER, points); gl.bufferData(gl.ARRAY_BUFFER, found.points, how); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, found.index, how); own.size = found.index.length; };
    own.draw = () => { gl.bindVertexArray(array); gl.drawElements(gl.TRIANGLES, own.size, gl.UNSIGNED_SHORT, 0); };
    if (shape) own.fill(shape, gl.STATIC_DRAW);
    return own;
  };
  const fixed = still(), body = fixed.body.map(part), head = fixed.head.map(part), moving = part();
  const shadow = gl.createTexture(), board = gl.createFramebuffer(), SHADOW = 1024;
  gl.bindTexture(gl.TEXTURE_2D, shadow); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SHADOW, SHADOW);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, board); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadow, 0);
  const light = times(flatLens(1.9, 1.9, 0.1, 8), look([-1.6, 2.4, 3.6], [0, -0.3, 0]));
  gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
  let last = 0, slow = 0, share = 1;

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
      moving.fill(limbs(frame), gl.DYNAMIC_DRAW);
      const stands = headPlace(frame), mood = frame.slice(137, 145);
      gl.uniform1fv(set.mood, mood); gl.uniform1f(set.jaw, mood[4]);
      const pass = (grow, side) => {
        gl.uniform1f(set.grow, grow); gl.cullFace(side);
        gl.uniformMatrix4fv(set.place, false, UPRIGHT); for (const one of body) one.draw(); moving.draw();
        gl.uniformMatrix4fv(set.place, false, stands); for (const one of head) one.draw();
      };
      gl.uniformMatrix4fv(set.light, false, light);
      gl.bindTexture(gl.TEXTURE_2D, null); gl.bindFramebuffer(gl.FRAMEBUFFER, board); gl.viewport(0, 0, SHADOW, SHADOW); gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.uniformMatrix4fv(set.view, false, light); pass(0, gl.FRONT);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.bindTexture(gl.TEXTURE_2D, shadow); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const eye = [Math.sin(turn) * 9, 0.1, Math.cos(turn) * 9], tall = Math.max(0.172, 0.172 * h / w);
      gl.uniform3fv(set.eye, eye); gl.uniformMatrix4fv(set.view, false, times(lens(tall, w / h, 4, 14), look(eye, [0, -0.02, 0])));
      pass(0, gl.BACK); pass(0.0085, gl.FRONT);
    },
  };
}
