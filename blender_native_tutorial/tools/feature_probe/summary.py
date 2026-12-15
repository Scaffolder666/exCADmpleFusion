import json, re, sys
from collections import Counter, defaultdict
SP = sys.argv[1]
def grades(log):
    g = {}
    for l in open(log):
        p = l.split()
        if len(p) > 1:
            m = re.search(r'steps=(\d+)', l)
            g[p[0]] = (p[1], int(m.group(1)) if m else None)
    return g
for name, rc, logs in [('real', 'rc_real.json', ['v14_real.log']), ('v8+spider', 'rc_v8.json', ['v14_v8.log', 'v14_spider.log'])]:
    try: R = json.load(open(f'{SP}/feat/{rc}'))
    except Exception as e: print(name, 'missing', e); continue
    G = {}
    for l in logs: G.update(grades(f'{SP}/{l}'))
    tab = defaultdict(Counter); steps = defaultdict(list); rows = []
    for f, r in R.items():
        k = f.replace('.step', ''); g, n = G.get(k, ('not run', None))
        rm, em = r.get('revolve_miss', 9), r.get('extrude_miss', 9)
        if rm < .01: c = 'A revolve rebuilds (<1%)'
        elif em < .01: c = 'B stepped extrude rebuilds (<1%)'
        elif min(rm, em) < .10: c = 'C one feature + small remainder (1-10%)'
        else: c = 'D needs several features / freeform'
        if 'error' in r or 'skip' in r: c = 'E not checked (' + (r.get('error') or r.get('skip'))[:20] + ')'
        tab[c][g] += 1
        if n: steps[c].append(n)
        rows.append((c, k, g, n, r.get('extrude_slabs'), rm, em))
    print(f'== {name}: {len(R)} parts')
    for c in sorted(tab):
        s = sorted(steps[c]); med = s[len(s)//2] if s else '-'
        print(f'  {c:42} n={sum(tab[c].values()):3}  current method: {dict(tab[c])}  median steps={med}')
    if name != 'real':
        for row in sorted(rows): print('   ', row[0][:1], row[1][:24], row[2], 'steps', row[3], 'slabs', row[4], f'rev {row[5]*100:.1f}% ext {row[6]*100:.1f}%')
