"""Step 1b. More photos of each letter and number, so that the clearest one can be chosen. About 1 GB."""

import re, json, pathlib, collections, concurrent.futures as cf
src = (pathlib.Path(__file__).parent / 'fetch.py').read_text()
exec(src[:src.index('jobs=[]')])
d = json.loads(get('https://data.mendeley.com/public-api/datasets/rc349j45m5'))
jobs = []
for f in d['files']:
    if not f['filename'].endswith('.zip'):
        continue
    u = f['content_details']['download_url']
    h = collections.defaultdict(list)
    for e in entries(u, f['size']):
        h[e[0].rsplit('/', 1)[0]].append(e)
    for k, v in h.items():
        p = [clean(x) for x in k.split('/')]
        if 'single-handed' in p:
            continue
        v = sorted(v, key=lambda e: e[0])
        n = len(v)
        pick = [v[int(i * (n - 1) / 11)] for i in range(12)] if n > 12 else v
        for m, e in enumerate(pick):
            jobs.append((u, e, OUT / 'islan-more' / p[-1] / ('%d%s' % (m, pathlib.Path(e[0]).suffix.lower()))))
print(len(jobs), '%.0f MB' % (sum((j[1][2] for j in jobs)) / 1000000.0), flush=True)
with cf.ThreadPoolExecutor(8) as p:
    list(p.map(lambda j: take(*j), jobs))
