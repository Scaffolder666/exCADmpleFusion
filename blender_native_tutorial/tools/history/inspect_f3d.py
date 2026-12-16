"""Inspect archive evidence, not proprietary Fusion timeline records."""
import argparse
import collections
import hashlib
import json
import re
import zipfile
from pathlib import Path

def inspect(path):
    path = Path(path)
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        streams = {}
        for entry in entries:
            if not re.search(r'/Design[^/]*/(?:BulkStream|MetaStream)\.dat$', entry.filename, re.I):
                continue
            if entry.file_size > 64 * 1024 * 1024:
                raise ValueError("Design stream exceeds limit")
            with archive.open(entry) as stream:
                data = stream.read(64 * 1024 * 1024 + 1)
            if len(data) != entry.file_size:
                raise ValueError("Invalid stream size")
            streams[entry.filename] = dict(sorted(collections.Counter(
                m.decode("ascii") for m in re.findall(rb'Dc[A-Za-z0-9]+MetaType', data)
            ).items()))
        return {
            "format": "excample.f3d-inspection.v1",
            "file": path.name,
            "bytes": path.stat().st_size,
            "sha256": hashlib.file_digest(path.open("rb"), "sha256").hexdigest(),
            "archive_entries": [{"name": e.filename, "bytes": e.file_size} for e in entries],
            "type_marker_occurrences": streams,
            "history_status": "binary evidence only; not timeline or feature counts",
        }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("f3d")
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(inspect(args.f3d), indent=2)
    if args.output:
        args.output.write_text(report + "\n", encoding="utf-8")
    else:
        print(report)
