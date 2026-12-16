"""Kernel-only benchmark; does not replace existing Blender grades."""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def worker(path):
    from native_tutorial.tutorial.generation.feature_recon import recognise_hybrid_planar
    lesson, _, _, info = recognise_hybrid_planar(str(path))
    return {"status": "kernel_candidate", "info": info, "lesson": lesson}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--timeout", type=float, default=90)
    ap.add_argument("--worker", action="store_true")
    a = ap.parse_args()
    if a.worker:
        try:
            result = worker(a.input)
        except ValueError as e:
            result = {"status": "rejected", "reason": str(e)}
        a.output.write_text(json.dumps(result, indent=2))
        return
    a.output.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted(p for p in a.input.rglob("*") if p.suffix.lower() in (".step", ".stp")):
        dest = a.output / (str(path.relative_to(a.input)).replace("/", "__") + ".json")
        dest.unlink(missing_ok=True)
        start = time.monotonic()
        try:
            proc = subprocess.run([sys.executable, __file__, str(path), str(dest), "--worker"],
                                  capture_output=True, text=True, timeout=a.timeout)
            row = json.loads(dest.read_text()) if proc.returncode == 0 else {
                "status": "error", "reason": proc.stderr[-2000:]}
        except subprocess.TimeoutExpired:
            row = {"status": "timeout"}
        except (OSError, ValueError) as e:
            row = {"status": "error", "reason": str(e)}
        rows.append({"part": str(path.relative_to(a.input)), "seconds": time.monotonic()-start,
                     **{k:v for k,v in row.items() if k != "lesson"}})
        (a.output / "summary.json").write_text(json.dumps(rows, indent=2))
        print(rows[-1], flush=True)


if __name__ == "__main__":
    main()
