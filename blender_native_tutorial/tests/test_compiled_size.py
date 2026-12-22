"""The compiled-lesson size cap must admit large recorded models (the 25-part robot is about 85 MB) and still refuse oversize files before reading them."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from native_tutorial.tutorial import schema  # noqa: E402


class CompiledSizeTests(unittest.TestCase):
    def test_cap_admits_large_recorded_models(self):
        self.assertGreaterEqual(schema.MAX_COMPILED_BYTES, 100_000_000)

    def test_oversize_file_is_refused_without_reading(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'big.compiled.json'
            with open(p, 'wb') as f:
                f.truncate(schema.MAX_COMPILED_BYTES + 1)   # sparse: no real disk use
            with self.assertRaisesRegex(ValueError, 'too large'):
                schema.read_compiled(p)


if __name__ == '__main__':
    unittest.main()
