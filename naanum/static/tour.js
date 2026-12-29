// The first visit: hear a voice, say Naanum, pick a name, speak. Four screens where people do something, instead of
// reading about it. They are ordinary screens of the app, so back, refresh, help and the language list work in them.

import { wordsSaid } from './feed.js';
import { bloom, plant } from './flower.js';
import { htmlLang } from './languages.js';
import { keepName, myName, seedOf, suggest } from './playful.js';

const PLAY = 'M8 5v14l11.5-7z', PAUSE = 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z';
export const TOUR = ['tour-hear', 'tour-naanum', 'tour-name', 'tour-speak'];

/** The start of a sample voice, which is spoken in Malayalam. */
export const SAID = {
  'ml-IN': 'ഇന്ന് നല്ല മഴയായിരുന്നു! ഞങ്ങൾ എല്ലാവരും കുടയില്ലാതെ ടെറസിലേക്ക് ഓടി. അമ്മ ആദ്യം വഴക്കു പറഞ്ഞു, പിന്നെ അമ്മയും കൂടെ ഡാൻസ് ചെയ്തു!',
  'ta-IN': 'இன்னைக்கு செம மழை! நாங்க எல்லாரும் குடை இல்லாம மொட்டை மாடிக்கு ஓடினோம். அம்மா முதல்ல திட்டினாங்க, அப்புறம் அவங்களும் சேர்ந்து ஆடினாங்க!',
  'hi-IN': 'आज क्या बारिश हुई! हम सब बिना छाते के छत पर भागे। माँ ने पहले डाँटा, फिर वो भी हमारे साथ नाचने लगीं!',
  'en-IN': 'It poured today! We all ran up to the terrace without umbrellas. First Amma scolded us, and then she danced too!',
};
const SPOKEN = 'ml-IN';

/** Which language the words are in after this part of the voice: from the one that is spoken to the reader's own. */
export function shownAt(part, reader) {
  const own = reader !== SPOKEN && SAID[reader] ? reader : 'en-IN';
  const order = [SPOKEN, ...Object.keys(SAID).filter((language) => ![SPOKEN, own].includes(language)), own];
  return order[Math.min(order.length - 1, Math.floor(part * order.length))];
}

/** `petals` celebrates a tap. */
export function createTour({ say, language, petals }) {
  const $ = (id) => document.getElementById(id);
  const sound = new Audio();
  let chosen = null; // a language they picked themselves
  let heard = 0;
  let name = myName();

  plant($('tour-play').querySelector('.flower'), 1);

  function drawWords() {
    const shown = chosen ?? shownAt(heard, language()), place = $('tour-words');
    if (place.dataset.shown !== shown) {
      place.dataset.shown = shown;
      place.lang = htmlLang(shown);
      place.replaceChildren(...SAID[shown].split(' ').flatMap((word) => [Object.assign(document.createElement('span'), { textContent: word }), ' ']));
    }
    const words = SAID[shown].split(' '), said = wordsSaid(words, heard);
    place.classList.toggle('lighting', heard > 0 && heard < 1);
    place.querySelectorAll('span').forEach((word, i) => word.classList.toggle('lit', i < said));
    for (const chip of $('tour-languages').children) chip.setAttribute('aria-pressed', chip.dataset.language === shown);
  }

  function drawSound() {
    const on = !sound.paused;
    bloom($('tour-play').querySelector('.flower'), heard);
    $('tour-play').classList.toggle('playing', on);
    $('tour-play').querySelector('.sign path').setAttribute('d', on ? PAUSE : PLAY);
    $('tour-play').setAttribute('aria-label', say(on ? 'pause' : 'listen'));
    drawWords();
  }

  function drawName() {
    const flower = $('tour-flower');
    if (flower.dataset.name !== name) { flower.dataset.name = name; plant(flower, seedOf(name)); }
    // The next frame, so that the new flower is seen opening.
    requestAnimationFrame(() => bloom(flower, 1));
    if ($('tour-nickname').value !== name) $('tour-nickname').value = name;
  }

  sound.addEventListener('timeupdate', () => { if (sound.duration) { heard = Math.min(1, sound.currentTime / sound.duration); drawSound(); } });
  for (const event of ['play', 'pause']) sound.addEventListener(event, drawSound);
  sound.addEventListener('ended', () => { heard = 1; drawSound(); });
  $('tour-play').addEventListener('click', () => {
    if (!sound.paused) return sound.pause();
    if (!sound.src) sound.src = '/static/tour.mp3';
    if (heard >= 1) heard = 0;
    chosen = null;
    sound.play().catch(() => {}); // a phone may want one more touch
  });
  $('tour-languages').addEventListener('click', ({ target }) => {
    const chip = target.closest('[data-language]');
    if (chip) { chosen = chip.dataset.language; drawWords(); }
  });

  $('tour-say').addEventListener('click', () => {
    $('tour-say').setAttribute('aria-pressed', 'true');
    $('tour-said').textContent = say('tour_said');
    petals($('tour-say'));
  });

  $('tour-nickname').addEventListener('input', ({ target }) => { name = target.value; drawName(); });
  $('tour-another').addEventListener('click', () => { name = suggest(name); drawName(); });

  return {
    hush: () => sound.pause(),
    /** Keeps the name they chose, or the one that was suggested. */
    keep() { keepName(name.trim() ? name : suggest()); name = myName(); },
    /** Before a screen of the tour is shown. */
    enter(screen) {
      if (screen === 'tour-hear') { chosen = null; if (sound.paused) heard = 0; }
      if (screen === 'tour-name') name = name.trim() ? name : myName() || suggest();
    },
    draw(screen) {
      if (screen === 'tour-hear') drawSound();
      if (screen === 'tour-naanum') $('tour-said').textContent = $('tour-say').getAttribute('aria-pressed') === 'true' ? say('tour_said') : '';
      if (screen === 'tour-name') drawName();
      if (screen === 'tour-speak') $('tour-turn').textContent = say('tour_turn', { name: myName() });
    },
  };
}
