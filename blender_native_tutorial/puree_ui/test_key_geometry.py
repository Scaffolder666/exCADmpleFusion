"""Key geometry (2026-12-06): fabrication-critical measurements on synthetic
meshes in mm, each tied to the build step that makes it, and the merge that
turns every flagged finding into a spoken key step."""
import copy
import sys
import unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'extension'))
import runpy
import types
try:
    import numpy  # noqa: F401
    import key_geometry  # loads the source package path through the compatibility facade
    from native_tutorial.tutorial.generation import key_geometry as kg
except ImportError:
    kg=None
import computed_lesson as cl
engine=types.SimpleNamespace(**runpy.run_path(str(HERE.parent/'src'/'native_tutorial'/'engine.py')))


def box(lo,hi,base=0):
    """Closed box, outward triangles: (points, triangles)."""
    (x0,y0,z0),(x1,y1,z1)=lo,hi
    p=[[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]]
    q=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    t=[]
    for a,b,c,d in q:
        t+=[[a+base,b+base,c+base],[a+base,c+base,d+base]]
    return p,t


def join(*parts):
    pts,tris=[],[]
    for p,t in parts:
        n=len(pts);pts+=p;tris+=[[i+n for i in tri] for tri in t]
    return pts,tris


def lesson(groups=(('body1','mesh.intersect_boolean'),)):
    steps=[{'id':'s1','group':'stock','operator':'transform.resize','args':{'value':[1.,1.,1.]},'select':'all_faces','mode':'EDIT_MESH','title':'Scale'}]
    for g,op in groups:
        n=len(steps)+1
        steps+=[{'id':f's{n}','group':g,'operator':'mesh.primitive_cube_add','args':{'size':1.,'location':[0.,0.,0.]},'select':'keep','mode':'EDIT_MESH','title':'Add'},
                {'id':f's{n+1}','group':g,'operator':op,'args':{'operation':'DIFFERENCE','solver':'FLOAT'},'select':'keep','mode':'EDIT_MESH','title':'Cut'}]
    return {'format':engine.FORMAT,'title':'Part','base':{'kind':'cube'},'steps':steps,
            'source_scale':{'center_mm':[0,0,0],'mm_per_unit':10.},'simplified':[]}


@unittest.skipIf(kg is None,'numpy not installed')
class ProcessTests(unittest.TestCase):
    def test_process_named_or_assumed(self):
        self.assertEqual(kg.process_from_context('I will mill it on a CNC'),('cnc_milling','context'))
        self.assertEqual(kg.process_from_context('printed in PETG'),('3d_printing','context'))
        self.assertEqual(kg.process_from_context('a holder for my desk'),('3d_printing','assumed'))
        self.assertEqual(kg._material('printed in PETG'),'PETG')

    def test_issue_ids_are_cad_observer_vocabulary(self):
        self.assertEqual(set(kg.ISSUES['3d_printing']),{'print_orientation','wall_thickness_nozzle','solid_vs_shell','warping_risk'})
        self.assertEqual(set(kg.ISSUES['cnc_milling']),{'internal_corners','tool_access','undercuts'})


@unittest.skipIf(kg is None,'numpy not installed')
class MeasureTests(unittest.TestCase):
    def find(self,key,issue):
        return [f for f in key['findings'] if f['issue_id']==issue]

    def test_thin_plate_is_flagged(self):
        p,t=box((0,0,0),(40,40,1))
        key=kg.analyze(p,t,lesson(),'PLA print')
        wall=self.find(key,'wall_thickness_nozzle')[0]
        self.assertTrue(wall['flagged'])
        self.assertAlmostEqual(wall['values']['min_wall_mm'],1.,places=1)
        self.assertFalse(self.find(key,'solid_vs_shell')[0]['flagged'])

    def test_thick_block_is_solid(self):
        p,t=box((0,0,0),(40,40,20))
        key=kg.analyze(p,t,lesson(),'',volume_mm3=32000)
        self.assertEqual(key['process_source'],'assumed')
        self.assertFalse(self.find(key,'wall_thickness_nozzle')[0]['flagged'])
        solid=self.find(key,'solid_vs_shell')[0]
        self.assertTrue(solid['flagged'])
        self.assertAlmostEqual(solid['values']['grams_solid'],round(32*1.24,1))
        self.assertTrue(self.find(key,'warping_risk')[0]['flagged'])     # four sharp bed corners

    def test_overhang_is_found_above_the_bed_only(self):
        p,t=join(box((15,15,0),(25,25,10)),box((0,0,10),(40,40,15)))   # a small table
        over=self.find(kg.analyze(p,t,lesson(),'print'),'print_orientation')
        self.assertEqual(len(over),1)
        self.assertGreater(over[0]['values']['overhang_mm2'],1000)
        self.assertFalse(self.find(kg.analyze(*box((0,0,0),(40,40,5)),lesson(),'print'),'print_orientation'))

    def test_local_finding_is_tied_to_its_build_step(self):
        # body1 sits at x 15..25 (cube size 1 at 10 mm/unit, centred at 20,20,12.5)
        L=lesson((('body1','mesh.intersect_boolean'),))
        L['steps'][1]['args']['location']=[0.,0.,0.]
        L['source_scale']['center_mm']=[20,20,12.5]
        p,t=join(box((15,15,0),(25,25,10)),box((0,0,10),(40,40,15)))
        boxes=kg.group_boxes(L,(([0,0,0]),([40,40,15])))
        self.assertEqual(kg.locate([20,20,10],boxes,40,'stock'),'body1')
        self.assertEqual(kg.locate([2,2,10],boxes,40,'stock'),'stock')
        self.assertEqual(kg.group_step(L,'body1'),'s3')

    def test_side_cut_is_not_a_deep_top_cut(self):
        p,t=box((0,0,0),(40,40,40))
        L=lesson((('slot','mesh.intersect_boolean'),))
        L['source_scale']['center_mm']=[20,20,20]
        L['steps'].insert(2,{'id':'r','group':'slot','operator':'transform.resize','args':{'value':[.2,.2,3.5]},'select':'keep','mode':'EDIT_MESH','title':'Scale'})
        L['steps'].insert(3,{'id':'m','group':'slot','operator':'transform.translate','args':{'value':[0.,0.,.5]},'select':'keep','mode':'EDIT_MESH','title':'Move'})
        top=[f for f in kg.analyze(p,t,L,'cnc')['findings'] if f['issue_id']=='tool_access']
        self.assertEqual(len(top),1)                        # 32.5 mm deep, 2 mm wide, open at the top
        self.assertEqual(top[0]['values'],{'depth_mm':32.5,'width_mm':2.})
        L['steps'][3]['args']['value']=[0.,0.,0.]          # same cutter, closed inside the block
        side=[f for f in kg.analyze(p,t,L,'cnc')['findings'] if f['issue_id']=='tool_access']
        self.assertEqual(side,[])

    def test_prompt_findings_omit_fallback_speech(self):
        key=kg.analyze(*box((0,0,0),(40,40,1)),lesson(),'print')
        short=kg.prompt_findings(key)
        self.assertEqual(short['process'],'3d_printing')
        self.assertNotIn('speech',short['findings'][0])
        self.assertIn('measured',short['findings'][0])


def flagged(step_id='s4',group='body1'):
    return {'process':'3d_printing','process_source':'assumed','findings':[
        {'issue_id':'wall_thickness_nozzle','layer':2,'flagged':True,'group':group,'step_id':step_id,
         'measured':'thinnest wall 0.9 mm','values':{},'consequence':'fewer than three perimeters',
         'speech':'This wall is only 0.9 mm, so it prints weak.','speech_short':'0.9 mm wall: too thin.'},
        {'issue_id':'warping_risk','layer':3,'flagged':False,'group':'fillet 6','step_id':'s5',
         'measured':'base corners are rounded','values':{},'consequence':'resist lifting',
         'speech':'Rounded corners stay flat.','speech_short':'Rounded corners stay flat.'}]}


class EnforceTests(unittest.TestCase):
    """The player's key steps include every flagged measured finding."""
    def setUp(self):
        sys.path.insert(0,str(HERE))
        import test_computed_lesson
        self.lesson=test_computed_lesson.lesson

    def test_missing_beat_is_added_on_the_step(self):
        L=self.lesson();L['steps'][2]['operator']='transform.translate'   # s3 routine
        out=cl.merge(L,{'decisions':[{'title':'Body','groups':['stock','body1','fillet 6','hole1'],'script':[]}]},flagged('s3'))
        engine.validate_spec(out)
        st={s['id']:s for s in out['steps']}
        self.assertEqual(st['s3']['teaching']['emphasis'],'key')
        beat=[b for b in out['decisions'][0]['script'] if b['step_id']=='s3']
        self.assertEqual(beat[0]['speech'],'This wall is only 0.9 mm, so it prints weak.')
        self.assertEqual(beat[0]['speech_short'],'0.9 mm wall: too thin.')
        self.assertTrue(beat[0]['confirm'])
        self.assertEqual(out['key_geometry']['findings'][0]['issue_id'],'wall_thickness_nozzle')

    def test_ai_beat_is_kept(self):
        reply={'decisions':[{'title':'Body','groups':['stock','body1','fillet 6','hole1'],'script':[
            {'step_id':'s4','phase':'WHY','target':'result','caption':'0.9 mm wall','speech':'At 0.9 mm the wall gets only two passes.'}]}]}
        out=cl.merge(self.lesson(),reply,flagged())
        engine.validate_spec(out)
        script=out['decisions'][0]['script']
        self.assertEqual([b['speech'] for b in script],['At 0.9 mm the wall gets only two passes.'])

    def test_beats_stay_in_build_order(self):
        reply={'decisions':[{'title':'Body','groups':['stock','body1','fillet 6','hole1'],'script':[
            {'step_id':'s7','phase':'WHY','target':'result','speech':'One hole.'}]}]}
        out=cl.merge(self.lesson(),reply,flagged())
        engine.validate_spec(out)
        self.assertEqual([b['step_id'] for b in out['decisions'][0]['script']],['s4','s7'])

    def test_unflagged_findings_add_nothing(self):
        out=cl.merge(self.lesson(),{},{'process':'3d_printing','process_source':'assumed','findings':flagged()['findings'][1:]})
        self.assertFalse(any('Rounded' in b['speech'] for d in out['decisions'] for b in d['script']))


if __name__=='__main__':
    unittest.main()
