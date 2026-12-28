"""Step 4. Letters and numbers, from the clearest of several photos."""

import sys, json, pathlib, os, numpy as np
from concurrent.futures import ProcessPoolExecutor
S = pathlib.Path(__file__).parent / 'work'
SW = 0.37
LEN = np.array([0.04, 0.042, 0.032, 0.027, 0.092, 0.041, 0.025, 0.022, 0.09, 0.046, 0.029, 0.023, 0.084, 0.043, 0.028, 0.023, 0.079, 0.034, 0.021, 0.021]) * 1.12 / SW
ONE = set('CLV') | {str(i) for i in range(1, 10)}
UP = [0, 5, 9, 13, 17]

def read(f):
    import cv2, mediapipe as mp
    H = read.__dict__.setdefault('H', None) or mp.solutions.hands.Hands(static_image_mode=True, max_num_hands=2, min_detection_confidence=0.25, model_complexity=1)
    read.H = H
    im = cv2.imread(str(f))
    best = []
    if im is None:
        return []
    k = 900 / max(im.shape[:2])
    im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    for t in [2, None] if im.shape[0] > im.shape[1] else [None]:
        q = im if t is None else cv2.rotate(im, t)
        r = H.process(cv2.cvtColor(q, cv2.COLOR_BGR2RGB))
        h, w = q.shape[:2]
        o = []
        for l, g, hd in zip(r.multi_hand_landmarks or [], r.multi_hand_world_landmarks or [], r.multi_handedness or []):
            o.append((hd.classification[0].label == 'Left', float(hd.classification[0].score), np.array([[a.x * w, -a.y * h, -a.z * w] for a in l.landmark]), np.array([[a.x, -a.y, -a.z] for a in g.landmark]), t))
        best.append(o)
    return best

def pose(name, hs):
    """(score, frame) of one photo. Lower is clearer."""
    rest = np.array(json.loads((pathlib.Path(__file__).parent / 'rest.json').read_text()))
    fr = rest.copy()
    fr[132:] = 0
    one = name in ONE
    hs = sorted(hs, key=lambda h: -h[1])[:1 if one else 2]
    if len(hs) < (1 if one else 2):
        return None
    err = 0
    made = []
    for right, sc, p, g, _ in hs:
        a = p[:, :2] - p[0, :2]
        b = g[:, :2] - g[0, :2]
        k = (a * b).sum() / max(1e-09, (b * b).sum())
        d = a / k
        err += np.abs(d - b).mean() / np.abs(b).mean() + (1 - sc)
        o = np.c_[d, (g - g[0])[:, 2]] / SW * 1.12
        made.append([right, p, o, k * SW / 1.12])
    if len(made) == 2:
        if np.linalg.norm(made[0][1][:, :2] - made[1][1][:, :2], axis=1).mean() < 0.35 * np.linalg.norm(made[0][1][9, :2] - made[0][1][0, :2]):
            return None
        if made[0][0] == made[1][0]:
            made.sort(key=lambda m: m[1][0, 0])
            made[0][0], made[1][0] = (True, False)
    elif not made[0][0]:
        made[0][1] = made[0][1] * [-1, 1, 1]
        made[0][2] = made[0][2] * [-1, 1, 1]
    if one:
        made[0][0] = True
    px = np.mean([m[3] for m in made])
    mid = np.mean([m[1][:, :2].mean(0) for m in made], 0)
    to = np.array([-0.42, -0.08]) if one else np.array([0, -0.4])
    wr = []
    for m in made:
        wr.append((m[1][0, :2] - mid) / px + to)
    z = [0.62] * len(made)
    if len(made) == 2:
        A, B = [m[2] + [*w, 0] for m, w in zip(made, wr)]
        D = np.linalg.norm(A[:, None, :2] - B[None, :, :2], axis=2)
        i, j = np.unravel_index(D.argmin(), D.shape)
        if D[i, j] < 0.14:
            g = np.clip((A[i, 2] - B[j, 2]) / 2, -0.25, 0.25)
            z = [0.62 - g + 0.03, 0.62 + g - 0.03]
    for m, w, zz in zip(made, wr, z):
        a = 0 if m[0] else 66
        fr[a + 3:a + 6] = [*w, zz]
        fr[a:a + 3] = [(-1 if m[0] else 1) * 0.78, -0.85, 0.05]
        fr[a + 6:a + 66] = m[2][1:].ravel()
    return (err / len(made), fr)
if __name__ == '__main__':
    fs = []
    for d in sorted((S / 'raw/islan-more').iterdir()):
        fs += [(d.name.upper(), f) for f in sorted(d.glob('*.*')) if f.suffix != '.part']
    with ProcessPoolExecutor(6) as ex:
        R = list(ex.map(read, [f for _, f in fs], chunksize=6))
    C = {}
    for (n, f), ways in zip(fs, R):
        c = []
        for hs in ways:
            r = pose(n, hs)
            if r:
                c.append((r[0], str(f.relative_to(S / 'raw')), r[1], hs[0][4]))
                break
        C.setdefault(n, []).extend(c)
    out, src = ({}, {})
    for n, c in C.items():
        c.sort(key=lambda x: x[0])
        if not c:
            print('none', n)
            continue
        c = c[:max(3, len(c) * 2 // 3)]
        F = np.array([x[2][[*range(3, 66), *range(69, 132)]] for x in c])
        k = int(np.linalg.norm(F - np.median(F, 0), axis=1).argmin())
        out[n] = c[k][2].round(3).tolist()
        src[n] = [c[k][1], c[k][3]]
    json.dump(out, open(S / 'letters.json', 'w'))
    json.dump(src, open(S / 'letters_from.json', 'w'))
    print(len(out), {n: len(c) for n, c in C.items()})
