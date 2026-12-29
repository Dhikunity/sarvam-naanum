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

/** `voice` is the key of the voice on this page, if there is one, and `voices` every key this person has here.
 * `quiet` is for the page of a voice: it speaks up only when notifications are on and this voice isn't part of them yet. */
export function createNotices(holder, { say, language, voice = () => null, voices, quiet = false }) {
  const state = { ready: false, subscribed: false, on: false, follows: false, busy: false, failed: false, key: null };
  const make = (tag, look, role) => { const made = document.createElement(tag); if (look) made.className = look; if (role) made.setAttribute('role', role); return made; };
  const title = make('h2'), note = make('p'), status = make('p', 'note', 'status'), turn = make('button', 'plain'), stop = make('button', 'link');
  holder.append(title, note, status, turn, stop);
  turn.addEventListener('click', () => change(turnOn));
  stop.addEventListener('click', () => change(turnOff));

  const now = () => showing({ able: able(), iphone: iphone(), permission: able() ? Notification.permission : 'default', ...state, voice: Boolean(voice()) });

  function draw() {
    const shows = now();
    holder.hidden = shows === 'none' || (!state.ready && shows !== 'iphone') || (quiet && shows !== 'add' && !state.busy && !state.failed);
    title.textContent = say('notices_title');
    note.textContent = shows === 'iphone' ? say('notices_iphone') : say('notices_note');
    const news = state.failed ? say('notices_failed') : shows === 'blocked' ? say('notices_blocked') : ['on', 'add'].includes(shows) ? say('notices_are_on') : '';
    if (status.textContent !== news) status.textContent = news;
    status.hidden = !news;
    turn.hidden = !['off', 'add'].includes(shows);
    turn.textContent = shows === 'add' ? say('notices_this') : say('notices_on');
    stop.hidden = !['on', 'add'].includes(shows);
    stop.textContent = say('notices_off');
    turn.disabled = stop.disabled = state.busy;
  }

  async function change(run) {
    Object.assign(state, { busy: true, failed: false });
    draw();
    try { await run(); } catch { state.failed = Notification.permission !== 'denied'; }
    state.busy = false;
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
      Object.assign(state, { ready: true, on, follows, key: theirs, subscribed: Boolean(phone) });
      const last = remembered();
      if (now() === 'on' && last && (last.endpoint !== phone.endpoint || last.language !== language())) await tell(phone);
    } catch { /* the switch stays as it was. Nothing else on the page needs it. */ }
    draw();
  }

  draw();
  return { draw, look };
}
