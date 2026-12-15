"""Download a seeded random sample of real designs from the Fusion 360 Gallery Dataset.

Only the sampled members are read from the public zips (HTTP range requests), so the
multi-GB archives are never downloaded. The data stays under the given folder and is
covered by the Fusion 360 Gallery Dataset license: do not commit it.

  python fetch_real.py OUT_DIR [--recon N] [--seg N] [--seed S]

Writes OUT_DIR/<id>.step for every sampled part and OUT_DIR/parts.json with:
  recon parts:  the designer's timeline (sketch and extrude counts)  -> human baseline
  seg parts:    per-face feature labels (extrude/cut/fillet/chamfer/revolve)
"""
import argparse
import io
import json
import random
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

BASE = 'https://fusion-360-gallery-dataset.s3.us-west-2.amazonaws.com/'
RECON = BASE + 'reconstruction/r1.0.1/r1.0.1.zip'
SEG = BASE + 'segmentation/s2.0.1/s2.0.1_extended_step.zip'
SEG_LABELS = ['ExtrudeSide', 'ExtrudeEnd', 'CutSide', 'CutEnd', 'Fillet', 'Chamfer', 'RevolveSide', 'RevolveEnd']


class HttpFile(io.RawIOBase):
    """Seekable read-only view of a remote file using HTTP Range requests."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        head = urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=60)
        self.size = int(head.headers['Content-Length'])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        req = urllib.request.Request(self.url, headers={'Range': f'bytes={self.pos}-{self.pos + n - 1}'})
        data = urllib.request.urlopen(req, timeout=120).read()
        b[:len(data)] = data
        self.pos += len(data)
        return len(data)


def open_zip(url):
    return zipfile.ZipFile(io.BufferedReader(HttpFile(url), buffer_size=1 << 20))


def fetch_recon(out, n, rng):
    z = open_zip(RECON)
    designs = sorted(m[:-5] for m in z.namelist() if m.endswith('.json') and '/reconstruction/' in m)
    meta = []
    for d in rng.sample(designs, n):
        j = json.loads(z.read(d + '.json'))
        kinds = Counter(j['entities'][t['entity']]['type'] for t in j['timeline'])
        last = [s for s in j['sequence'] if s.get('step')][-1]['step']      # the design after its last feature
        name = 'R_' + d.rsplit('/', 1)[-1]
        (out / f'{name}.step').write_bytes(z.read(d.rsplit('/', 1)[0] + '/' + last))
        ops = [j['entities'][t['entity']].get('operation') for t in j['timeline']
               if j['entities'][t['entity']]['type'] == 'ExtrudeFeature']
        meta.append({'name': name, 'source': 'Fusion 360 Gallery reconstruction r1.0.1', 'category': 'R sketch+extrude (real)',
                     'description': j['metadata'].get('component_name', '') if isinstance(j.get('metadata'), dict) else '',
                     'human_sketches': kinds.get('Sketch', 0), 'human_extrudes': kinds.get('ExtrudeFeature', 0),
                     'human_extrude_ops': dict(Counter(ops))})
    return meta


def fetch_seg(out, n, rng):
    z = open_zip(SEG)
    root = 's2.0.1_extended_step/'
    ids = sorted(m[len(root) + 11:-4] for m in z.namelist() if m.startswith(root + 'breps/step/') and m.endswith('.stp'))
    meta = []
    for i in rng.sample(ids, n):
        labels = [SEG_LABELS[int(x)] for x in z.read(f'{root}breps/seg/{i}.seg').decode().split()]
        name = 'S_' + i
        (out / f'{name}.step').write_bytes(z.read(f'{root}breps/step/{i}.stp'))
        info = json.loads(z.read(f'{root}timeline_info/{i}.json'))
        c = Counter(labels)
        feats = sorted({'fillet' if 'Fillet' in l else 'chamfer' if 'Chamfer' in l else
                        'revolve' if 'Revolve' in l else 'cut' if 'Cut' in l else 'extrude' for l in labels})
        meta.append({'name': name, 'source': 'Fusion 360 Gallery segmentation s2.0.1', 'category': 'S ' + '+'.join(feats) + ' (real)',
                     'description': info.get('body', {}).get('properties', {}).get('name', ''),
                     'faces': len(labels), 'face_labels': dict(c), 'features': feats})
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--recon', type=int, default=40)
    ap.add_argument('--seg', type=int, default=60)
    ap.add_argument('--seed', type=int, default=2026)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(a.seed)
    meta = fetch_recon(out, a.recon, rng) + fetch_seg(out, a.seg, rng)
    (out / 'parts.json').write_text(json.dumps(meta, indent=1), encoding='utf8')
    print(len(meta), 'parts in', out)


if __name__ == '__main__':
    main()
