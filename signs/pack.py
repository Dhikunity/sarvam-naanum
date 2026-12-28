"""Step 6. Every sign as frames, in naanum/static/signs.json and signs.bin."""

import sys, json, pickle, pathlib, numpy as np, hashlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from make import body, flat, used, S
from make import REST
ONLY = {'SISTER', 'BROTHER'}
RATE = 15
B = json.loads((S / 'book.json').read_text())
DROP = set(json.loads((pathlib.Path(__file__).parent / 'drop.json').read_text())) if (pathlib.Path(__file__).parent / 'drop.json').exists() else set()
CUT = json.loads((pathlib.Path(__file__).parent / 'cut.json').read_text()) if (pathlib.Path(__file__).parent / 'cut.json').exists() else {}
LET = json.loads((S / 'letters.json').read_text())
P = lambda f: S / 'points' / (f.replace('/', '__') + '.pkl')

def ends(b, ms, at):
    """The word around one moment of a sentence: out to where the hands are quickest on each side, at most .7 s away."""
    v = np.linalg.norm(np.gradient(b['rarm'][:, 3:5], axis=0), axis=1) + np.linalg.norm(np.gradient(b['larm'][:, 3:5], axis=0), axis=1)
    i = int(np.abs(ms - at * 1000).argmin())
    fps = 1000 / np.median(np.diff(ms))
    w = int(0.7 * fps)
    a = max(0, i - w)
    z = min(len(v) - 1, i + w)
    a = a + int(np.argmax(v[a:i - 2])) if i - 2 > a else a
    z = i + 2 + int(np.argmax(v[i + 2:z + 1])) if z > i + 2 else z
    return (max(0, min(a, i - int(0.25 * fps))), min(len(v) - 1, max(z, i + int(0.25 * fps))))

def take(name, e):
    if e['src'] == 'ISLAN':
        return (np.array(LET[name])[None], dict(hands=1.0, sec=0, a=0, z=0)) if name in LET else None
    p = P(e['file'])
    if not p.exists():
        return None
    fr = [f for f in pickle.loads(p.read_bytes()) if f['pose'] is not None]
    b = body(fr) if fr else None
    if b is None:
        return None
    if name in ONLY:
        k = 66
        b['larm'][:] = np.array(REST[66:72])
        b['lhand'][:] = np.array(REST[72:132])
        b['lgone'][:] = True
    f = flat(b)
    ms = np.array([x['ms'] for x in fr], float)
    if e.get('still') or len(f) < 4:
        return (f[:1], dict(hands=float(max(b['rok'].mean(), b['lok'].mean())), sec=0, a=0, z=0))
    a, z = used(b)
    if 'at' in e:
        a, z = ends(b, ms, e['at'])
    if name in CUT:
        a, z = [int(np.abs(ms - t * 1000).argmin()) for t in CUT[name]]
    n = max(2, int(round((ms[z] - ms[a]) / 1000 * RATE)) + 1)
    t = np.linspace(ms[a], ms[z], n)
    g = np.stack([np.interp(t, ms, f[:, k]) for k in range(145)], 1)
    up = lambda s: (b[s + 'arm'][a:z + 1, 4] > -1.05) & ~b[s + 'gone'][a:z + 1]
    seen = [float(b[s + 'ok'][a:z + 1][up(s)].mean()) if up(s).any() else None for s in 'rl']
    return (g, dict(hands=min([x for x in seen if x is not None], default=0), sec=round((ms[z] - ms[a]) / 1000, 2), a=ms[a] / 1000, z=ms[z] / 1000))
ARM = list(range(0, 6)) + list(range(66, 72))
OTH = [i for i in range(145) if i not in ARM]

def main():
    out = dict(rate=RATE, signs={}, letters={})
    blob = bytearray()
    info = {}

    def put(g):
        at = len(blob)
        blob.extend(np.clip(np.round(g[:, ARM] * 1000), -32767, 32767).astype('<i2').tobytes())
        blob.extend(np.clip(np.round(g[:, OTH] * 100), -127, 127).astype('i1').tobytes())
        if len(blob) % 2:
            blob.append(0)
        return dict(at=at, frames=len(g))
    rest = np.array(json.loads((pathlib.Path(__file__).parent / 'rest.json').read_text()))[None]
    out['rest'] = put(rest)
    for kind in ('signs', 'letters'):
        for n, e in sorted(B[kind].items()):
            if n in DROP:
                continue
            r = take(n, e)
            if r is None:
                info[n] = None
                continue
            out[kind][n] = put(r[0]) | ({'hint': e['hint']} if e.get('hint') else {})
            info[n] = r[1] | dict(src=e['src'], file=e['file'], still=bool(e.get('still')))
    out['version'] = hashlib.sha256(blob + json.dumps(out, sort_keys=True).encode()).hexdigest()[:10]
    d = pathlib.Path(__file__).parent.parent / 'naanum/static'
    (d / 'signs.bin').write_bytes(blob)
    (d / 'signs.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    (S / 'info.json').write_text(json.dumps(info, indent=0))
    ok = {k: v for k, v in info.items() if v}
    print(len(out['signs']), 'signs', len(out['letters']), 'letters', round(len(blob) / 1000000.0, 2), 'MB; not read yet:', [k for k, v in info.items() if not v])
    print('few hands:', {k: round(v['hands'], 2) for k, v in ok.items() if v['hands'] < 0.6})
    print('long or short:', {k: v['sec'] for k, v in ok.items() if not v['still'] and (not 0.5 <= v['sec'] <= 3)})
if __name__ == '__main__':
    main()
