// Everything that moves. The pages are complete without it: if GSAP doesn't load, or the person has asked their
// device for less motion, nothing here runs and every word is still in its place.

import { kolam, pathOf } from './kolam.js';
import { NAMES } from './names.js';

const calm = matchMedia('(prefers-reduced-motion: reduce)');
const { gsap } = window;
const moving = () => Boolean(gsap) && !calm.matches;
const SVG = 'http://www.w3.org/2000/svg';

function draw(tag, attributes, parent) {
  const made = document.createElementNS(SVG, tag);
  Object.entries(attributes).forEach(([name, value]) => made.setAttribute(name, value));
  parent.append(made);
  return made;
}

// ---------- arriving on a screen

let arriving = null;
/** The parts of a screen come in one after another. The help screen is simply there, at once. */
export function arrive(section) {
  arriving?.progress(1).kill();
  arriving = null;
  document.querySelectorAll('.petals').forEach((sky) => { gsap.killTweensOf(sky.children); sky.remove(); }); // nothing may fall over the help screen
  if (section.dataset.screen === 'help') naming?.progress(1); // the logo finishes its turn, and waits
  if (!moving() || section.dataset.screen === 'help') return;
  const parts = [...section.children].filter((part) => !part.hidden && !part.matches('.stage, .bridge'));
  arriving = gsap.timeline();
  arriving.from(parts, { y: 26, opacity: 0, duration: 0.55, ease: 'power3.out', stagger: 0.07, clearProps: 'transform,opacity' });
  const chips = section.querySelectorAll('.voices .chip');
  if (chips.length) {
    arriving.from(chips, {
      x: (i) => (i % 2 ? 60 : -60), scale: 0.8, opacity: 0, duration: 0.6, ease: 'back.out(1.6)', stagger: 0.08, clearProps: 'transform,opacity',
    }, 0.7);
  }
}

// ---------- the logo

let naming = null;
/** The logo turns from one language to the next. It waits on the help screen, and while someone points at it or has tabbed to it. */
function turnLogo(logo) {
  if (!moving()) return;
  const words = NAMES.map(([language, word]) => Object.assign(document.createElement('span'), { lang: language, textContent: word }));
  logo.classList.add('turning');
  logo.replaceChildren(...words); // all in one place, so the logo is always as wide as its widest word
  gsap.set(words.slice(1), { autoAlpha: 0 });
  let at = 0;
  const waiting = () => !moving() || document.querySelector('[data-screen="help"]:not([hidden])')
    || logo.matches(':focus-visible') || (matchMedia('(hover: hover)').matches && logo.matches(':hover'));
  const later = () => gsap.delayedCall(at ? 1.5 : 2.4, next);
  function next() {
    if (waiting()) return later();
    const before = words[at], after = words[at = (at + 1) % words.length];
    naming = gsap.timeline({ onComplete() { naming = null; later(); } })
      .to(before, { yPercent: -70, rotationX: 80, autoAlpha: 0, duration: 0.35, ease: 'power2.in' })
      .fromTo(after, { yPercent: 70, rotationX: -80, autoAlpha: 0 }, { yPercent: 0, rotationX: 0, autoAlpha: 1, duration: 0.6, ease: 'back.out(1.8)' }, 0.22);
  }
  later();
}
turnLogo(document.querySelector('.brand'));

// ---------- the kolam around the button

/** Draws itself, then moves with the person's voice, and travels from dot to dot while someone is being looked for. */
export function createKolam(svg, holder) {
  const inner = { dots: 11, radius: 112, swing: 17 }, outer = { dots: 17, radius: 158, swing: 22 };
  const sun = draw('circle', { class: 'kolam-sun', r: 186 }, svg);
  const lines = [outer, inner].map((shape, i) => draw('path', { class: i ? 'kolam-line inner' : 'kolam-line', d: pathOf(kolam(shape).line), pathLength: 1 }, svg));
  const dots = [outer, inner].flatMap((shape) => kolam(shape).dots.map(([cx, cy]) => draw('circle', { class: 'kolam-dot', cx, cy, r: 4.5 }, svg)));
  const spark = draw('circle', { class: 'kolam-spark', r: 7, opacity: 0 }, svg);
  let looking = null, listening = null;

  function begin() {
    if (!moving()) return;
    gsap.killTweensOf([sun, ...lines, ...dots]);
    gsap.timeline()
      .fromTo(sun, { scale: 0.2, opacity: 0, transformOrigin: '50% 50%' }, { scale: 1, opacity: 1, duration: 1.3, ease: 'power2.out' })
      .fromTo(dots, { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.4, ease: 'back.out(3)', stagger: { each: 0.025, from: 'random' } }, 0.25)
      .fromTo(lines, { strokeDasharray: 1, strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 2.4, ease: 'power1.inOut', stagger: 0.25, clearProps: 'strokeDasharray,strokeDashoffset' }, 0.6);
  }

  /** A light goes round the line, and each dot lifts as it passes: person after person. */
  function look(on) {
    if (Boolean(looking) === on || !moving()) return;
    if (!on) {
      looking.kill(); looking = null;
      gsap.to(spark, { opacity: 0, duration: 0.3 });
      gsap.to(dots, { scale: 1, duration: 0.3 });
      return;
    }
    const length = lines[0].getTotalLength(), place = { at: 0 };
    gsap.set(spark, { opacity: 1 });
    looking = gsap.timeline({ repeat: -1 })
      .to(place, { at: 1, duration: 3.2, ease: 'none', onUpdate() {
        const { x, y } = lines[0].getPointAtLength(place.at * length);
        spark.setAttribute('cx', x); spark.setAttribute('cy', y);
      } })
      .to(dots, { scale: 1.9, transformOrigin: '50% 50%', duration: 0.3, yoyo: true, repeat: 1, stagger: 3.2 / dots.length / 1.2 }, 0);
  }

  function shape(level) {
    lines[0].setAttribute('d', pathOf(kolam({ ...outer, swing: outer.swing * (1 + level), radius: outer.radius + 10 * level }).line));
    lines[1].setAttribute('d', pathOf(kolam({ ...inner, swing: inner.swing * (1 + level * 0.7) }).line));
  }

  /** The line swells with the voice. The sound is only measured here. It is not kept or sent. */
  function listen(stream) {
    listening?.();
    listening = null;
    if (!stream || !moving()) return;
    let context;
    try {
      context = new AudioContext();
      const meter = context.createAnalyser(), heard = new Uint8Array(meter.fftSize = 512);
      context.createMediaStreamSource(stream).connect(meter);
      let level = 0;
      const follow = () => {
        meter.getByteTimeDomainData(heard);
        const loud = Math.sqrt(heard.reduce((sum, value) => sum + ((value - 128) / 128) ** 2, 0) / heard.length);
        level += (Math.min(1, loud * 5) - level) * 0.25;
        shape(level);
      };
      gsap.ticker.add(follow);
      listening = () => { gsap.ticker.remove(follow); context.close().catch(() => {}); shape(0); };
    } catch { context?.close().catch(() => {}); } // it is only decoration, so recording goes on without it
  }
  holder.addEventListener('voice', (event) => listen(event.detail));

  return { begin, look };
}

/** A small kolam: five dots and one line. */
function tie(svg) {
  const shape = kolam({ dots: 5, radius: 24, swing: 9 });
  draw('path', { class: 'kolam-line', d: pathOf(shape.line), pathLength: 1 }, svg);
  shape.dots.forEach(([cx, cy]) => draw('circle', { class: 'kolam-dot', cx, cy, r: 3 }, svg));
}

/** The small kolam beside "Looking for someone…", for whoever typed or tapped and can't see the large one. It turns only while looking. */
export function createLooking(svg) {
  tie(svg);
  let turning = null;
  return (on) => {
    svg.toggleAttribute('hidden', !on);
    if (Boolean(turning) === on || !moving()) return;
    if (on) turning = gsap.fromTo(svg, { rotation: 0 }, { rotation: 360, duration: 3, ease: 'none', repeat: -1 });
    else { turning.kill(); turning = null; }
  };
}

/** A large, quiet kolam behind a voice. It turns while that voice is heard. */
export function createTurning(svg) {
  tie(svg);
  let turning = null;
  return (on) => {
    if (!moving() || (!on && !turning)) return;
    turning ??= gsap.to(svg, { rotation: 360, duration: 40, ease: 'none', repeat: -1, paused: true });
    turning.paused(!on);
  };
}

// ---------- two people

/** Two circles come together, as in the Naanum sign: someone, and someone who has been there too. */
export function meet(svg) {
  if (!moving()) return;
  const [me, them] = svg.querySelectorAll('circle'), shared = svg.querySelector('path');
  gsap.killTweensOf([me, them, shared]);
  gsap.timeline()
    .fromTo(me, { x: -34, opacity: 0 }, { x: 0, opacity: 1, duration: 0.9, ease: 'back.out(1.7)' }, 0.1)
    .fromTo(them, { x: 34, opacity: 0 }, { x: 0, opacity: 1, duration: 0.9, ease: 'back.out(1.7)' }, 0.1)
    .fromTo(shared, { scale: 0, transformOrigin: '50% 50%' }, { scale: 1, duration: 0.5, ease: 'back.out(3)' }, 0.75);
}

/** The example of two languages. Plays when it is first seen, and again only when asked. */
export function createBridge(holder) {
  const again = holder.querySelector('button'), bubbles = holder.querySelectorAll('.bubble'), knots = holder.querySelectorAll('.knot');
  knots.forEach(tie);
  again.hidden = !moving();
  if (!moving()) return;

  const story = gsap.timeline({ paused: true, defaults: { ease: 'back.out(1.5)', duration: 0.7 } });
  for (const [first, then, knot, from] of [[bubbles[0], bubbles[1], knots[0], -1], [bubbles[2], bubbles[3], knots[1], 1]]) {
    story.from(first, { x: 70 * from, opacity: 0 }, '+=.25')
      .from(knot, { opacity: 0, scale: 0.4, duration: 0.4 }, '+=.7')
      .fromTo(knot, { rotation: 0 }, { rotation: 180, duration: 1.1, ease: 'power2.inOut' }, '<')
      .fromTo(knot.querySelector('path'), { strokeDasharray: 1, strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 1.1, ease: 'power1.inOut' }, '<')
      .from(then, { x: -70 * from, opacity: 0 }, '-=.35');
  }
  again.addEventListener('click', () => story.restart());
  new IntersectionObserver((seen, watcher) => {
    if (!seen.some((entry) => entry.isIntersecting)) return;
    watcher.disconnect();
    story.play();
  }, { threshold: 0.35 }).observe(holder);
}

// ---------- sound, thanks, and a turn in a talk

/** The bars of a voice dance while it plays. */
export function createDance(svg, audio) {
  let dancing = [];
  const stop = () => {
    dancing.forEach((tween) => tween.kill());
    if (dancing.length) gsap.to(svg.children, { scaleY: 1, duration: 0.3 });
    dancing = [];
  };
  audio.addEventListener('playing', () => {
    stop();
    if (!moving()) return;
    dancing = [...svg.children].map((bar) => gsap.to(bar, {
      scaleY: 0.35 + Math.random() * 0.45, transformOrigin: '50% 50%', duration: 0.25 + Math.random() * 0.35, repeat: -1, yoyo: true, ease: 'sine.inOut',
    }));
  });
  for (const event of ['pause', 'ended', 'emptied', 'waiting']) audio.addEventListener(event, stop);
}

/** A handful of marigold petals, thrown from where the person tapped. */
export function petals(from) {
  if (!moving()) return;
  const { left, top, width, height } = from.getBoundingClientRect();
  const sky = document.createElement('div');
  sky.className = 'petals';
  sky.setAttribute('aria-hidden', 'true');
  for (let i = 0; i < 26; i += 1) sky.append(document.createElement('i'));
  document.documentElement.append(sky); // not in the body, which can be a phone frame
  gsap.set(sky.children, { x: left + width / 2, y: top + height / 2, rotation: () => gsap.utils.random(0, 360), scale: () => gsap.utils.random(0.6, 1.3) });
  gsap.timeline({ onComplete: () => sky.remove() })
    .to(sky.children, { x: () => gsap.utils.random(0, innerWidth), y: () => `-=${gsap.utils.random(90, 300)}`, rotation: '+=200', duration: 0.8, ease: 'power3.out' })
    .to(sky.children, { y: `+=${innerHeight}`, x: () => `+=${gsap.utils.random(-60, 60)}`, rotation: '+=380', opacity: 0, duration: 2.2, ease: 'power1.in', stagger: 0.012 }, 0.7);
}

/** A new turn comes in from the side of whoever said it. */
export function speakUp(item, mine) {
  if (moving()) gsap.from(item, { x: mine ? 70 : -70, scale: 0.85, opacity: 0, duration: 0.6, ease: 'back.out(1.5)', clearProps: 'transform,opacity' });
}
