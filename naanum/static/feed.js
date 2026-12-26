// The feed: short voices to play and read right in the list, with an icon for everything someone can do with one.

import { about, isQuestion, t, translatedNote } from './i18n.js';
import { htmlLang } from './languages.js';

const PLAY = 'M8 5v14l11.5-7z', PAUSE = 'M7 5h3.6v14H7zM13.4 5H17v14h-3.6z';
const FACES = 5; // colours in style.css

/** `language` is the reader's. `call` asks the server. The rest is what the page does when someone taps. */
export function createFeed({ audio, language, call, busy, topic, copied, onPlay, onTap, onOpen, onSend, onHelp, onProblem }) {
  const lists = new Map(); // each list on the page, and the posts drawn in it
  let playing = null;      // the id of the voice in the player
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

  function play(voice) {
    if (playing === voice.id && !audio.paused) return audio.pause();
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

  function make(voice, rows) {
    const item = document.getElementById('post').content.firstElementChild.cloneNode(true);
    const part = (name) => item.querySelector(name);
    const text = (name, words, lang) => {
      const place = part(name);
      if (place.textContent !== (words || '')) place.textContent = words || '';
      place.hidden = !words;
      if (lang) place.lang = htmlLang(lang);
    };
    const post = { voice, item, original: false };
    part('.face').dataset.colour = voice.id % FACES;
    part('.face').textContent = [...voice.nickname][0].toUpperCase();
    part('.round-play').addEventListener('click', () => play(post.voice));
    part('.show').addEventListener('click', () => { if (post.voice.clip.caption) { post.original = !post.original; post.draw(); } else translate(post.voice); });
    part('.post-help').addEventListener('click', onHelp);
    part('[data-do="send"]').addEventListener('click', () => onSend(post.voice));
    part('[data-do="ask"]').addEventListener('click', () => onOpen(post.voice, rows()));
    for (const kind of ['naanum', 'reposted', 'saved']) part(`[data-do="${kind}"]`).addEventListener('click', (event) => onTap(post.voice, kind, event.currentTarget));

    post.progress = () => {
      const here = playing === post.voice.id && audio.duration;
      part('.track i').style.width = `${here ? Math.min(100, (audio.currentTime / audio.duration) * 100) : 0}%`;
    };
    post.draw = () => {
      const { voice: now, original } = post, { clip } = now, reader = language(), own = now.language === reader;
      const on = playing === now.id && !audio.paused;
      text('.name', now.nickname);
      text('.speaks', about('speaks', now.language, reader));
      text('.sampled', now.is_sample && say('sample'));
      text('.answered', now.answers !== topic() && isQuestion(now.answers) && say(`q_${now.answers}`));
      const shown = clip.caption ?? clip.original;
      text('.said', shown?.text, clip.caption ? reader : now.language);
      text('.labels', [
        clip.computer_voice && say(now.is_sample ? 'computer_voice' : 'computer_voice_real'),
        clip.caption?.automatic && !own && translatedNote(now.language, reader, reader),
        clip.beeped && say(clip.computer_voice ? 'left_out' : 'beeped'), clip.caption?.softened && say('softened'),
        clip.untranslated && say('no_caption'),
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
      const names = { naanum: 'say_naanum', reposted: now.mine.includes('reposted') ? 'reposted' : 'repost', saved: now.mine.includes('saved') ? 'saved' : 'save', send: 'send_on', ask: 'open_voice' };
      for (const button of item.querySelectorAll('[data-do]')) {
        const kind = button.dataset.do;
        button.setAttribute('aria-label', [say(names[kind], { name: now.nickname }), now[kind] > 0 && now[kind]].filter(Boolean).join(', '));
        button.title = say(names[kind], { name: now.nickname });
        if (!['send', 'ask'].includes(kind)) button.setAttribute('aria-pressed', now.mine.includes(kind));
        button.disabled = busy();
        const count = button.querySelector('b');
        if (count) count.textContent = [kind === 'naanum' && say('naanum_word'), now[kind] || ''].filter(Boolean).join(' ');
      }
      post.progress();
    };
    return post;
  }

  return {
    draw,
    pause: () => audio.pause(),
    /** Posts are made again only when the list itself changes, so nobody loses their place or the voice they are hearing. */
    list(holder, rows) {
      const key = rows.map((voice) => voice.id).join();
      let list = lists.get(holder);
      if (list?.key !== key) {
        list = { key, posts: rows.map((voice) => make(voice, () => rows)) };
        lists.get(holder)?.posts.forEach(({ item }) => { clearTimeout(seen.get(item)); watcher.unobserve(item); });
        lists.set(holder, list);
        holder.replaceChildren(...list.posts.map((post) => post.item));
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
