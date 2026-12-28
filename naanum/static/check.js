// Someone who uses Indian Sign Language watches every sign and says if it is right. In English only, for a few invited people.
// Nothing is sent: they copy their answers and send them to us.

import { t } from './i18n.js';
import { createSigning } from './signing.js';

const $ = (id) => document.getElementById(id), KEY = 'naanum-signs-checked';
const signing = createSigning({ say: (key) => t(key, 'en-IN') });
const index = await (await fetch('/static/signs.json')).json();
// Words people need most come first, so that even ten minutes of checking helps
const FIRST = ['I', 'YOU', 'NOT', 'HELP', 'WHAT', 'WHERE', 'WHO', 'WHY', 'HOW', 'MOTHER', 'FATHER', 'FRIEND', 'HAPPY', 'SAD', 'AFRAID', 'GO', 'COME', 'WANT', 'WORK', 'STUDY', 'HOUSE', 'SCHOOL', 'TODAY', 'TOMORROW', 'THANK YOU', 'SORRY'];
const names = [...new Set([...FIRST.filter((name) => index.signs[name]), ...Object.keys(index.signs), ...Object.keys(index.letters)])];
let answers = {};
try { answers = JSON.parse(localStorage.getItem(KEY)) ?? {}; } catch { /* starts again */ }
let at = Math.max(0, names.findIndex((name) => !(name in answers)));

function show() {
  const name = names[at];
  $('word').textContent = index.letters[name] && !index.signs[name] ? `Letter ${name}` : name + (index.signs[name]?.hint ? ` (${index.signs[name].hint})` : '');
  for (const id of ['right', 'wrong', 'skip']) $(id).setAttribute('aria-pressed', answers[name] === id);
  $('count').textContent = `Sign ${at + 1} of ${names.length}. You have checked ${Object.keys(answers).length}.`;
  signing.one(name).catch(() => { $('count').textContent = t('error_no_3d', 'en-IN'); });
}
for (const id of ['right', 'wrong', 'skip']) {
  $(id).addEventListener('click', () => {
    answers[names[at]] = id;
    try { localStorage.setItem(KEY, JSON.stringify(answers)); } catch { /* kept for as long as the page is open */ }
    at = Math.min(at + 1, names.length - 1);
    show();
  });
}
$('back').addEventListener('click', () => { at = Math.max(0, at - 1); show(); });
$('copy').addEventListener('click', async () => {
  const those = (kind) => names.filter((name) => answers[name] === kind).join(', ') || 'none';
  const text = `Naanum signs, version ${index.version}\nWrong: ${those('wrong')}\nNot sure: ${those('skip')}\nRight: ${those('right')}`;
  try { await navigator.clipboard.writeText(text); $('copy').textContent = 'Copied. Please send it to us'; } catch { prompt('Copy this and send it to us', text); }
});
$('person').append(signing.element);
signing.draw();
show();
