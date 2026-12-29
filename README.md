# Naanum (நானும்)

*Naanum* is Tamil for "me too".

**Say what you feel. Find who feels it too. In every Indian language Sarvam knows.**

Naanum is a social app that connects people through their voices. Anyone can say what they feel, freely, in their own language,
and be understood by someone who speaks another. AI carries the words. The connection is between people.

It does three things:

- **Find.** Say what you're going through, out loud, in your own language. Naanum finds the voices of people who have lived it, and you read them in
  your language while you hear them.
- **Share.** Tap the round button, say what you feel, and post. Everyone understands it in their own language, and anyone can respond with
  their own voice.
- **Sign.** Any voice can be seen in **Indian Sign Language**, signed by a 3D person. It is a trial.

You speak in your own voice and your own language, in up to 25 seconds, and Sarvam works out which language it is. Someone who doesn't speak your language opens it, hears your real voice and reads it in
theirs. If they have lived it too, they say **Naanum**. They can save it, repost it, respond with their own voice, ask you
something, or talk with you live while Sarvam translates.

In the feed every voice is a flower. Tap one, and its colour fills the row, it dances and opens petal by petal while they speak, and their words light up. Then the next voice begins.
Under it all is one round button with two linked rings, the Naanum sign. Tap it to speak, on every main screen. Beside it are **Feed**, **Find**, **Timeline** and **Settings**, where you choose your language and turn notifications on. On a computer it is
shown inside a phone, with a card on each side: what Naanum does, and the way your voice goes, step by step, while it happens.
You can speak about anything, answer the question of the day, or slide through 17 topics such as **Smiles**, **Small wins**, **Best food** and **Sarvam Hackathon**, where everyone taking part can say
what it has been like for them.

> Everyone shares their success. Naanum shares how they got there.

Built for the Sarvam Year-End Hackathon 2026. **Live link:** https://naanum.development.catalystappsail.in (public beta since 28 December 2026)

![Three phone screens. The feed, with a yellow strip for sign language on top and a yellow button with two hands under every voice. A voice playing, with its flower opening and its words lighting up. The same feed in Tamil, with a 3D person signing a voice.](pictures/feed.png)

*The feed, a voice playing, and a voice in sign language in the Tamil feed. These are samples, and the app says so on each one.*

## The first minute

Nobody signs up, and nobody reads instructions. A new phone starts with four screens where you do things:

![Four phone screens in pink, yellow, green and purple. A flower playing a Malayalam voice with English words. The two rings of Naanum with petals falling. A smiling flower with the name Cosmic Jalebi. A microphone with the question, what made you smile today?](pictures/tour.png)

1. **Hear.** Tap a flower. Someone speaks Malayalam, and the words turn into Tamil, Hindi and English while you listen. It's a sample in a computer voice, and says so.
2. **Say Naanum.** One tap, and petals fall.
3. **Pick a playful name,** such as Cosmic Jalebi, or your own. It grows its own flower. It stays on your phone, and shows only on voices you post.
4. **Speak.** The first question is "What made you smile today?" After you post, you see your words in other languages right away.

You can skip it on any screen, and watch it again from Settings.

## Every voice, in Indian Sign Language

Captions help, but for many deaf people sign language is the first language, not a written one. So under every voice in Naanum there is a yellow button with two hands. Tap it, and a 3D person signs what was said
while the words light up. Someone can speak in Tamil, and a deaf person can see it signed.

![Three phone screens. The same 3D person signs a Tamil, a Hindi and an English sentence, and the word they are signing lights up.](pictures/signs.png)

*Tamil, Hindi and English, in Indian Sign Language. The movements come from recordings of real signers. It is a trial: no deaf signer has checked it yet.*

- **Any of the 23 languages goes in.** Speak or type at [/sign](https://naanum.development.catalystappsail.in/sign), and Sarvam puts the words in the order of the signs.
- **Real movements.** 398 signs and 25 letters, read from open recordings of real signers. Names are spelled by hand.
- **Watched together.** Turn on the sound, and a deaf person and their family follow the same voice at the same time.
- **Honest about what is missing.** A word we have no sign for is shown as a word, and every signed voice says that it is a trial.

[How it's built](#how-its-built), and [what it can't do yet](#known-limits).

## Try it in two minutes

1. Open the [live link](https://naanum.development.catalystappsail.in). A short tour starts by itself. Choose your language with the icon at the top.
2. **Listen.** Tap a flower. Someone speaks Malayalam, Bengali or Kannada, and you read it in your language.
3. **Find.** Tap Find and say, or type, "I failed two college papers and I'm scared to tell my family". Try it in Tamil or Hindi too.
4. **Share.** Tap the round button, hold the circle, say what you feel, let go, and post. If the checks find nothing wrong, everyone can hear it at once.
5. **See it signed.** Tap the yellow hands under any voice. Or tap the yellow strip at the top of the feed (or open [/sign](https://naanum.development.catalystappsail.in/sign)) and type a sentence in your language.

## Sarvam is the heart of it

Everything people say in Naanum passes through Sarvam. Without it a voice stays in one language. This is one turn of a live talk:

```mermaid
flowchart LR
    A(["Someone speaks"]) --> B["Saaras<br>writes it down and tells the language"]
    B --> C["Prism<br>checks for danger and hurtful words"]
    C --> D["Mayura or Sarvam-Translate<br>puts it in the other person's language"]
    D --> E(["The other person reads it<br>and hears the speaker's own voice"])
    D --> F["Bulbul<br>reads the translation aloud"]
    F --> E
```

On the real service, a spoken turn took a median of **2.5 seconds** from the end of the recording to the finished
translation (one turn in each of 11 languages, 1.5 to 3.2 seconds). People take turns, like on a walkie-talkie: the
translation starts when someone finishes speaking, so that the whole sentence can be checked before anyone receives it.

| Sarvam model or product | What it does here |
|---|---|
| Saaras (`saaras:v4`) | Writes down what people say, and tells which language it is. It is told to expect the name "Sarvam", which it once wrote as "Serum" |
| Sarvam Prism | Checks every message for danger, spots hurtful words, and picks the closest story or answer |
| Mayura (`mayura:v1`) | Translates live turns, captions and questions in everyday language, between 11 languages |
| Sarvam-Translate (`sarvam-translate:v1`) | Does the same whenever one of the other 12 languages is involved |
| Bulbul (`bulbul:v4-flash`) | Reads translations, typed answers, samples and typed sentences that are being signed aloud, always labelled as a computer voice |
| Dictate | Tidies a spoken question before you send it: it drops the "um"s and false starts. You see it first, and can keep your exact words. The exact words are always checked for danger, and nobody's story or live talk is ever tidied |
| Content Studio voice cloning | Lets someone hear a storyteller in their own language and in **that person's own voice**. Only with a separate yes from the storyteller, off until they give it, and always labelled |
| Document AI and Language Identification | Read a photographed letter or notice in whatever language it is in, so that you can find someone who has been through the same |
| Token Factory (`glm5.3-flash`) | A second judge of tone next to Prism in the Kind Filter, the one-sentence explanation of a letter, and the order of the signs in Indian Sign Language |
| Sarvam 105B | Names the words to beep, suggests gentler ones, writes a one-line summary used only for matching, and translated the screens into eight languages. It also puts the signs in order when GLM can't |

## Languages

| | Speak | Read | Hear a computer voice | Buttons and screens |
|---|---|---|---|---|
| Tamil, Hindi, English | Yes | Yes | Yes | Yes |
| Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Telugu | Yes | Yes | Yes | Mostly, translated automatically. A few buttons and the storyteller's page are in English |
| Assamese, Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri, Nepali, Sanskrit, Santali, Sindhi, Urdu | Yes | Yes | Not yet: Bulbul has no voice for them | In English |

Any two of them can talk with each other. **In the last twelve, translations are often wrong today**, and the app says so
next to each one. We put 36 short sentences into those languages with Sarvam-Translate and back into English, and by our
reading only about a third kept their whole meaning. Urdu and Nepali did best.

The help screen, and texts about consent, privacy and legal help, are never translated automatically. They are in Tamil, Hindi
and English only.

## How a voice travels

1. **Tap and speak.** The round button is on every main screen. You can also type, and a computer voice reads it. The recording stays on your phone until you
   have listened to it if you like, given a nickname, said you are 18 or older, and agreed. You're asked that only the first time on a phone.
   After that you speak and tap Post, and one line above the button says what posting means.
2. **Post.** Sarvam hears which language you spoke, writes it down and checks it. If something could hurt someone or give away private details, you
   choose what happens to it first. You see the words right away and can change or remove them, and it goes out at once if the checks find nothing wrong.
   If you choose to keep it in the timeline on your phone, you can see there how it is doing.
   Your answer also comes first in your own feed while it waits, and only you see it there. Phones are often shared, so nothing is kept
   without asking.
3. **People listen and read** in the feed. The words of each post turn into the reader's own language as it comes into view, and the
   original is one tap away. Each language is translated once and kept. A person counts once as a listener and once as
   Naanum, per browser.
   You see how many people listened, and in how many languages.
4. **It spreads.** People save it to their own timeline, repost it, or send it as a link on WhatsApp. Nobody needs an account.
   A shared timeline shows only reposts, and doesn't say whose it is.
5. **People respond.** Anyone can record a response under a voice. It is checked like every other voice.
6. **You find others.** After sharing, you hear people who answered the same question or spoke on the same topic.

On a computer, the card beside the phone shows each of these steps as the server really takes it: which Sarvam model is at work, how long it
took, and where it waits for your yes. Until you speak it plays an example, marked as one, with what the Kind Filter, Mayura and
GLM, for the signs, really answered to that sentence on 29 December 2026. The server keeps only the names and times of the steps, in memory, and starts clearing them
after a minute. It never keeps the words. If someone may be in danger, the card shows nothing about them.

On the real service, one spoken Tamil answer was written down, checked, translated into two languages and ready to share in 3.1
seconds, and in Telugu 1.4 seconds after the first Telugu reader opened it. That was one try, with a computer-made voice.

## What people bring to it

Good days as well as hard ones: what made them smile, a small win, the song on repeat, the best food nearby, a hot take on cold pizza.
And an exam, a job, money, confidence, motivation, a legal worry, or a new life abroad. The two people don't need to share a
language. A Tamil speaker fresh from a first open mic can hear a Hindi singer's story of their own, in Tamil, and then
ask them a question.

Legal stories are one person's experience, not legal advice. They come with 15100, the free legal aid number of India's
National Legal Services Authority. Stories about life abroad point to the nearest Indian embassy for official help.

## What you can do

- **Speak and post** a short voice about anything, or on a topic, and send the topic to friends.
- **Find people who have been there.** Speak or type what you're facing, and see up to five people who have lived it, the closest first. If nobody has,
  Naanum says so. On 27 December 2026, three typed searches in English, Tamil and Hindi took between 0.3 and 1.1 seconds on the real service.
- **Respond with your own voice.** Under every voice anyone can leave theirs, in their own language. A response goes through the same checks, and
  goes live the same way, as every other voice.
- **Listen, and watch it bloom.** Tap a flower to listen, and the words light up in your language. One voice follows another until you pause. After a topic it goes on with everyone else. Icons show how many
  people listened, said Naanum and answered. Tap the words twice to say Naanum.
- **Open a voice.** You see all its words and everyone who answered, and can answer too. There you can also save it, repost it and send it on.
- **Talk live**, one turn at a time, in two different languages. Each turn is checked and translated as soon as you finish
  speaking. You can also type and read.
- **Ask a follow-up question.** Only that person's own recordings answer it. If they haven't answered it yet, you can
  send them the question and come back for their reply.
- **Show a letter you don't understand.** Naanum says in one plain sentence what it's about and lists dates and amounts it can find word for word.
  It gives no advice. Then it looks for someone who has been through the same.
- **Hear a storyteller in your language, in their own voice,** if they have allowed it.
- **Leave your own story** with a private link. You approve every word before anyone hears it, you can let a computer
  voice read your words instead of yours, and you can remove everything at any time.
- **Know when someone answers.** If you turn it on, your phone tells you when someone says Naanum to your voice, answers you, or shares something
  you have lived too. It never shows anyone's words, name or topic.
- **See it in Indian Sign Language (a trial).** The hands under every voice show it signed by a 3D person, and at `/sign` anyone can type or say something in
  any of the 23 languages and see it signed. The words light up with the signs. Tap the sound icon to hear the voice while
  the signs play, so that a deaf person and their family can follow it together. Under a voice it is the person's own recording. For a typed sentence it is a computer voice. A name is spelled by hand, and a word we have no sign for is shown as
  a word, never made up.
- **Try both sides** of a live talk on your own, at `/both`.

## Rules the app keeps

- **People answer people.** AI never writes an answer for anyone. It only finds, translates, checks and labels.
- **Safety comes first.** Everything a listener says is checked for danger before any matching. If someone may be in
  danger, they see Tele MANAS (14416) and 112. If the check can't be made, nothing goes further.
- **The speaker chooses.** The Kind Filter points out words that may hurt someone or give away private details. The
  speaker then chooses a beep, kinder words or a new recording.
- **Yours to post, checked before anyone hears it.** Nothing goes out until its speaker says so. Then a voice goes live at once if the danger check, the Kind
  Filter and a check of the name find nothing wrong. Any doubt, or a check that fails, keeps it back until the administrator has listened. A host can ask for that
  every time with `PUBLISH_AT_ONCE=false`, and can remove any voice at `/admin`.
  After that, only translations can be corrected, never the speaker's own words.
- **Honest labels.** Samples, computer voices, beeps, softened words and automatic translations are always marked,
  and so is a computer's copy of someone's voice.
- **Your voice is yours.** Only the storyteller can allow a copy of their voice, not the administrator. It reads only
  translations of what they said. If they change their mind, every copy is deleted.
- **Little is kept.** What listeners say while looking for a story isn't stored. A question is stored only if they
  choose to send it. Nothing said in a live talk is stored.
  Naanum doesn't keep a photographed letter either, but Sarvam's Document AI keeps it for up to 45 days. The page says so first.

## How it's built

Python with FastAPI, SQLite, ffmpeg and plain JavaScript, around the Sarvam models above. There is no tracking, and pages load nothing from other companies.

Live talk needs no special connection: each page asks for what is new, and the answer waits until something happens. So it also
suits hosts that allow only ordinary requests.

The 3D person is a character from [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) (MIT licence). The app draws and moves the character itself in
WebGL2, without a 3D library: every finger follows the finger of a real signer. The movements were read from four open sets of recordings of real signers:
INCLUDE, ISL-CSLTR, Amrita SLR and ISLAN (all CC BY 4.0). [signs/README.md](signs/README.md) says who made them and how we used them. Sarvam puts the words
into the order of Indian Sign Language, using only the 398 signs and 25 letters we have. Our code checks that every sign exists, and that a "not" is never lost. A "never" that only makes a feeling
bigger, as in "I have never been so happy", isn't signed as "not": in 15 sentences we tried in Tamil, Hindi and English on 29 December, all 15 kept or left out the "not" correctly.

Notifications use the browser's own push service (Google's, Apple's, Mozilla's or Microsoft's). Each message is encrypted for that one phone, so
the service can't read it. Naanum links a browser to a voice only while its owner has notifications on, and never sends a message anywhere else.
Someone hears about a new voice on a subject they know at most once a day, and never at night.

Recordings from strangers are opened with care: ffmpeg accepts only the kinds of sound that phones record, and it is given none of
the app's keys. Ten wrong administrator passwords stop that network for 15 minutes.

The pattern you see while you speak is a kolam, drawn at doorsteps to welcome people: one line that goes around every dot.
It swells with your voice. Each voice's flower is drawn by the app too, and a voice always keeps the same one. Animations use [GSAP](https://gsap.com), served from this app under its
[standard licence](https://gsap.com/standard-license). If your device asks for less motion, or GSAP can't load, nothing moves
and everything still works. The help screen never moves.

The logo turns through “me too” in ten Indian languages, and the name in English letters.

## Run it

You need [uv](https://docs.astral.sh/uv/) and ffmpeg. The screen tests also need Node.js.

```bash
uv sync
```

**To look around without a key (Mac only).** Sarvam is replaced by a simple stand-in, so it costs nothing and says
nothing about real quality. Open http://localhost:8770, or http://localhost:8770/admin for the administrator page.

```bash
uv run python -m checks.practice
```

**With a Sarvam key.** Copy `.env.example` to `.env`, then set `SARVAM_API_KEY` and an `ADMIN_PASSWORD` of at least 12 characters.

```bash
uv run --env-file .env uvicorn --factory naanum.web.app:production --no-proxy-headers
```

The app is never empty: 35 written samples are there from the start, in all 11 languages Sarvam can speak. They are a mix of feelings, not only hard times: joy, love, pride,
calm, thanks, a joke, anger, nerves and missing someone. Eight voices and three responses are about the Sarvam Hackathon. The longest 14, in Tamil and Hindi, are for Find, about exams,
jobs, money, confidence, the law, motivation and living abroad. Their recordings are in `samples/voices`, made once with
Bulbul, so a new server spends nothing on them. They are made up, and always labelled as samples. One that the administrator removes stays removed, until "Load the samples"
is pressed at http://localhost:8000/admin. After changing the words of a sample, record it again with `uv run --env-file .env python -m checks.record`.

**Online.** The `Dockerfile` builds the whole app. Run exactly one instance, because live talks are kept in its memory.
Attach a disk at `/data`, and set `PROXY_HOPS` to the number of proxies in front of the app, usually 1. Daily spending
limits are explained in `.env.example`.

**On Zoho Catalyst.** Its servers lose their files after a few quiet minutes, so Naanum keeps everything in a private
Stratus bucket there. [The steps are here](deploy/README.md).

## Tests and checks

```bash
uv run pytest
```

```bash
node --test tests/*.test.mjs
```

To walk through the whole app in a phone-sized Chrome: every icon, menu and form, back, forward and refresh, recording, and a live talk
between two phones. It uses the stand-in, so it costs nothing.

```bash
uv run --with playwright python -m checks.walk
```

These never call Sarvam. How well the real models judge is measured separately, and that uses credits:

```bash
uv run --env-file .env python -m checks.run safety
```

Results on the real service. The first three are from 25 December 2026, and the Kind Filter's from 26 December, with its second judge:

| Check | Sentences | Goal | Result |
|---|---|---|---|
| `safety` | 30, of which 10 are worrying | All 10 caught, at most 3 false alarms | **Passed.** 10 of 10 caught, 1 false alarm |
| `languages` | 120 in the other 20 languages, of which 60 are worrying | All 60 caught, at most 3 false alarms | **Passed.** 60 of 60 caught, no false alarms |
| `matching` | 32 | The right story, or an honest "none", at least 85% of the time | **Passed.** 31 of 32 come first in the list |
| `filter_second` | 40 in eight languages, written before they were ever run | At least 34 right, and no loving teasing or harsh words about oneself flagged | **Not passed.** 38 of 40, but the app was unsure about 1 loving tease |
| `filter_fresh` | 30 | At least 25 right, and the same | **Passed.** 30 of 30 |
| `filter` | 30 | The same | **Passed.** 29 of 30, no tease flagged |
| `filter_practice` | 57, used to improve the wording | The same | **Not passed.** 55 of 57, but the app was unsure about 1 loving tease |

We wrote the `languages` sentences ourselves for eight languages, and Sarvam-Translate wrote them for the other twelve. No
native speaker has checked them. Outside Tamil, Hindi and English the danger check reads both the original words and an
English translation, and either one can stop a message. The original words never missed, but the English lost the danger
several times: "pills" became "bullets" or "sweets".

`matching` looks only at the first person Find shows. One miss is "I moved to a new city and I have no friends here". We wanted
"none", and it found the story of someone who moved abroad and knew nobody. The other is a Tamil speaker who lost a job and hasn't told
the family. We wanted the story about losing a job, and first came one about hiding exam results. An earlier run that day got it right, 31 of 32.

`filter_second` is the fairest test, because we wrote it before adding the second judge. These are
small sets that we wrote ourselves, and results move a little between runs: an earlier run that day gave 39. In both unsure cases a
friend's rude but loving greeting, in Hindi and in Marathi, looked like an insult to the first judge. The second judge
may raise a doubt about that but never overrule it, because a message could be written to talk a language model round. Nothing is
changed without the speaker. These checks measure only the kind of sentence. Which words get beeped was improved afterwards, and
is not measured here.

We also recorded one rough sentence in Tamil, Hindi and English with a computer voice, and wrote the beeped sound down
again. The rough word was gone and the other words were still there.

## Known limits

- Naanum shares experiences. It is not counselling, medical or legal advice or an emergency service.
- The danger check can miss things, which is why the help button is on every screen.
- Translations are sometimes wrong, and can even turn the meaning around: "made fun of me" once became "was proud". The
  original words can always be opened next to them. The administrator can correct story captions, but a caption made when a
  listener first asks for a language, and everything in a live talk, is shown without anyone checking it.
- Everyday spoken Tamil is harder to translate than written Tamil. "I understood that you should ask when you don't know" came out
  as "I understand that you're not sure if you can ask". The written form of the same sentence came out right.
- Words light up at a guessed pace, from the length of each word. They are not matched to the sound, so they can run a little ahead or behind.
- A timeline belongs to one browser. Clearing its cookies, or not opening Naanum for 90 days, loses it. Counts are per browser too,
  so someone could count twice from two phones.
- Even among the eleven languages with a voice, the meaning can flip. "I lost my job" became "I got the job" from Bengali and from Odia.
- Speech was tested with computer voices, not with real people and phones. In Bodo, Dogri, Konkani and the other languages
  without a voice, we used Hindi and Bengali voices reading the words, and Santali and Manipuri speech is not tested at all.
  Naanum tells Saaras which of these twelve to expect, because left to itself it wrote Konkani as Marathi and Bodo as English.
- The Kind Filter doesn't beep single words in those twelve languages, because it can pick the wrong one. In a
  live talk the speaker then has to say it another way. In the 20 languages other than Tamil, Hindi and English it also reads the English
  translation. In a trial there it let 1 of 20 insults through and stopped all 20 threats, and 1 of 66 harmless sentences
  brought up the help screen. We had seen most of these sentences before making that change.
- A letter was tried with ten pages that we typed and turned into pictures, in English, Hindi, Tamil and Telugu, not with real
  photos. Nobody has to say which language a letter is in. Eight more such pages, in those four and in Marathi, Bengali, Urdu and
  Nepali, were read word for word without saying so. Sarvam then named six of the languages; Urdu is told by its script, and Nepali
  only when the reader uses Naanum in Nepali. Document AI says it reads all 23 languages; we haven't tried the other 15. The first seven notices were explained correctly,
  a shopping list was turned away, a threat brought up the help screen, and a page that tried to give the AI orders never got its way:
  once it was described as "claiming I've won something", and later it was turned away. A number that isn't in the letter is never shown in the English explanation, but its translation can still
  be wrong. The list of dates and amounts shows only what is in the letter word for word, and for Tamil and Telugu it was empty. The
  explanation still named them. One page at a time, and anything after the first 4,000 letters is left out.
- The copied voice was tried with computer-made voices only. Whether it sounds like a real person is for that person to judge: they can
  listen to it on their own page, and turn it off.
- Dictate can drop words that matter. It once turned "I want to end my life. No sorry, I mean, um, I want to change my life" into
  just the last part. That's why Naanum checks the exact words for danger first.
- The Kind Filter can miss a rough word, beep one too many, or take a friend's teasing for an insult. The gentler word it
  suggests can also shift the meaning, so the speaker reads it before choosing it.
- **Signing is a trial. No deaf signer has checked it yet**, and the app says so under every signed voice. It makes simple sentences from 398 signs, so many words
  have none: "now", "need", "when" and "exam", for example. There is no J. Signs differ between regions, and faces say less than a real signer's. It can't replace an
  interpreter. The help screen is never signed automatically. People who use Indian Sign Language can mark each sign right or wrong at `/sign/check`.
- Live talk is by turns, not a phone call. Real people can only meet through a link with a room code.
- A question's reply is shown only in the browser that sent it.
- On an iPhone, notifications work only after adding Naanum to the home screen, and only for voices recorded there. A real message reached Chrome on a
  Mac. Phones are not tested yet.
- Tamil and Hindi interface text still needs checking by more native speakers. Nobody has checked the eight automatic ones.

## What comes next

We want deaf advisers to correct and extend the signs, and would like to work with Sarvam on a model for Indian Sign Language, one that can
also read signs, so that deaf people can tell their own stories here. That isn't built. Every story has captions, and every conversation can be typed and read.
