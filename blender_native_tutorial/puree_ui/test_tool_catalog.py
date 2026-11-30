"""Blender tool catalog: generated, headless-verified, and enforced (pure checks)."""
import json
import runpy
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'
engine=runpy.run_path(str(ROOT/'engine.py'))
catalog=json.loads((ROOT/'tool_catalog.json').read_text(encoding='utf8'))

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
        lesson=json.loads((ROOT/'lesson.json').read_text(encoding='utf8'))
        self.assertTrue(all(legacy(s) for s in lesson['steps']))

if __name__=='__main__':unittest.main()
