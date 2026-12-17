"""Fusion names bodies per component ("Body1" in many components). The
replay renames only names used in more than one component (2026-12-17)."""
import sys
import types
import unittest
from pathlib import Path

for name in ('bpy', 'bmesh', 'mathutils', 'mathutils.bvhtree'):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules['mathutils'].Matrix = sys.modules['mathutils'].Vector = object
sys.modules['mathutils.bvhtree'].BVHTree = object
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'f3d_replay'))
import replay as R  # noqa: E402


class BodyNameTests(unittest.TestCase):
    def test_clashing_names_get_their_component(self):
        x = {'features': [
                {'component': 'A', 'kind': 'ExtrudeFeature', 'geometry': {'result_body_names': ['Body1'],
                 'faces': [{'body': 'Body1'}]}},
                {'component': 'B', 'kind': 'ExtrudeFeature', 'geometry': {'result_body_names': ['Body1', 'Lid']}},
                {'component': 'B', 'kind': 'CopyPasteBody', 'geometry': {'source_bodies': ['Body1']}}],
             'final_bodies': [{'body': 'Body1', 'component': 'A'}, {'body': 'Body1', 'component': 'B'},
                              {'body': 'Lid', 'component': 'B'}]}
        R.qualify_bodies(x)
        f = x['features']
        self.assertEqual(f[0]['geometry']['result_body_names'], ['A/Body1'])
        self.assertEqual(f[0]['geometry']['faces'][0]['body'], 'A/Body1')
        self.assertEqual(f[1]['geometry']['result_body_names'], ['B/Body1', 'Lid'])
        self.assertEqual(f[2]['geometry']['source_bodies'], ['B/Body1'])
        self.assertEqual([b['body'] for b in x['final_bodies']], ['A/Body1', 'B/Body1', 'Lid'])
        R.qualify_bodies(x)                                  # once only
        self.assertEqual(x['final_bodies'][0]['body'], 'A/Body1')


if __name__ == '__main__':
    unittest.main()
