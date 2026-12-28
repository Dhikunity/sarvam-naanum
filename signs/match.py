"""Step 3. Finds which moment of which sentence video each word photo was taken from, so that the word can be a movement and not a still."""

import sys, pathlib, json, numpy as np, cv2, re
from concurrent.futures import ProcessPoolExecutor
S = pathlib.Path(__file__).parent / 'work'
C = S / 'raw/csltr'

def small(f):
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    g = cv2.resize(g, (64, 36) if w > h else (36, 64), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
    g -= g.mean()
    return (g / (np.linalg.norm(g) + 1e-06), w > h)

def video(p):
    c = cv2.VideoCapture(str(p))
    fps = c.get(cv2.CAP_PROP_FPS) or 25
    a = []
    wide = True
    while True:
        ok, f = c.read()
        if not ok:
            break
        v, wide = small(f)
        a.append(v)
    return (str(p.relative_to(S / 'raw')), fps, wide, np.array(a))
if __name__ == '__main__':
    vs = sorted((C / 'videos-sentence-level').rglob('*.mp4'))
    out = {}
    with ProcessPoolExecutor(6) as ex:
        V = list(ex.map(video, vs))
    ph = []
    for p in sorted((C / 'frames-word-level').rglob('*.*')):
        im = cv2.imread(str(p))
        if im is not None:
            ph.append((p, *small(im)))
    for p, v, wide in ph:
        best = (-1,)
        for name, fps, w, a in V:
            if w != wide or not len(a):
                continue
            s = a @ v
            i = int(s.argmax())
            if s[i] > best[0]:
                best = (float(s[i]), name, i / fps, len(a) / fps)
        out.setdefault(p.parent.name, []).append((p.name,) + best)
    json.dump(out, open(S / 'match.json', 'w'), indent=0)
    sc = np.array([b[1] for v in out.values() for b in v])
    print(len(V), 'videos', len(ph), 'photos; over .995:', (sc > 0.995).sum(), '.99:', (sc > 0.99).sum(), '.98:', (sc > 0.98).sum())
    print(sum((any((b[1] > 0.99 for b in v)) for v in out.values())), 'words with a moment of', len(out))
    print({k: sum((b[1] > 0.99 for b in v)) for k, v in out.items()})
