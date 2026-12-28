"""Step 5. Which recording each sign comes from."""

import json, pathlib, re
S = pathlib.Path(__file__).parent / 'work'
R = S / 'raw'
B = {}
REN = {'big-large': 'BIG', 'small-little': 'SMALL', 'cell-phone': 'MOBILE PHONE', 'store-or-shop': 'SHOP', 'street-or-road': 'ROAD', 'you-plural': 'YOU ALL', 'fall': 'AUTUMN', 't-shirt': 'T-SHIRT', 'plane': 'AEROPLANE', 'television': 'TV', 'pant': 'PANTS', 'clothing': 'CLOTHES', 'photograph': 'PHOTO', 'alright': 'ALL RIGHT', 'colour': 'COLOUR', 'cool': 'COOL'}
SKIP = {'race-ethnicity', 'extra', 'secretary', 'pleased'}
HINT = {'LIGHT': 'not heavy', 'MEAN': 'unkind', 'HARD': 'not soft', 'SPRING': 'season', 'SECOND': 'of time', 'PATIENT': 'sick person', 'BANK': 'for money', 'RING': 'for a finger', 'FAN': 'machine', 'LETTER': 'post', 'ORANGE': 'colour', 'SHORT': 'not long', 'OLD': 'not new', 'SIGN': 'signature or mark', 'PARK': 'garden', 'GROUND': 'open field', 'COOL': 'a bit cold', 'HOT': 'very warm', 'SUIT': 'clothes', 'PAGE': 'of a book', 'BILL': 'to pay', 'DREAM': 'while sleeping', 'PLAYER': 'in sport', 'SCREEN': 'of a device', 'LOW': 'not high', 'RIGHT': '', 'DEEP': 'far down', 'FLAT': 'level', 'TIGHT': 'not loose', 'RICH': 'has money', 'POOR': 'has little money', 'JOB': 'paid work', 'IT': '', 'HE': '', 'SHE': '', 'THEY': '', 'FAST': 'quick', 'WATCH': '', 'KEY': 'for a lock', 'CARD': '', 'POCKET': 'of clothes', 'FINE': 'well', 'FREE': 'has time', 'KIND': 'good to others', 'LIKE': 'to enjoy or be fond of', 'LEAVE': 'go away', 'MEET': '', 'STOP': '', 'WELCOME': 'greeting', 'LOVE': '', 'SO MUCH': '', 'POWER': '', 'I': 'also: me, my, mine', 'YOU': 'also: your', 'HE': 'also: him, his', 'SHE': 'also: her', 'WE': 'also: us, our', 'THEY': 'also: them, their', 'AFRAID': 'scared', 'CRY': '', 'HURT': 'pain', 'HIDE': '', 'PREPARE': '', 'SERVE': 'food', 'POUR': '', 'NAME': '', 'STUDY': 'also: learn, read', 'WORK': '', 'TELL': 'also: say', 'HAPPENED': '', 'DISAPPOINTED': '', 'DILEMMA': 'cannot decide'}

def add(name, file, **k):
    if name not in B and (R / file).exists():
        B[name] = dict(file=file, **k)
for f in sorted((R / 'include').iterdir()):
    if f.suffix == '.part' or f.stem in SKIP:
        continue
    add(REN.get(f.stem, f.stem.replace('-', ' ').upper()), str(f.relative_to(R)), src='INCLUDE')
AM = {'16-eat': 'EAT', '24-help': 'HELP', '30-sleep': 'SLEEP', '31-sit': 'SIT', '33-stand': 'STAND', '34-stop': 'STOP', '36-study': 'STUDY', '42-work': 'WORK', '46-write': 'WRITE', '32-sorry': 'SORRY', '18-drinking': 'DRINK', '26-name': 'NAME', '41-welcome': 'WELCOME', '28-music': 'MUSIC', '29-nose': 'NOSE', '45-hand': 'HAND', '44-teeth': 'TEETH', '47-umberlla': 'UMBRELLA', '50-power': 'POWER', '13-angry': 'ANGRY'}
for d, n in AM.items():
    for f in (R / 'amrita' / d).glob('0.*'):
        add(n, str(f.relative_to(R)), src='Amrita SLR')
CS = {'a-lot': 'A LOT', 'crying': 'CRY', 'don-t-care': 'NOT CARE', 'happened': 'HAPPENED', 'hello-hi': None, 'hiding': 'HIDE', 'i-me-mine-my': None, 'kind': 'KIND', 'like-love': 'LOVE', 'old-age': 'AGE', 'on-the-way': 'ON THE WAY', 'sitting': None, 'slower': None, 'some-how': 'SOMEHOW', 'some-one': 'SOMEONE', 'thank': None, 'college-school': 'COLLEGE', 'congratulations': 'CONGRATULATIONS', 'things': 'THING', 'softly': 'SOFTLY', 'had': 'FINISH', 'mean-it': None, 'phone': None, 'you': None}
M = json.loads((S / 'match.json').read_text()) if (S / 'match.json').exists() else {}
for d in sorted((R / 'csltr/frames-word-level').iterdir()):
    n = CS.get(d.name, d.name.replace('-', ' ').upper())
    if not n or n in B:
        continue
    hit = sorted((m for m in M.get(d.name, []) if m[1] > 0.985), key=lambda m: -m[1])
    use = {'NOT': 'do-not-hurt-me'}.get(n)
    hit = [h for h in hit if not use or use in h[2]] or hit
    if hit:
        B[n] = dict(file=hit[0][2], at=round(hit[0][3], 2), src='ISL-CSLTR', others=[[h[2], round(h[3], 2)] for h in hit[1:6]])
    else:
        p = sorted(d.glob('*.*'))
        if p:
            B[n] = dict(file=str(p[0].relative_to(R)), src='ISL-CSLTR', still=True)
add('WHY', 'csltr/videos-sentence-level/why-are-you-disappointed/0.mp4', src='ISL-CSLTR', at=3.0)
DROPS = {'ROOM', 'APPRECIATE', 'CLASS', 'PLACE', 'DO', 'THAT', 'THING', 'SURE', 'SOMEHOW', 'SOFTLY', 'FROM', 'COLLEGE', 'PLEASE', 'SERVE', 'FEVER'}
for n in DROPS:
    B.pop(n, None)
PH = {'help-me': 'HELP ME', 'do-not-worry': 'DO NOT WORRY', 'i-am-tired': 'I AM TIRED', 'what-happened': 'WHAT HAPPENED', 'nice-to-meet-you': 'NICE TO MEET YOU', 'thank-you-so-much': 'THANK YOU SO MUCH', 'take-care-of-yourself': 'TAKE CARE OF YOURSELF', 'you-can-do-it': 'YOU CAN DO IT', 'we-are-all-with-you': 'WE ARE ALL WITH YOU', 'how-can-i-help-you': 'HOW CAN I HELP YOU', 'i-am-so-sorry-to-hear-that': 'I AM SO SORRY TO HEAR THAT', 'i-am-afraid-of-that': 'I AM AFRAID OF THAT', 'i-am-very-happy': 'I AM VERY HAPPY', 'i-do-not-like-it': 'I DO NOT LIKE IT', 'i-need-water': 'I NEED WATER', 'i-am-hungry': 'I AM HUNGRY', 'i-got-hurt': 'I GOT HURT', 'where-are-you-from': 'WHERE ARE YOU FROM', 'what-do-you-want-to-become': 'WHAT DO YOU WANT TO BECOME', 'what-are-you-doing': 'WHAT ARE YOU DOING', 'what-do-you-think': 'WHAT DO YOU THINK', 'tell-me-truth': 'TELL ME THE TRUTH', 'try-to-understand': 'TRY TO UNDERSTAND', 'you-are-good': 'YOU ARE GOOD', 'i-am-crying': 'I AM CRYING', 'i-am-suffering-from-fever': 'I HAVE A FEVER', 'who-are-you': 'WHO ARE YOU', 'what-is-your-phone-number': 'WHAT IS YOUR PHONE NUMBER', 'i-really-appreciate-it': 'I REALLY APPRECIATE IT', 'i-enjoyed-a-lot': 'I ENJOYED A LOT', 'do-not-take-it-to-the-heart': 'DO NOT TAKE IT TO HEART', 'i-am-feeling-bored': 'I AM BORED', 'i-do-not-agree': 'I DO NOT AGREE', 'i-am-not-really-sure': 'I AM NOT SURE', 'this-place-is-beautiful': 'THIS PLACE IS BEAUTIFUL', 'i-promise': 'I PROMISE', 'let-him-take-time': 'LET HIM TAKE TIME', 'shall-we-go-outside': 'SHALL WE GO OUTSIDE', 'why-are-you-crying': 'WHY ARE YOU CRYING', 'why-are-you-angry': 'WHY ARE YOU ANGRY', 'how-are-things': 'HOW ARE THINGS', 'i-am-really-grateful': 'I AM REALLY GRATEFUL'}
V = R / 'csltr/videos-sentence-level'
for d, n in PH.items():
    for f in sorted((V / d).glob('*.*'))[:1] if (V / d).exists() else ():
        add(n, str(f.relative_to(R)), src='ISL-CSLTR', phrase=True)
for i in range(1, 11):
    for f in list((R / 'islan/numbers' / str(i)).rglob('*.*'))[:1]:
        add(str(i), str(f.relative_to(R)), src='ISLAN', still=True)
L = {}
for d in sorted((R / 'islan/alphabets/double-handed').iterdir()):
    for f in list(d.glob('*.*'))[:1]:
        L[d.name.upper()] = dict(file=str(f.relative_to(R)), src='ISLAN', still=True)
for n in B:
    if HINT.get(n):
        B[n]['hint'] = HINT[n]
json.dump(dict(signs=B, letters=L), open(S / 'book.json', 'w'), indent=0)
import collections
print(len(B), 'signs', len(L), 'letters', collections.Counter(((b['src'], 'still' if b.get('still') else 'cut' if 'at' in b else 'phrase' if b.get('phrase') else 'video') for b in B.values())))
