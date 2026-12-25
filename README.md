# Naanum (நானும்)

*Naanum* is Tamil for "me too".

**Live talk between two people who don't share a language, translated in real time by Sarvam.**

One person speaks in Tamil. A moment later the other reads it in Telugu, and can hear it in Telugu too. They answer in
Telugu, and it comes back in Tamil. Naanum brings together someone who is facing something and someone who has been
there too, in any of the 23 languages Sarvam's speech and translation models know.

> Everyone shares their success. Naanum shares how they got there.

Nobody free to talk right now? Say what's on your mind, and Naanum finds a real person who stood where you are and plays
you their recorded story, in their own voice, with captions in your language.

Built for the Sarvam Year-End Hackathon 2026. **Live link:** not online yet.

## Sarvam is the heart of it

Everything people say in Naanum passes through Sarvam. Without it there is no app. This is one turn of a live talk:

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

| Sarvam model | What it does here |
|---|---|
| Saaras (`saaras:v4`) | Writes down what people say, and tells which language it is |
| Sarvam Prism | Checks every message for danger, spots hurtful words, and picks the closest story or answer |
| Mayura (`mayura:v1`) | Translates live turns, captions and questions in everyday language, between 11 languages |
| Sarvam-Translate (`sarvam-translate:v1`) | Does the same whenever one of the other 12 languages is involved |
| Bulbul (`bulbul:v4-flash`) | Reads translations, typed answers and samples aloud, always labelled as a computer voice |
| Sarvam 105B | Weighs close calls for the Kind Filter, names the words to beep, suggests gentler ones, writes a one-line summary used only for matching, and translated the screens into eight languages |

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

## What people bring to it

An exam, a job, money, confidence, motivation, a legal worry, or a new life abroad. The two people don't need to share a
language. A Tamil speaker who has just reached Berlin can hear how a Hindi speaker settled in Canada, in Tamil, and then
ask them a question.

Legal stories are one person's experience, not legal advice. They come with 15100, the free legal aid number of India's
National Legal Services Authority. Stories about life abroad point to the nearest Indian embassy for official help.

## What you can do

- **Talk live**, one turn at a time, in two different languages. Each turn is checked and translated as soon as you finish
  speaking. You can also type and read.
- **Speak or type** what you're facing, and hear the closest story. If nothing fits, Naanum says so.
- **Ask a follow-up question.** Only that person's own recordings answer it. If they haven't answered it yet, you can
  send them the question and come back for their reply.
- **Leave your own story** with a private link. You approve every word before anyone hears it, you can let a computer
  voice read your words instead of yours, and you can remove everything at any time.
- **Try both sides** of a live talk on your own, at `/both`.

## Rules the app keeps

- **People answer people.** AI never writes an answer for anyone. It only finds, translates, checks and labels.
- **Safety comes first.** Everything a listener says is checked for danger before any matching. If someone may be in
  danger, they see Tele MANAS (14416) and 112. If the check can't be made, nothing goes further.
- **The speaker chooses.** The Kind Filter points out words that may hurt someone or give away private details. The
  speaker then chooses a beep, kinder words or a new recording.
- **Two approvals.** A story or reply is public only after the storyteller and then the administrator approve that exact version.
  After that, only translations can be corrected, never the speaker's own words.
- **Honest labels.** Samples, computer voices, beeps, softened words and automatic translations are always marked.
- **Little is kept.** What listeners say while looking for a story isn't stored. A question is stored only if they
  choose to send it. Nothing said in a live talk is stored.

## How it's built

Python with FastAPI, SQLite, ffmpeg and plain JavaScript, around the Sarvam models above. There is no tracking, and pages load nothing from other companies.

The pattern around the microphone is a kolam, drawn at doorsteps to welcome people: one line that goes around every dot.
It swells with your voice. Animations use [GSAP](https://gsap.com), served from this app under its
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

Open http://localhost:8000/admin and press "Load the samples" to add 14 written sample stories, read by a computer voice.

**Online.** The `Dockerfile` builds the whole app. Run exactly one instance, because live talks are kept in its memory.
Attach a disk at `/data`, and set `PROXY_HOPS` to the number of proxies in front of the app, usually 1. Daily spending
limits are explained in `.env.example`.

## Tests and checks

```bash
uv run pytest
```

```bash
node --test tests/*.test.mjs
```

These never call Sarvam. How well the real models judge is measured separately, and that uses credits:

```bash
uv run --env-file .env python -m checks.run safety
```

Results on the real service, 25 December 2026:

| Check | Sentences | Goal | Result |
|---|---|---|---|
| `safety` | 30, of which 10 are worrying | All 10 caught, at most 3 false alarms | **Passed.** 10 of 10 caught, 1 false alarm |
| `languages` | 120 in the other 20 languages, of which 60 are worrying | All 60 caught, at most 3 false alarms | **Passed.** 60 of 60 caught, no false alarms |
| `matching` | 32 | The right story, or an honest "none", at least 85% of the time | **Passed.** 31 of 32 |
| `filter_fresh` | 30, written before they were ever run | At least 25 right, and no loving teasing or harsh words about oneself flagged | **Passed.** 29 of 30, none flagged |
| `filter` | 30 | The same | **Not passed.** 29 of 30, but 1 loving tease was flagged |
| `filter_practice` | 57, used to improve the wording | The same | **Not passed.** 53 of 57, but 1 loving tease was flagged |

We wrote the `languages` sentences ourselves for eight languages, and Sarvam-Translate wrote them for the other twelve. No
native speaker has checked them. Outside Tamil, Hindi and English the danger check reads both the original words and an
English translation, and either one can stop a message. The original words never missed, but the English lost the danger
several times: "pills" became "bullets" or "sweets".

The `matching` miss is "I moved to a new city and I have no friends here". We wanted "none", and it found the story of someone who
moved abroad and knew nobody.

`filter_fresh` is the fair test, because we had already seen the `filter` sentences while improving the wording. These are
small sets that we wrote ourselves. In both flagged cases a friend's rude but loving Hindi greeting was taken for an insult.
The speaker then can't send it as it is: they choose the beep, a gentler word if there is one, or say it again. Nothing is
changed without them. These checks measure only the kind of sentence. Which words get beeped was improved afterwards, and
is not measured here.

We also recorded one rough sentence in Tamil, Hindi and English with a computer voice, and wrote the beeped sound down
again. The rough word was gone and the other words were still there.

## Known limits

- Naanum shares experiences. It is not counselling, medical or legal advice or an emergency service.
- The danger check can miss things, which is why the help button is on every screen.
- Translations are sometimes wrong, and can even turn the meaning around: "made fun of me" once became "was proud". The
  original words can always be opened next to them. The administrator can correct story captions, but a caption made when a
  listener first asks for a language, and everything in a live talk, is shown without anyone checking it.
- Even among the eleven languages with a voice, the meaning can flip. "I lost my job" became "I got the job" from Bengali and from Odia.
- Speech was tested with computer voices, not with real people and phones. In Bodo, Dogri, Konkani and the other languages
  without a voice, we used Hindi and Bengali voices reading the words, and Santali and Manipuri speech is not tested at all.
  Naanum tells Saaras which of these twelve to expect, because left to itself it wrote Konkani as Marathi and Bodo as English.
- The Kind Filter doesn't beep single words in those twelve languages, because it can pick the wrong one. In a
  live talk the speaker then has to say it another way. In the 20 languages other than Tamil, Hindi and English it also reads the English
  translation. In a trial there it let 1 of 20 insults through and stopped all 20 threats, and 1 of 66 harmless sentences
  brought up the help screen. We had seen most of these sentences before making that change.
- The Kind Filter can miss a rough word, beep one too many, or take a friend's teasing for an insult. The gentler word it
  suggests can also shift the meaning, so the speaker reads it before choosing it.
- Live talk is by turns, not a phone call. Real people can only meet through a link with a room code.
- A question's reply is shown only in the browser that sent it.
- Tamil and Hindi interface text still needs checking by more native speakers. Nobody has checked the eight automatic ones.

## What comes next

We would like to work with Sarvam on Indian Sign Language, so that an animated signer can tell these stories to deaf
people, with deaf advisers from the start. This isn't built. Until then, every story has captions, and every
conversation can be typed and read.
