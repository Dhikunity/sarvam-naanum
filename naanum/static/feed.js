// The feed: everyone is a dot, and one line joins them. It is drawn around a person while they are heard, and then goes on to the next.
// Timelines, answers and what Find found are shown in the same way.

import { about, isQuestion, t, translatedNote } from './i18n.js';
import { htmlLang } from './languages.js';
import { around, ending, strands } from './line.js';

const PLAY = 'M8 5v14l11.5-7z', PAUSE = 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z';
export const FACES = 5; // colours in style.css
const SHOWN = 4; // small dots beside someone, for the people who answered them

/** How many words have been said by now. A guess from their length: nobody timed them, and a translation has no times at all. */
export function wordsSaid(words, part) {
  if (!(part > 0)) return 0;
  const letters = words.reduce((sum, word) => sum + word.length, 0);
  let before = 0;
  return words.filter((word) => { const begun = before < part * letters; before += word.length; return begun; }).length;
}

/** Who comes after this voice in a list. */
export const following = (rows, id) => (rows.some((voice) => voice.id === id) ? rows[rows.findIndex((voice) => voice.id === id) + 1] : undefined);

const WORDS = { naanum: 'naanum_word', reposted: 'repost', saved: 'save', responded: 'respond', send: 'send_on' };
/** What stands with an icon. `few` is for lists, which show only the counts. */
export const underIcon = (kind, voice, say, few = false) => [!few && say(WORDS[kind]), voice[kind] || ''].filter(Boolean).join(' ');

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
export function createFeed({ audio, language, call, busy, topic, under, onPlay, onTap, onOpen, onHelp, onProblem }) {
  const lists = new Map(); // each list on the page, and the posts drawn in it
  let playing = null;      // the id of the voice in the player
  let playingIn = null;    // the list it was played from
  let onItsWay = null;     // while the line runs to the next person
  const heardOf = new Set(); // whoever was played stays open, so that nothing moves under a finger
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

  function stay() { // the line goes no further
    clearTimeout(onItsWay);
    posts().forEach(({ item }) => item.classList.remove('going', 'coming'));
  }
  function pause() { stay(); audio.pause(); }
  // A voice never goes on in someone's pocket or in another app.
  document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });

  /** Nothing plays until someone asks for it. Then one voice follows another, until they pause or the list ends. */
  function play(voice, holder) {
    if (playing === voice.id && !audio.paused) return pause();
    stay();
    playingIn = holder;
    if (playing !== voice.id) { playing = voice.id; audio.src = voice.clip.audio; }
    heardOf.add(voice.id);
    onPlay();
    audio.play().catch(() => {}); // a phone may want one more touch
    translate(voice);
  }

  const onScreen = (item) => { const { top, bottom, height } = item.getBoundingClientRect(); return height > 0 && bottom > 0 && top < innerHeight; };

  function goOn() {
    const list = lists.get(playingIn), voice = list && following(list.rows, playing);
    if (!voice) return;
    const from = list.posts.find((post) => post.voice.id === playing).item, to = list.posts.find((post) => post.voice.id === voice.id).item;
    if (!from.offsetParent) return; // they are on another screen by now
    from.classList.add('going');
    onItsWay = setTimeout(() => {
      to.classList.add('coming');
      if (onScreen(from)) to.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); // nobody who scrolled away is pulled back
      onItsWay = setTimeout(() => play(voice, playingIn), 420);
    }, 450);
  }

  // Words can be long or short, and another language changes them, so the line is drawn again whenever a voice changes its height.
  const resized = new ResizeObserver((entries) => entries.forEach(({ target }) => target.isConnected && drawLine(target)));
  function drawLine(item) {
    const width = item.offsetWidth, height = item.offsetHeight, part = (name) => item.querySelector(`.line ${name}`);
    if (!height) return;
    if (item.dataset.at === undefined) return part('.thread').setAttribute('d', ending(width, height, !item.closest('ul').querySelector('.post')));
    const at = Number(item.dataset.at), { come, go } = strands({ width, height, at, first: at === 0, last: item.dataset.last === 'mic' ? 'mic' : item.dataset.last === 'yes' });
    part('.thread').setAttribute('d', [...come, ...go].join(''));
    part('.come').setAttribute('d', come[0]);
    part('.go').setAttribute('d', go[0]);
    part('.around').setAttribute('d', around(width, at));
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
  audio.addEventListener('ended', goOn);
  audio.addEventListener('error', () => { if (audio.getAttribute('src')) onProblem({ code: 'gone' }); });

  function make(voice, rows, at, holder) {
    const taps = createTaps();
    const item = document.getElementById('post').content.firstElementChild.cloneNode(true);
    const part = (name) => item.querySelector(name);
    const text = (name, words, lang) => {
      const place = part(name);
      if (place.textContent !== (words || '')) place.textContent = words || '';
      place.hidden = !words;
      if (lang) place.lang = htmlLang(lang);
    };
    const post = { voice, item, original: false };
    let words = [];
    const write = (said, lang) => {
      const place = part('.said');
      place.lang = htmlLang(lang);
      if (place.dataset.text === said) return;
      place.dataset.text = said;
      words = said.split(/\s+/).filter(Boolean);
      place.replaceChildren(...words.flatMap((word) => [Object.assign(document.createElement('span'), { textContent: word }), ' ']));
    };
    item.dataset.at = at;
    item.dataset.side = at % 2 ? 'right' : 'left';
    part('.round-play').dataset.colour = voice.id % FACES;
    part('.around').dataset.colour = part('.come').dataset.colour = part('.go').dataset.colour = voice.id % FACES;
    // Anywhere on their words plays or pauses them too. The round button does the same for a keyboard or a screen reader.
    part('.told').addEventListener('click', (event) => {
      if (event.target.closest('button, a')) return;
      if (taps(event.timeStamp) === 'play') return play(post.voice, holder);
      if (audio.paused) play(post.voice, holder);
      if (!post.voice.mine.includes('naanum')) onTap(post.voice, 'naanum', part('[data-do="naanum"]'));
    });
    part('.letter').textContent = [...voice.nickname][0].toUpperCase();
    part('.round-play').addEventListener('click', () => play(post.voice, holder));
    part('.show').addEventListener('click', () => { if (post.voice.clip.caption) { post.original = !post.original; post.draw(); } else translate(post.voice); });
    part('.post-help').addEventListener('click', onHelp);
    part('[data-do="responded"]').addEventListener('click', () => onOpen(post.voice, rows()));
    part('[data-do="naanum"]').addEventListener('click', (event) => onTap(post.voice, 'naanum', event.currentTarget));

    post.progress = () => {
      const here = playing === post.voice.id && audio.duration;
      const heard = here ? Math.min(1, audio.currentTime / audio.duration) : 0, said = wordsSaid(words, heard);
      part('.around').style.strokeDasharray = `${heard} 2`;
      part('.around').style.opacity = heard > 0 ? 1 : 0;
      item.classList.toggle('hearing', heard > 0 && !audio.ended);
      part('.said').querySelectorAll('span').forEach((word, i) => word.classList.toggle('lit', i < said));
    };
    post.draw = () => {
      const { voice: now, original } = post, { clip } = now, reader = language(), own = now.language === reader;
      const on = playing === now.id && !audio.paused, open = heardOf.has(now.id);
      item.classList.toggle('open', open);
      text('.name', now.nickname);
      text('.speaks', about('speaks', now.language, reader));
      text('.sampled', now.is_sample && say('sample'));
      part('[data-do="responded"]').hidden = Boolean(now.to); // people respond to the first voice, not to each other's responses
      text('.answered', now.to ? now.to.id !== under() && say('response_to', { name: now.to.nickname }) : now.answers !== topic() && isQuestion(now.answers) && say(`q_${now.answers}`));
      const shown = clip.caption ?? clip.original;
      write(shown?.text ?? '', clip.caption ? reader : now.language);
      text('.labels', [
        clip.computer_voice && say(now.is_sample ? 'computer_voice' : 'computer_voice_real'),
        clip.caption?.automatic && !own && translatedNote(now.language, reader, reader),
        clip.beeped && say(clip.computer_voice ? 'left_out' : 'beeped'), clip.caption?.softened && say('softened'),
        clip.untranslated && say('no_caption'), open && say('feed_note').replace(/[.।]$/, ''),
      ].filter(Boolean).join('. '));
      text('.show', (open || !clip.caption) && !own && !clip.untranslated && (clip.caption ? (original ? say('hide_original') : about('show', now.language, reader)) : about('show', reader, reader)));
      part('.show').disabled = fetching.has(now.id);
      text('.first-words', original && !own && clip.caption && clip.original?.text, now.language);
      text('.law', now.theme === 'legal' && say('legal_note'));
      part('.law-call').hidden = now.theme !== 'legal';
      part('.law-call').textContent = say('legal_help');
      text('.post-help', now.show_help && say('help'));
      part('.sign path').setAttribute('d', on ? PAUSE : PLAY);
      part('.round-play').setAttribute('aria-label', `${on ? say('pause') : say('listen')}: ${now.nickname}`);
      part('.heard b').textContent = now.heard || '';
      part('.heard').title = now.heard ? say('heard_by', { count: now.heard }) : say('first_listener');
      part('.heard').setAttribute('aria-label', part('.heard').title);
      const answered = Math.min(now.responded, SHOWN);
      if (part('.nearby').childElementCount !== answered) {
        part('.nearby').replaceChildren(...Array.from({ length: answered }, (_, i) => {
          const dot = document.createElement('i');
          dot.dataset.colour = (now.id + i + 1) % FACES;
          dot.dataset.seat = i;
          return dot;
        }));
      }
      nameIcons(item, now, say, { few: true, busy: busy() });
      post.progress();
    };
    return post;
  }

  return {
    draw,
    pause,
    /** Plays one voice of a list that is on the page. */
    hear(holder, id) {
      const post = lists.get(holder)?.posts.find(({ voice }) => voice.id === id);
      if (post) play(post.voice, holder);
    },
    /** Posts are made again only when the list itself changes, so nobody loses their place or the voice they are hearing.
     * With a `last` part after them this is the main feed, whose line ends at the microphone. `first` comes before them. */
    list(holder, rows, last = null, first = null) {
      const key = rows.map((voice) => voice.id).join();
      let list = lists.get(holder);
      if (list?.key !== key) {
        if (playingIn === holder) stay();
        list = { key, posts: rows.map((voice, i) => make(voice, () => rows, i, holder)) };
        lists.get(holder)?.posts.forEach(({ item }) => { clearTimeout(seen.get(item)); watcher.unobserve(item); resized.unobserve(item); });
        lists.set(holder, list);
        if (list.posts.length) list.posts.at(-1).item.dataset.last = last ? 'mic' : 'yes';
        holder.replaceChildren(...(first ? [first] : []), ...list.posts.map((post) => post.item), ...(last ? [last] : []));
        list.posts.forEach(({ item }) => resized.observe(item));
        if (last) {
          holder.closest('main').scrollTop = 0;
          resized.unobserve(last);
          resized.observe(last); // it is drawn differently when nobody is above it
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
