"""Step 1. Takes single files out of the four open datasets, by reading only their part of each zip. About 5 GB."""

import json, struct, urllib.request, urllib.parse, re, collections, zlib, pathlib, sys, time, concurrent.futures as cf
OUT = pathlib.Path(__file__).parent / 'work/raw'
H = {'User-Agent': 'Mozilla/5.0 research'}

def get(u, r=None, tries=4):
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={**H, **({'Range': 'bytes=%d-%d' % r} if r else {})}), timeout=90).read()
        except Exception as e:
            if k == tries - 1:
                raise
            time.sleep(3 * (k + 1))

def entries(u, n):
    end = get(u, (max(0, n - 66000), n - 1))
    i = end.rfind(b'PK\x05\x06')
    size, off = struct.unpack('<II', end[i + 12:i + 20])
    j = end.rfind(b'PK\x06\x06')
    if off == 4294967295 and j >= 0:
        size, off = struct.unpack('<QQ', end[j + 40:j + 56])
    cd = get(u, (off, off + size - 1))
    p = 0
    out = []
    while cd[p:p + 4] == b'PK\x01\x02':
        method = struct.unpack('<H', cd[p + 10:p + 12])[0]
        cs, us = struct.unpack('<II', cd[p + 20:p + 28])
        a, b, c = struct.unpack('<HHH', cd[p + 28:p + 34])
        lo = struct.unpack('<I', cd[p + 42:p + 46])[0]
        name = cd[p + 46:p + 46 + a].decode(errors='replace')
        x = cd[p + 46 + a:p + 46 + a + b]
        q = 0
        while q + 4 <= len(x):
            t, l = struct.unpack('<HH', x[q:q + 4])
            if t == 1:
                v = list(struct.unpack('<%dQ' % (l // 8), x[q + 4:q + 4 + l // 8 * 8]))
                if us == 4294967295:
                    us = v.pop(0)
                if cs == 4294967295:
                    cs = v.pop(0)
                if lo == 4294967295:
                    lo = v.pop(0)
            q += 4 + l
        if not name.endswith('/') and '__MACOSX' not in name and (not name.endswith('.db')):
            out.append((name, method, cs, lo))
        p += 46 + a + b + c
    return out

def take(u, e, to):
    if to.exists() and to.stat().st_size:
        return 0
    name, method, cs, lo = e
    d = get(u, (lo, lo + 30 + 1000 + cs))
    a, b = struct.unpack('<HH', d[26:30])
    d = d[30 + a + b:30 + a + b + cs]
    to.parent.mkdir(parents=True, exist_ok=True)
    tmp = to.with_name(to.name + '.part')
    tmp.write_bytes(zlib.decompress(d, -15) if method == 8 else d)
    tmp.rename(to)
    return cs
clean = lambda s: re.sub('[^a-z0-9]+', '-', s.lower()).strip('-')
jobs = []
z = json.loads(get('https://zenodo.org/api/records/4010759'))
first = sys.argv[1:] == ['first']
inc = [f for f in z['files'] if f['key'].endswith('.zip') and (not first or f['key'].startswith('Greetings'))]
g = collections.defaultdict(list)
with cf.ThreadPoolExecutor(6) as p:
    for f, es in zip(inc, p.map(lambda f: entries(f['links']['self'], f['size']), inc)):
        for e in es:
            if e[0].lower().endswith(('.mov', '.mp4', '.avi')):
                g[tuple(e[0].split('/')[-3:-1])].append((f['links']['self'], e))
for (cat, w), v in g.items():
    if w.lower().startswith('extra') or (first and 'Hello' not in w):
        continue
    v.sort(key=lambda t: t[1][2])
    u, e = v[len(v) // 2]
    jobs.append((u, e, OUT / 'include' / (clean(re.sub('^\\w+\\. ', '', w)) + pathlib.Path(e[0]).suffix.lower())))
if not first:
    for i, n in (('dtg9s785v8', 'amrita'), ('rc349j45m5', 'islan'), ('kcmpdxky7p', 'csltr')):
        d = json.loads(get('https://data.mendeley.com/public-api/datasets/' + i))
        for f in d['files']:
            if not f['filename'].endswith('.zip') or f['filename'].startswith('Multi'):
                continue
            u = f['content_details']['download_url']
            h = collections.defaultdict(list)
            for e in entries(u, f['size']):
                h[e[0].rsplit('/', 1)[0]].append((u, e))
            for k, v in h.items():
                if 'Frames_Sentence' in k:
                    continue
                parts = k.split('/')[1 if n != 'islan' else 0:]
                pick = v if 'Word_Level' in k or 'corpus' in k else [sorted(v, key=lambda t: t[1][2])[len(v) // 2]]
                for m, (u2, e) in enumerate(pick):
                    jobs.append((u2, e, OUT / n / '/'.join((clean(x) for x in parts)) / ('%d%s' % (m, pathlib.Path(e[0]).suffix.lower()) if 'corpus' not in k else pathlib.Path(e[0]).name)))
print(len(jobs), 'files, %.2f GB' % (sum((j[1][2] for j in jobs)) / 1000000000.0), flush=True)
t = time.time()
done = 0
bad = []
with cf.ThreadPoolExecutor(5) as p:
    fs = {p.submit(take, *j): j for j in jobs}
    for n, f in enumerate(cf.as_completed(fs), 1):
        try:
            done += f.result()
        except Exception as e:
            bad.append((str(fs[f][2]), repr(e)[:120]))
        if n % 40 == 0 or n == len(jobs):
            print(n, 'done %.2f GB in %ds' % (done / 1000000000.0, time.time() - t), len(bad), 'failed', flush=True)
for b in bad:
    print(b)
