// The feed: a post for each voice, and its words light up as it is heard. Timelines and answers show the same posts.

import { about, isQuestion, t, translatedNote } from './i18n.js';
import { htmlLang } from './languages.js';

const PLAY = 'M8 5v14l11.5-7z', PAUSE = 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z';
const FACES = 5; // colours in style.css

/** How many words have been said by now. A guess from their length: nobody timed them, and a translation has no times at all. */
export function wordsSaid(words, part) {
  if (!(part > 0)) return 0;
  const letters = words.reduce((sum, word) => sum + word.length, 0);
  let before = 0;
  return words.filter((word) => { const begun = before < part * letters; before += word.length; return begun; }).length;
}

export const sizeOf = (text) => (text.length <= 90 ? 'big' : text.length <= 200 ? 'middle' : 'small');

const WORDS = { naanum: 'naanum_word', reposted: 'repost', saved: 'save', responded: 'respond', send: 'send_on' };
/** What stands with an icon. `few` is for cards, where there is only room for the counts. */
export const underIcon = (kind, voice, say, few = false) => [(!few || kind === 'naanum') && say(WORDS[kind]), voice[kind] || ''].filter(Boolean).join(' ');

/** Names every icon in `holder`, for the eye and for a screen reader. */
export function nameIcons(holder, voice, say, { few = false, busy = false } = {}) {
  const long = { naanum: 'say_naanum', reposted: voice.mine.includes('reposted') ? 'reposted' : 'repost', saved: voice.mine.includes('saved') ? 'saved' : 'save', send: 'send_on', responded: 'open_voice' };
  for (const button of holder.querySelectorAll('[data-do]')) {
    const kind = button.dataset.do;
    button.title = say(long[kind], { name: voice.nickname });
    button.setAttribute('aria-label', [button.title, voice[kind] > 0 && voice[kind]].filter(Boolean).join(', '));
    if (!['send', 'responded'].includes(kind)) button.setAttribute('aria-pressed', voice.mine.includes(kind));
    button.disabled = busy;
    button.querySelector('b').textContent = underIcon(kind, voice, say, few);
  }
}

/** Nothing plays until someone asks for it. After that, swiping to the next voice plays it, until they pause. */
export function createListening() {
  let on = false, at = null;
  return {
    started(id = at) { on = true; at = id; },
    stopped() { on = false; },
    /** The voice to play now that this one is in front, if any. */
    swipe(id) { const next = on && id !== at ? id : null; at = id; return next; },
  };
}

/** One tap plays or pauses. A second quick one says Naanum, and the voice goes on. */
export function createTaps(quick = 300) {
  let before = -Infinity;
  return (at) => {
    const second = at - before < quick;
    before = second ? -Infinity : at;
    return second ? 'naanum' : 'play';
  };
}

/** `language` is the reader's. `call` asks the server. The rest is what the page does when someone taps. */
export function createFeed({ audio, language, call, busy, topic, under, copied, onPlay, onTap, onOpen, onSend, onHelp, onProblem, turning }) {
  const lists = new Map(); // each list on the page, and the posts drawn in it
  let playing = null;      // the id of the voice in the player
  const listening = createListening();
  const reached = new Set(), fetching = new Set();
  const say = (key, blanks) => t(key, language(), blanks);
  const posts = () => [...lists.values()].flatMap((list) => list.posts);
  const same = (id) => posts().filter(({ voice }) => voice.id === id);
  const draw = () => posts().forEach((post) => post.draw());

  /** The first person to read a voice in a language gets it translated, and it is kept for everyone after. */
  async function translate(voice, quietly = false) {
    const reader = language();
    if (voice.clip.caption || voice.clip.untranslated || fetching.has(voice.id)) return;
    fetching.add(voice.id);
    draw();
    try {
      const { caption } = await call(`/clips/${voice.clip.id}?lang=${reader}`);
      if (reader === language()) same(voice.id).forEach((post) => Object.assign(post.voice.clip, { caption, untranslated: !caption }));
    } catch (problem) { if (!quietly) onProblem(problem); }
    fetching.delete(voice.id);
    draw();
  }

  // Words turn into the reader's language by themselves, but only for posts that someone really has in front of them.
  const seen = new Map();
  const watcher = new IntersectionObserver((entries) => {
    for (const { target, isIntersecting } of entries) {
      clearTimeout(seen.get(target));
      if (isIntersecting) seen.set(target, setTimeout(() => posts().filter((post) => post.item === target).forEach((post) => translate(post.voice, true)), 400));
      else seen.delete(target);
    }
  }, { threshold: 0.4 });

  function pause() { listening.stopped(); audio.pause(); }
  // A voice never goes on in someone's pocket or in another app.
  document.addEventListener('visibilitychange', () => { if (document.hidden && !audio.paused) pause(); });

  // The voice in front is the one that crosses the middle of the screen, however long its words are.
  const fronts = new Map();
  const inFront = (holder) => new IntersectionObserver((entries) => {
    const entry = entries.find(({ isIntersecting }) => isIntersecting);
    if (!entry) return;
    const post = posts().find(({ item }) => item === entry.target), next = listening.swipe(post?.voice.id ?? null);
    if (next) play(post.voice);
    else if (!post) audio.pause(); // the last screen asks for their own voice, so it is quiet
  }, { root: holder.closest('main'), rootMargin: '-50% 0px -50% 0px' });

  function play(voice) {
    if (playing === voice.id && !audio.paused) return pause();
    listening.started(voice.id);
    if (playing !== voice.id) { playing = voice.id; audio.src = voice.clip.audio; }
    onPlay();
    audio.play().catch(() => {}); // a phone may want one more touch
    translate(voice);
  }

  audio.addEventListener('timeupdate', () => {
    same(playing).forEach((post) => post.progress());
    if (reached.has(playing) || !(audio.currentTime >= audio.duration / 2)) return;
    const id = playing;
    reached.add(id);
    call(`/stories/${id}/reached?lang=${language()}`, { method: 'POST' })
      .then((counts) => { same(id).forEach((post) => Object.assign(post.voice, counts)); draw(); }, () => {}); // only a count
  });
  for (const event of ['play', 'pause', 'ended']) audio.addEventListener(event, draw);
  audio.addEventListener('error', () => { if (audio.getAttribute('src')) onProblem({ code: 'gone' }); });

  function make(voice, rows, place) {
    const taps = createTaps();
    const item = document.getElementById('post').content.firstElementChild.cloneNode(true);
    const part = (name) => item.querySelector(name);
    const text = (name, words, lang) => {
      const place = part(name);
      if (place.textContent !== (words || '')) place.textContent = words || '';
      place.hidden = !words;
      if (lang) place.lang = htmlLang(lang);
    };
    const post = { voice, item, original: false }, turn = turning(part('.ring'));
    let words = [];
    const write = (said, lang) => {
      const place = part('.said');
      place.lang = htmlLang(lang);
      if (place.dataset.text === said) return;
      place.dataset.text = said;
      words = said.split(/\s+/).filter(Boolean);
      place.dataset.size = sizeOf(said);
      place.replaceChildren(...words.flatMap((word) => [Object.assign(document.createElement('span'), { textContent: word }), ' ']));
    };
    part('.tile').dataset.colour = part('.face').dataset.colour = place % FACES;
    // Anywhere on the picture plays or pauses it. The round button does the same for a keyboard or a screen reader.
    part('.tile').addEventListener('click', (event) => {
      if (event.target.closest('button')) return;
      if (taps(event.timeStamp) === 'play') return play(post.voice);
      if (audio.paused) play(post.voice);
      if (!post.voice.mine.includes('naanum')) onTap(post.voice, 'naanum', part('[data-do="naanum"]'));
    });
    part('.face').textContent = [...voice.nickname][0].toUpperCase();
    part('.round-play').addEventListener('click', () => play(post.voice));
    part('.show').addEventListener('click', () => { if (post.voice.clip.caption) { post.original = !post.original; post.draw(); } else translate(post.voice); });
    part('.post-help').addEventListener('click', onHelp);
    part('[data-do="send"]').addEventListener('click', () => onSend(post.voice));
    part('[data-do="responded"]').addEventListener('click', () => onOpen(post.voice, rows()));
    for (const kind of ['naanum', 'reposted', 'saved']) part(`[data-do="${kind}"]`).addEventListener('click', (event) => onTap(post.voice, kind, event.currentTarget));

    post.progress = () => {
      const here = playing === post.voice.id && audio.duration;
      const heard = here ? Math.min(1, audio.currentTime / audio.duration) : 0, said = wordsSaid(words, heard);
      part('.track i').style.width = `${heard * 100}%`;
      item.classList.toggle('hearing', heard > 0 && !audio.ended);
      part('.said').querySelectorAll('span').forEach((word, i) => word.classList.toggle('lit', i < said));
    };
    post.draw = () => {
      const { voice: now, original } = post, { clip } = now, reader = language(), own = now.language === reader;
      const on = playing === now.id && !audio.paused;
      text('.name', now.nickname);
      text('.speaks', about('speaks', now.language, reader));
      text('.sampled', now.is_sample && say('sample'));
      part('[data-do="responded"]').hidden = Boolean(now.to); // people respond to the first voice, not to each other's responses
      text('.answered', now.to ? now.to.id !== under() && say('response_to', { name: now.to.nickname }) : now.answers !== topic() && isQuestion(now.answers) && say(`q_${now.answers}`));
      const shown = clip.caption ?? clip.original;
      write(shown?.text ?? '', clip.caption ? reader : now.language);
      turn(on);
      text('.labels', [
        clip.computer_voice && say(now.is_sample ? 'computer_voice' : 'computer_voice_real'),
        clip.caption?.automatic && !own && translatedNote(now.language, reader, reader),
        clip.beeped && say(clip.computer_voice ? 'left_out' : 'beeped'), clip.caption?.softened && say('softened'),
        clip.untranslated && say('no_caption'), say('feed_note').replace(/[.।]$/, ''),
      ].filter(Boolean).join('. '));
      text('.show', !own && !clip.untranslated && (clip.caption ? (original ? say('hide_original') : about('show', now.language, reader)) : about('show', reader, reader)));
      part('.show').disabled = fetching.has(now.id);
      text('.first-words', original && !own && clip.caption && clip.original?.text, now.language);
      text('.law', now.theme === 'legal' && say('legal_note'));
      part('.law-call').hidden = now.theme !== 'legal';
      part('.law-call').textContent = say('legal_help');
      text('.post-help', now.show_help && say('help'));
      part('.round-play path').setAttribute('d', on ? PAUSE : PLAY);
      part('.round-play').setAttribute('aria-label', `${on ? say('pause') : say('listen')}: ${now.nickname}`);
      text('.heard', copied() === now.id ? say('link_ready') : now.heard ? say('heard_by', { count: now.heard }) : !now.naanum && !now.reposted && say('first_listener'));
      nameIcons(item, now, say, { few: true, busy: busy() });
      post.progress();
    };
    return post;
  }

  return {
    draw,
    pause,
    /** Posts are made again only when the list itself changes, so nobody loses their place or the voice they are hearing.
     * With a `last` part after them this is the main feed, which goes on playing as someone scrolls. `first` comes before them. */
    list(holder, rows, last = null, first = null) {
      const key = rows.map((voice) => voice.id).join();
      let list = lists.get(holder);
      if (list?.key !== key) {
        list = { key, posts: rows.map((voice, i) => make(voice, () => rows, i)) };
        lists.get(holder)?.posts.forEach(({ item }) => { clearTimeout(seen.get(item)); watcher.unobserve(item); });
        lists.set(holder, list);
        holder.replaceChildren(...(first ? [first] : []), ...list.posts.map((post) => post.item), ...(last ? [last] : []));
        if (last) {
          holder.closest('main').scrollTop = 0;
          fronts.get(holder)?.disconnect();
          fronts.set(holder, inFront(holder));
          for (const item of holder.children) fronts.get(holder).observe(item);
        }
      }
      const fresh = list.rows !== rows; // the server sent them again, perhaps in another language
      list.rows = rows;
      list.posts.forEach((post, i) => {
        post.voice = rows[i];
        post.draw();
        if (fresh) { watcher.unobserve(post.item); watcher.observe(post.item); }
      });
    },
  };
}
