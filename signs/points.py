"""Step 2. Reads every recording that has arrived."""

import sys, pathlib, pickle, time, os
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from concurrent.futures import ProcessPoolExecutor
RAW = pathlib.Path(__file__).parent / 'work/raw'
P = RAW.parent / 'points'

def one(f):
    to = P / (str(f.relative_to(RAW)).replace('/', '__') + '.pkl')
    if to.exists():
        return 0
    from read import read
    try:
        o = read(f)
    except Exception as e:
        print('bad', f, repr(e)[:100], flush=True)
        o = []
    for x in o:
        x['facepts'] = None if x['facepts'] is None else x['facepts'][[10, 152, 234, 454]]
    tmp = to.with_suffix('.tmp')
    tmp.write_bytes(pickle.dumps(o))
    tmp.rename(to)
    return 1
EXT = ('.mov', '.mp4', '.jpg', '.jpeg', '.png')
if __name__ == '__main__':
    want = 1449
    idle = 0
    with ProcessPoolExecutor(7) as ex:
        while True:
            fs = [f for f in RAW.rglob('*') if f.suffix in EXT and 'islan' not in str(f)]
            n = sum(ex.map(one, fs))
            print(len(fs), 'read, new', n, time.strftime('%H:%M:%S'), flush=True)
            if len(fs) >= want or idle > 40:
                break
            idle = idle + 1 if not n else 0
            time.sleep(15)
