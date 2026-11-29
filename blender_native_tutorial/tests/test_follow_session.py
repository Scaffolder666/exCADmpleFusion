"""Pure-Python regression tests. Run with unittest discover; no Blender needed."""
import importlib.util
import sys
import unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'src/native_tutorial/follow_session.py'
spec=importlib.util.spec_from_file_location('pure_follow',p)
m=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=m
spec.loader.exec_module(m)

class FollowTests(unittest.TestCase):
    def setUp(self):
        self.s=m.FollowSession(mode='FOLLOW')
        self.s.enter(0,1,(12,20,10,1),(100,'MESH_OT_bevel'),0.)
    def test_wait_and_resume_evidence(self):
        self.assertTrue(self.s.gate())
        self.assertFalse(self.s.observe(1,(12,20,10,1),(101,'MESH_OT_extrude_region_move'),'mesh.extrude_region_move',1.))
        self.assertTrue(self.s.observe(1,(16,28,14,2),(101,'MESH_OT_extrude_region_move'),'mesh.extrude_region_move',1.1))
        self.assertFalse(self.s.gate())
        self.assertEqual(self.s.completed,{0})
    def test_unrelated_geometry_not_completion(self):
        self.assertFalse(self.s.observe(1,(15,25,12,3),(101,'MESH_OT_inset'),'mesh.extrude_region_move',1.))
        self.assertTrue(self.s.gate())
    def test_stale_operator_not_completion(self):
        self.assertFalse(self.s.observe(1,(16,28,14,2),(100,'MESH_OT_bevel'),'mesh.bevel',1.))
    def test_new_mesh_does_not_complete(self):
        self.assertFalse(self.s.observe(2,(16,28,14,2),(101,'MESH_OT_extrude_region_move'),'mesh.extrude_region_move',1.))
    def test_explicit_bypass_is_not_verified(self):
        self.s.gate()
        self.s.bypass()
        self.assertFalse(self.s.gate())
        self.assertEqual(self.s.completed,set())
        self.assertEqual(self.s.skipped,{0})
    def test_freeform_and_watch_no_auto_pause(self):
        for mode in ('FREEFORM','WATCH'):
            self.s.set_mode(mode)
            self.assertFalse(self.s.gate())
            self.assertFalse(self.s.observe(1,(16,28,14,2),(101,'MESH_OT_extrude_region_move'),'mesh.extrude_region_move',1.))
    def test_deviation(self):
        self.assertAlmostEqual(m.parameter_delta(2.4,2.52),.05)
        self.assertIsNone(m.parameter_delta(1,None))
if __name__=='__main__':unittest.main()
