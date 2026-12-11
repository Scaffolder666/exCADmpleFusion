"""Blender tool catalog: generated, headless-verified, and enforced (pure checks)."""
import json
import runpy
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'
TUTORIAL=ROOT/'tutorial'
engine=runpy.run_path(str(TUTORIAL/'engine.py'))
catalog=json.loads((TUTORIAL/'tool_catalog.json').read_text(encoding='utf8'))

class CatalogTests(unittest.TestCase):
    def test_core_modeling_tools_present_and_verified(self):
        for tool in ('mesh.bevel','mesh.intersect_boolean','mesh.primitive_cylinder_add','mesh.spin',
                     'mesh.solidify','mesh.bridge_edge_loops','transform.resize','transform.rotate'):
            self.assertIn(tool,catalog['tools']);self.assertTrue(catalog['tools'][tool].get('verified_with'))
    def test_no_unsafe_or_non_modeling_tools(self):
        for name in catalog['tools']:
            self.assertTrue(name.startswith(('mesh.','transform.')),name)
            for word in ('select','import','export','file','script','monkey','uv','paint'):
                self.assertNotIn(word,name)
    def test_arguments_follow_blenders_own_types_and_ranges(self):
        v=engine['validate_catalog_args']
        v('mesh.primitive_cylinder_add',{'radius':.2,'depth':1.5,'location':[0,0,0],'vertices':48},'s')
        v('mesh.intersect_boolean',{'operation':'DIFFERENCE'},'s')
        for op,args in (('mesh.primitive_cylinder_add',{'radius':-1}),('mesh.primitive_cylinder_add',{'filepath':'x'}),
                        ('mesh.intersect_boolean',{'operation':'HACK'}),('wm.open_mainfile',{}),
                        ('mesh.primitive_cylinder_add',{'location':[0,0]}),('mesh.bevel',{'segments':2.5})):
            with self.assertRaises(ValueError):v(op,args,'s')
    def test_old_lessons_keep_their_shorthand(self):
        legacy=engine['is_legacy_step']
        self.assertTrue(legacy({'operator':'mesh.intersect_boolean','args':{'cutter_center':[0,0,0],'cutter_size':[1,1,1],'operation':'DIFFERENCE'}}))
        self.assertFalse(legacy({'operator':'mesh.intersect_boolean','args':{'operation':'DIFFERENCE'}}))
        lesson=json.loads((ROOT/'tutorial'/'content'/'phone_stand'/'lesson.json').read_text(encoding='utf8'))
        self.assertTrue(all(legacy(s) for s in lesson['steps']))

if __name__=='__main__':unittest.main()


class HeaderLayoutTests(unittest.TestCase):
    """Header controls from Blender's own text widths (Mac report 2026-12-08)."""
    def test_matches_blender_5_3_pixels_at_linux_scale(self):
        import runpy
        from pathlib import Path
        look=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'blender_look.py'))
        # Blender's UI font widths at UI scale 1.0417 (measured) and the text
        # runs read from a real Blender 5.3 header screenshot at that scale.
        W={'Object Mode':71,'Edit Mode':55,'View':27,'Select':35,'Add':22,'Object':37,'Mesh':30,'Vertex':36,'Edge':28,'Face':27,'UV':17}
        b=look['header_boxes'](False,W.get,1.0417)
        for name,(lo,hi) in {'View':(178,205),'Select':(222,255),'Add':(272,293),'Object':(311,346)}.items():
            x,w=b[name];self.assertLessEqual(x,lo+1,name);self.assertGreaterEqual(x+w,hi-1,name)
            self.assertLess(abs((x+w/2)-(lo+hi)/2),5,name)
        e=look['header_boxes'](True,W.get,1.0417)
        x,w=e['selectmode'];self.assertLess(abs(x-154),4);self.assertLess(abs(x+w-217),4)
        for name,(lo,hi) in {'View':(230,257),'Add':(324,345),'Face':(505,530),'UV':(548,563)}.items():
            x,w=e[name];self.assertLess(abs((x+w/2)-(lo+hi)/2),5,name)
        x,w=b['mode'];self.assertLessEqual(x,52);self.assertGreaterEqual(x+w,161)


class LayoutDoubtTests(unittest.TestCase):
    """Fall back to framing the whole header/toolbar when the computed spot cannot
    be trusted on this person's Blender (user request 2026-12-08)."""
    @classmethod
    def setUpClass(cls):
        import runpy
        from pathlib import Path
        cls.look=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'blender_look.py'))
        W={'Object Mode':71,'Edit Mode':55,'View':27,'Select':35,'Add':22,'Object':37,'Mesh':30,'Vertex':36,'Edge':28,'Face':27,'UV':17}
        cls.boxes=cls.look['header_boxes'](False,W.get,1.0417)

    def test_default_header_is_trusted(self):
        self.assertIsNone(self.look['header_doubt'](self.boxes,1311,0.,False,True,False))

    def test_each_doubt(self):
        d=self.look['header_doubt'];b=self.boxes
        self.assertEqual(d(b,1311,0.,True,True,False),'language')
        self.assertEqual(d(b,1311,0.,False,False,False),'collapsed')
        self.assertEqual(d(b,1311,0.,False,True,True),'addon')
        self.assertEqual(d(b,1311,40.,False,True,False),'scrolled')
        self.assertEqual(d(b,300,0.,False,True,False),'narrow')

    def test_toolbar_doubt(self):
        d=self.look['toolbar_doubt']
        self.assertIsNone(d((10,40),800,760,824))
        self.assertEqual(d(None,0,0,824),'unknown')
        self.assertEqual(d((900,40),-80,-120,824),'scrolled')
