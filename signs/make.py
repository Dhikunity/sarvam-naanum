"""Turns the points of a recording into movement for our own person: the same body for every signer, shoulder width 1, y up, z to the viewer."""

import sys, json, pathlib, numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from read import read, S
SW = 0.37
LEN = np.array([0.04, 0.042, 0.032, 0.027, 0.092, 0.041, 0.025, 0.022, 0.09, 0.046, 0.029, 0.023, 0.084, 0.043, 0.028, 0.023, 0.079, 0.034, 0.021, 0.021]) * 1.12 / SW
PAR = [0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19]
NOSE = 0.59

def fill(a, ok):
    """Straight lines over short gaps. a: frames x n"""
    i = np.arange(len(a))
    return a if ok.all() or not ok.any() else np.stack([np.interp(i, i[ok], a[ok, k]) for k in range(a.shape[1])], 1)

def smooth(a, n=2):
    if len(a) < 5:
        return a
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / 0.9) ** 2)
    k /= k.sum()
    p = np.pad(a, ((n, n), (0, 0)), 'edge')
    return np.stack([np.convolve(p[:, j], k, 'valid') for j in range(a.shape[1])], 1)

def shape(w):
    """21 points of a hand -> 20 points around the wrist, every bone its own fixed length."""
    q = w[:, :3] * [1, -1, -1]
    o = np.zeros((21, 3))
    for i, p in enumerate(PAR):
        d = q[i + 1] - q[p]
        o[i + 1] = o[p] + d / max(1e-06, np.linalg.norm(d)) * LEN[i]
    return o[1:]
REST = json.loads((pathlib.Path(__file__).parent / 'rest.json').read_text()) if (pathlib.Path(__file__).parent / 'rest.json').exists() else None

def body(fr):
    """-> dict of arrays, or None if there is no person"""
    fr = [f for f in fr if f['pose'] is not None]
    if not fr:
        return None
    n = len(fr)
    W, H = fr[0]['size']
    A = W / H
    xy = lambda p: np.array([p[0] * A, -p[1]])
    L = np.stack([xy(f['pose'][11]) for f in fr])
    R = np.stack([xy(f['pose'][12]) for f in fr])
    sw = np.median(np.linalg.norm(L - R, axis=1))
    mid = smooth((L + R) / 2, 2)
    nose = np.stack([xy(f['pose'][0]) for f in fr])
    up = np.median((nose - mid)[:, 1]) / sw

    def place(p, i):
        q = (xy(p) - mid[i]) / sw
        q[1] *= NOSE / up if q[1] > 0 else 1
        return q
    out = {}
    for s, (e, w, hand, hw) in dict(r=(14, 16, 'right', 'rw'), l=(13, 15, 'left', 'lw')).items():
        arm = np.zeros((n, 6))
        hs = np.zeros((n, 60))
        ok = np.zeros(n, bool)
        for i, f in enumerate(fr):
            wd = f['world']
            wsw = max(0.2, np.linalg.norm(wd[11, :3] - wd[12, :3]))
            zm = (wd[11, 2] + wd[12, 2]) / 2
            arm[i, :2] = place(f['pose'][e], i)
            arm[i, 2] = -(wd[e, 2] - zm) / wsw
            have = f[hand] is not None
            arm[i, 3:5] = place(f[hand][0] if have else f['pose'][w], i)
            arm[i, 5] = -(wd[w, 2] - zm) / wsw
            if have:
                hs[i] = shape(f[hw]).ravel()
                ok[i] = True
        gone = np.array([f[hand] is None and (f['pose'][w][1] > 0.93 or f['pose'][w][3] < 0.5) for f in fr])
        hs = fill(hs, ok)
        if not ok.any():
            gone[:] = True
        if REST:
            k = dict(r=0, l=66)[s]
            rest = np.array(REST[k:k + 66])
            arm[gone] = rest[:6]
            hs[gone] = rest[6:]
        out[s + 'arm'] = smooth(arm)
        out[s + 'hand'] = smooth(hs)
        out[s + 'ok'] = ok
        out[s + 'gone'] = gone
    head = np.zeros((n, 5))
    face = np.zeros((n, 8))
    okf = np.zeros(n, bool)
    for i, f in enumerate(fr):
        head[i, :2] = [(nose[i] - mid[i])[0] / sw, (nose[i] - mid[i])[1] / sw * NOSE / up - NOSE]
        if f['facepts'] is None:
            continue
        okf[i] = True
        q = f['facepts'][:, :3] * [A, -1, -A]
        q = q if len(q) == 4 else q[[10, 152, 234, 454]]
        x = q[3] - q[2]
        y = q[0] - q[1]
        head[i, 2:] = [np.arctan2(-x[2], x[0]), np.arctan2(y[2], y[1]), np.arctan2(x[1], x[0])]
        b = lambda k: f['face'].get(k, 0)
        face[i] = [(b('browOuterUpLeft') + b('browOuterUpRight') + b('browInnerUp')) / 3, (b('browDownLeft') + b('browDownRight')) / 2, b('eyeBlinkLeft'), b('eyeBlinkRight'), b('jawOpen'), (b('mouthSmileLeft') + b('mouthSmileRight')) / 2, b('mouthPucker'), (b('mouthFrownLeft') + b('mouthFrownRight')) / 2]
    head = fill(head, okf)
    head[:, 2:] = np.clip((head[:, 2:] - np.median(head[:, 2:], 0)) * 0.85, -0.45, 0.45) if n > 8 else np.clip(head[:, 2:] * [0.6, 0, 0.6], -0.3, 0.3)
    face = fill(face, okf)
    if n > 8:
        rest = np.minimum(np.median(face[[0, 1, 2, -3, -2, -1]], 0), [0.6, 0.6, 0.35, 0.35, 0.1, 0.6, 0.6, 0.6])
        face = np.clip((face - rest - [0.08, 0.15, 0, 0, 0, 0.05, 0.1, 0.1]) * [1.7, 1.3, 1, 1, 1.2, 1, 1, 1], 0, 1)
    else:
        face *= [0.6, 0.3, 0, 0, 1, 1, 1, 0.5]
    out['head'] = smooth(head)
    out['face'] = smooth(face)
    return out

def flat(b):
    return np.concatenate([b['rarm'], b['rhand'], b['larm'], b['lhand'], b['head'], b['face']], 1)

def used(b):
    """Which frames belong to the sign: from when a hand has arrived until it leaves again."""
    n = len(b['rarm'])
    y = np.maximum(b['rarm'][:, 4], b['larm'][:, 4])
    up = (b['rarm'][:, 4] > -1.05) & ~b['rgone'] | (b['larm'][:, 4] > -1.05) & ~b['lgone']
    if not up.any():
        return (0, n - 1)
    i = np.flatnonzero(up)
    a, z = (i[0], i[-1])
    v = np.maximum(np.linalg.norm(np.gradient(b['rarm'][:, 3:5], axis=0), axis=1), np.linalg.norm(np.gradient(b['larm'][:, 3:5], axis=0), axis=1)) if n > 4 else np.zeros(n)
    dy = np.gradient(y) if n > 4 else np.zeros(n)
    a0, z0 = (a, z)
    while a < z - 10 and a < a0 + 9 and (dy[a] > 0.05):
        a += 1
    while z > a + 10 and z > z0 - 9 and (dy[z] < -0.05):
        z -= 1
    return (a, z)
if __name__ == '__main__':
    b = body(read(pathlib.Path(sys.argv[1])))
    f = flat(b)
    a, z = used(b)
    print(f.shape, 'sign is', a, z, 'nose', NOSE)
    print('right wrist y', np.round(b['rarm'][::5, 4], 2), 'z', np.round(b['rarm'][::5, 5], 2))
    pass
