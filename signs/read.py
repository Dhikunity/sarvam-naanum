"""Finds the body, hands and face in every picture of a recording. Only points are kept."""

import sys, json, pathlib, time, numpy as np, cv2, mediapipe as mp
from mediapipe.tasks import python as T
from mediapipe.tasks.python import vision as V
S = pathlib.Path(__file__).parent / 'work'

def reader(video):
    return V.HolisticLandmarker.create_from_options(V.HolisticLandmarkerOptions(base_options=T.BaseOptions(model_asset_path=str(S / 'holistic.task')), running_mode=V.RunningMode.VIDEO if video else V.RunningMode.IMAGE, output_face_blendshapes=True, min_hand_landmarks_confidence=0.4))

def pts(l):
    return None if not l else np.array([[p.x, p.y, p.z, getattr(p, 'visibility', 1) or 0] for p in l], np.float32)

def frames(path):
    if path.suffix in ('.jpg', '.jpeg', '.png'):
        yield (0, cv2.imread(str(path)))
        return
    c = cv2.VideoCapture(str(path))
    fps = c.get(cv2.CAP_PROP_FPS) or 25
    step = max(1, round(fps / 25))
    n = 0
    while True:
        ok, f = c.read()
        if not ok:
            break
        if n % step == 0:
            yield (int(n * 1000 / fps), f)
        n += 1

def read(path):
    out = []
    video = path.suffix not in ('.jpg', '.jpeg', '.png')
    with reader(video) as r:
        for ms, f in frames(path):
            h, w = f.shape[:2]
            k = 1280 / max(h, w)
            if k < 1:
                f = cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
            im = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
            q = r.detect_for_video(im, ms) if video else r.detect(im)
            out.append(dict(ms=ms, size=(f.shape[1], f.shape[0]), pose=pts(q.pose_landmarks), world=pts(q.pose_world_landmarks), left=pts(q.left_hand_landmarks), right=pts(q.right_hand_landmarks), lw=pts(q.left_hand_world_landmarks), rw=pts(q.right_hand_world_landmarks), face={b.category_name: round(b.score, 3) for b in q.face_blendshapes or []}, facepts=pts(q.face_landmarks)))
    return out
if __name__ == '__main__':
    p = pathlib.Path(sys.argv[1])
    t = time.time()
    o = read(p)
    print(len(o), 'frames in %.1fs' % (time.time() - t))
    print('pose', sum((x['pose'] is not None for x in o)), 'left', sum((x['left'] is not None for x in o)), 'right', sum((x['right'] is not None for x in o)), 'face', sum((bool(x['face']) for x in o)))
    m = o[len(o) // 2]
    print('shoulders', m['pose'][11], m['pose'][12] if m['pose'] is not None else '')
    fs = list(frames(p))
    row = []
    for i in np.linspace(0, len(o) - 1, 6).astype(int):
        f = fs[i][1]
        k = 1280 / max(f.shape[:2])
        f = cv2.resize(f, None, fx=k, fy=k) if k < 1 else f.copy()
        h, w = f.shape[:2]
        for a, c in (('left', (0, 200, 0)), ('right', (0, 0, 255))):
            if o[i][a] is not None:
                for q in o[i][a]:
                    cv2.circle(f, (int(q[0] * w), int(q[1] * h)), 4, c, -1)
        row.append(cv2.resize(f, None, fx=0.35, fy=0.35))
    cv2.imwrite(str(S / 'look.jpg'), np.vstack([np.hstack(row[:3]), np.hstack(row[3:])]))
