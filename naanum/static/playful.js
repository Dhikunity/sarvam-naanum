// What this phone remembers about the person using it: a playful name, that they have seen the tour, and that they agreed to the rules.
// There is no account. The name reaches the server only on a voice they post.

const FIRST = ['Sunny', 'Cosmic', 'Dancing', 'Dreamy', 'Zippy', 'Curious', 'Happy', 'Midnight', 'Monsoon', 'Golden', 'Fearless', 'Bouncy', 'Starry', 'Turbo'];
const THEN = ['Samosa', 'Jalebi', 'Dosa', 'Mango', 'Peacock', 'Kite', 'Idli', 'Filter Coffee', 'Laddu', 'Firefly', 'Kulfi', 'Tabla', 'Coconut', 'Marigold', 'Chai', 'Rickshaw'];
const MOST = 40; // what the server takes

const get = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
const set = (key, value) => { try { localStorage.setItem(key, value); } catch { /* storage can be switched off */ } };

/** A playful name, never the one before. */
export function suggest(before = '') {
  const one = (list) => list[Math.floor(Math.random() * list.length)];
  let name;
  do name = `${one(FIRST)} ${one(THEN)}`; while (name === before);
  return name;
}

export const myName = () => get('name') ?? '';
export function keepName(name) { set('name', name.replace(/\s+/g, ' ').trim().slice(0, MOST)); }

/** A number for the flower of a name. The same name always has the same one. */
export const seedOf = (name) => [...name].reduce((sum, letter) => (sum * 31 + letter.codePointAt(0)) % 9973, 7);

/** Whether this phone has seen the tour. If nothing can be remembered it counts as seen, or it would come back every time. */
export function toured() { try { return Boolean(localStorage.getItem('toured')); } catch { return true; } }
export function rememberTour() { set('toured', 'yes'); }

/** Whether someone here has read the rules and agreed, with their choice about the timeline. Null until then. */
export function agreed() { const kept = get('agreed'); return kept && { keep: kept === 'keep' }; }
export function rememberAgreed(keep) { set('agreed', keep ? 'keep' : 'yes'); }
