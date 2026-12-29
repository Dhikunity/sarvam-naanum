// The switch for notifications: off until someone turns it on, and easy to turn off again.

import { call } from './page.js';

/** What the switch shows. `on` is what the server believes and `subscribed` what this browser does; both must agree. */
export function showing({ able, iphone, permission, subscribed, on, voice, follows }) {
  if (!able) return iphone ? 'iphone' : 'none';
  if (permission === 'denied') return 'blocked';
  if (!on || !subscribed || permission !== 'granted') return 'off';
  return voice && !follows ? 'add' : 'on';
}

export function bytesOf(text) {
  const plain = atob(text.replaceAll('-', '+').replaceAll('_', '/').padEnd(Math.ceil(text.length / 4) * 4, '='));
  return Uint8Array.from(plain, (letter) => letter.charCodeAt(0));
}

/** Some networks block push services, and then the browser waits without ever saying so. */
export function within(promise, ms) {
  let late;
  return Promise.race([promise, new Promise((_, reject) => { late = setTimeout(() => reject(new Error('too late')), ms); })]).finally(() => clearTimeout(late));
}
const PATIENCE = 20000;

const able = () => 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
// An iPhone allows notifications only for apps on its home screen. Newer iPads say they are Macs.
const iphone = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.userAgent.includes('Macintosh') && navigator.maxTouchPoints > 1);
const REMEMBERED = 'notices'; // the address and language the server was last given
const remembered = () => { try { return JSON.parse(localStorage.getItem(REMEMBERED)); } catch { return null; } };
function remember(value) { try { localStorage.setItem(REMEMBERED, JSON.stringify(value)); } catch { /* storage can be switched off */ } }

const ROW = `<div class="setting">
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 17V11a6 6 0 0 1 12 0v6l1.500 1.500h-15zM10 21h4"/></svg><b></b>
  <button class="why" aria-expanded="false"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5.500M12 7.600v.1"/></svg></button>
  <button class="switch" role="switch"></button>
</div>`;

/** `voice` is the key of the voice on this page, if there is one, and `voices` every key this person has here.
 * `quiet` is for the page of a voice: it speaks up only when notifications are on and this voice isn't part of them yet. */
export function createNotices(holder, { say, language, voice = () => null, voices, quiet = false }) {
  const state = { ready: false, subscribed: false, on: false, follows: false, busy: false, failed: false, open: false, key: null };
  const make = (tag, look, role) => { const made = document.createElement(tag); made.className = look; if (role) made.setAttribute('role', role); return made; };
  holder.innerHTML = ROW;
  const [title, why, turn] = ['b', '.why', '.switch'].map((one) => holder.querySelector(one));
  const note = make('p', 'note'), status = make('p', 'note', 'status'), add = make('button', 'plain');
  holder.append(note, status, add);
  const explain = (open) => { state.open = open; draw(); };
  why.addEventListener('click', () => explain(!state.open));
  add.addEventListener('click', () => change(turnOn));
  turn.addEventListener('click', () => {
    const shows = now();
    if (shows === 'off') change(turnOn);
    else if (['on', 'add'].includes(shows)) change(turnOff);
    else explain(true); // the browser has to allow it first, and the words say how
  });

  const now = () => showing({ able: able(), iphone: iphone(), permission: able() ? Notification.permission : 'default', ...state, voice: Boolean(voice()) });

  function draw() {
    const shows = now(), on = ['on', 'add'].includes(shows);
    holder.hidden = shows === 'none' || (!state.ready && shows !== 'iphone') || (quiet && shows !== 'add' && !state.busy && !state.failed);
    title.textContent = say('notices_title');
    why.setAttribute('aria-label', `${say('notices_title')}: ${say('what_is_this')}`);
    why.setAttribute('aria-expanded', state.open);
    note.hidden = !state.open;
    note.textContent = shows === 'iphone' ? say('notices_iphone') : shows === 'blocked' ? say('notices_blocked') : say('notices_note');
    turn.setAttribute('aria-label', say('notices_title'));
    turn.setAttribute('aria-checked', on);
    turn.classList.toggle('cannot', ['blocked', 'iphone'].includes(shows));
    const news = state.failed ? say('notices_failed') : '';
    if (status.textContent !== news) status.textContent = news;
    status.hidden = !news;
    add.hidden = shows !== 'add';
    add.textContent = say('notices_this');
    turn.disabled = add.disabled = state.busy;
  }

  async function change(run) {
    Object.assign(state, { busy: true, failed: false });
    draw();
    try { await run(); } catch { state.failed = Notification.permission !== 'denied'; }
    state.busy = false;
    if (now() === 'blocked') state.open = true; // they just said no, so the words say how to change that
    draw();
  }

  const worker = async () => { await navigator.serviceWorker.register('/sw.js'); return navigator.serviceWorker.ready; };

  async function turnOn() {
    // Asked first, while the touch still counts: an iPhone refuses to ask later.
    if (await Notification.requestPermission() !== 'granted') return;
    const { pushManager } = await within(worker(), PATIENCE);
    let phone = await pushManager.getSubscription();
    if (phone && !state.on) { // it may belong to an older key
      await phone.unsubscribe();
      phone = null;
    }
    phone ??= await within(pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytesOf(state.key) }), PATIENCE);
    await tell(phone);
    Object.assign(state, { on: true, subscribed: true, follows: true });
  }

  async function tell(phone) {
    const { endpoint, keys } = phone.toJSON(), spoken = language();
    await call('/notices', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ endpoint, p256dh: keys.p256dh, auth: keys.auth, language: spoken, voices: [...new Set([voice(), ...voices()].filter(Boolean))].slice(0, 50) }) });
    remember({ endpoint, language: spoken });
  }

  async function turnOff() {
    await call('/notices', { method: 'DELETE' });
    Object.assign(state, { on: false, subscribed: false, follows: false });
    remember(null);
    const registration = await navigator.serviceWorker.getRegistration();
    await (await registration?.pushManager.getSubscription())?.unsubscribe();
  }

  /** Reads how things stand. A browser may change a phone's address by itself, and a person their language, so the server is told. */
  async function look() {
    if (!able()) return draw();
    try {
      const key = voice(), { on, follows, key: theirs } = await call('/notices', key ? { headers: { 'X-Naanum-Story': key } } : undefined);
      const registration = await navigator.serviceWorker.getRegistration(), phone = await registration?.pushManager.getSubscription();
      Object.assign(state, { ready: Boolean(theirs), on, follows, key: theirs, subscribed: Boolean(phone) });
      const last = remembered();
      if (now() === 'on' && last && (last.endpoint !== phone.endpoint || last.language !== language())) await tell(phone);
    } catch { /* the switch stays as it was. Nothing else on the page needs it. */ }
    draw();
  }

  draw();
  return { draw, look };
}
