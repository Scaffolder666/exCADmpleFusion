"""Computed steps + AI teaching (pure). The AI can never change geometry, and
its omissions or misorderings are repaired into a valid lesson."""
import copy
try:
    import numpy as np
except ImportError:
    np=None
import sys
import unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'extension'))
import runpy
import types
import computed_lesson as cl
engine=types.SimpleNamespace(**runpy.run_path(str(HERE.parent/'src'/'native_tutorial'/'engine.py')))


def lesson():
    def step(i,group,op,args,select='keep'):
        return {'id':f's{i}','group':group,'operator':op,'args':args,'select':select,'mode':'EDIT_MESH','title':op}
    steps=[step(1,'stock','transform.resize',{'value':[2.,1.,.5]},'all_faces'),
           step(2,'body1','mesh.primitive_cube_add',{'size':1.,'location':[0.,0.,.2]}),
           step(3,'body1','transform.resize',{'value':[3.5,1.8,.9]}),
           step(4,'body1','mesh.intersect_boolean',{'operation':'DIFFERENCE','solver':'FLOAT'}),
           step(5,'fillet 6','mesh.bevel',{'offset':.2,'segments':6},{'edges_on':[[[1,1,-1],[1,1,1]]]}),
           step(6,'hole1','mesh.primitive_cylinder_add',{'radius':.1,'depth':.6,'location':[0.,0.,0.],'rotation':[0.,0.,0.],'vertices':32}),
           step(7,'hole1','mesh.intersect_boolean',{'operation':'DIFFERENCE','solver':'FLOAT'})]
    return {'format':engine.FORMAT,'title':'Part','base':{'kind':'cube'},'steps':steps,
            'source_scale':{'center_mm':[0,0,0],'mm_per_unit':22.5},'simplified':[]}


class MergeTests(unittest.TestCase):
    def test_geometry_is_never_changed_by_the_ai(self):
        src=lesson()
        reply={'decisions':[{'title':'Shell','groups':['stock','body1','fillet 6','hole1'],'script':[]}],
               'groups':{'body1':{'title':'Cavity','tool_why':'Cut once instead of modeling walls.'}},
               'steps':[{'id':'s4','operator':'mesh.delete','args':{}}]}
        out=cl.merge(copy.deepcopy(src),reply)
        for a,b in zip(src['steps'],out['steps']):
            self.assertEqual((a['operator'],a['args'],a['select']),(b['operator'],b['args'],b['select']))
        engine.validate_spec(out)

    def test_routine_steps_name_what_they_make(self):
        # User request 2026-12-19: never a nameless 'Add a cube'.
        L=lesson();L['steps'][1]['title']='Add cube';L['steps'][5]['title']='Add cylinder'
        L['steps'].insert(6,dict(L['steps'][2],id='s6b',group='hole1',title='Move into place'))
        out=cl.merge(L,{'groups':{'body1':{'title':'Inner cavity'},'hole1':{'title':'M5 screw hole'}}})
        t={s['id']:s['title'] for s in out['steps']}
        self.assertEqual(t['s2'],'Add a cube for the inner cavity')
        self.assertEqual(t['s6'],'Add a cylinder for the M5 screw hole')
        self.assertEqual(t['s6b'],'Move the cylinder into place')
        # a verb title is not glued after 'for the'; a second cut says which shape it uses
        L=lesson();L['steps'][1]['title']='Add cube'
        out=cl.merge(L,{'groups':{'body1':{'title':'Carve the recess'}}})
        self.assertEqual(out['steps'][1]['title'],'Add cube')
        L=lesson();L['steps'][5]['title']='Add cone'
        L['steps'][6:6]=[dict(L['steps'][6],id='s7a'),dict(L['steps'][5],id='s6c',title='Add cylinder')]
        out=cl.merge(L,{'groups':{'hole1':{'title':'Screw hole'}}})
        self.assertEqual([s['title'] for s in out['steps'][5:]],['Add a cone for the screw hole','Cut the cone out','Add a cylinder for the screw hole','Screw hole'])
        out=cl.merge(lesson(),{})        # no AI titles: titles unchanged
        self.assertEqual(out['steps'][1]['title'],'mesh.primitive_cube_add')

    def test_out_of_order_and_missing_groups_are_repaired(self):
        reply={'decisions':[{'title':'Holes','groups':['hole1']},{'title':'Body','groups':['stock','body1']}]}
        out=cl.merge(lesson(),reply)
        engine.validate_spec(out)
        self.assertEqual([s for d in out['decisions'] for s in d['step_ids']],[f's{i}' for i in range(1,8)])

    def test_bad_beats_are_repaired_or_dropped(self):
        reply={'decisions':[{'title':'Body','groups':['stock','body1','fillet 6','hole1'],'script':[
            {'step_id':'s4','phase':'WHY','target':'body1','speech':'Uniform walls print reliably.'},
            {'step_id':'s99','phase':'WHY','speech':'Not a step.'},
            {'step_id':'s2','phase':'DANCE','speech':'Not a phase.'}]}]}
        out=cl.merge(lesson(),reply)
        engine.validate_spec(out)
        script=out['decisions'][0]['script']
        self.assertEqual([(b['step_id'],b['target']) for b in script],[('s4','result')])

    def test_both_lengths_are_kept(self):
        reply={'decisions':[{'title':'Body','groups':['stock','body1','fillet 6','hole1'],'script':[
            {'step_id':'s4','phase':'WHY','target':'result','speech':'Uniform walls cool evenly, so the box does not warp.',
             'speech_short':'Even walls stop warping.'}]}]}
        out=cl.merge(lesson(),reply)
        engine.validate_spec(out)
        self.assertEqual(out['decisions'][0]['script'][0]['speech_short'],'Even walls stop warping.')

    def test_every_decision_speaks(self):
        out=cl.merge(lesson(),{})
        engine.validate_spec(out)
        self.assertTrue(all(b['speech'] for d in out['decisions'] for b in d['script']))

    def test_mechanics_are_exact_in_mm(self):
        out=cl.merge(lesson(),{})
        st={s['id']:s for s in out['steps']}
        self.assertEqual((st['s5']['tool'],st['s5']['shortcut']),('Bevel','Ctrl+B'))
        self.assertIn('4.5 mm',st['s5']['how'])
        self.assertIn('radius 2.25 mm',st['s6']['how'])
        self.assertEqual(st['s4']['teaching']['emphasis'],'key')
        self.assertEqual(st['s2']['teaching']['emphasis'],'routine')


class SelectorTests(unittest.TestCase):
    def test_edges_on_selector(self):
        self.assertTrue(engine.valid_selector({'edges_on':[[[0,0,0],[0,0,1]]]}))
        for bad in ({'edges_on':[]},{'edges_on':[[[0,0,0]]]},{'edges_on':[[[0,0,'x'],[0,0,1]]]},{'faces':[]},'nowhere'):
            self.assertFalse(engine.valid_selector(bad),bad)
        self.assertTrue(engine.valid_selector('linked'))


def recipe_lesson():
    """Blender-habit steps (decompose recipes): floor plan, Inset wall, one
    cutter + Shift+D copies, Boolean on all loose cutters."""
    def step(i,group,op,args,select='keep'):
        return {'id':f's{i}','group':group,'operator':op,'args':args,'select':select,'mode':'EDIT_MESH','title':op}
    steps=[step(1,'floor plan','transform.resize',{'value':[2.,1.,1.]},'all_faces'),
           step(2,'floor plan','transform.resize',{'value':[1.,1.333,1.]}),
           step(3,'floor plan','mesh.extrude_region_move',{'distance':1.333}),
           step(4,'wall','mesh.inset',{'thickness':.1067},'top_face'),
           step(5,'wall','mesh.extrude_region_move',{'distance':-1.2267}),
           step(6,'holes','mesh.primitive_cylinder_add',{'radius':.05,'depth':.6,'location':[-1.,-.5,.9],'rotation':[0.,0.,0.],'vertices':32}),
           step(7,'holes','mesh.duplicate_move',{'value':[0.,1.,0.]}),
           step(8,'holes','mesh.intersect_boolean',{'operation':'DIFFERENCE','solver':'FLOAT'},'loose_parts')]
    return {'format':engine.FORMAT,'title':'Tray','base':{'kind':'plane'},'steps':steps,
            'source_scale':{'center_mm':[0,0,0],'mm_per_unit':22.5},'simplified':[]}


class RecipeTests(unittest.TestCase):
    def test_recipe_lesson_is_valid_and_kept(self):
        src=recipe_lesson()
        out=cl.merge(copy.deepcopy(src),{'decisions':[{'title':'Tray','groups':['floor plan','wall','holes']}]})
        engine.validate_spec(out)
        self.assertEqual([s['operator'] for s in src['steps']],[s['operator'] for s in out['steps']])
        self.assertEqual(out['base'],{'kind':'plane'})

    def test_recipe_mechanics_read_like_blender(self):
        steps=recipe_lesson()['steps']
        how=[cl.mechanics(s,22.5) for s in steps]
        self.assertEqual(how[0][2],'S, X, then type 2: 90 mm along X.')     # one axis at a time, as in Blender
        self.assertEqual(how[1][2],'S, Y, then type 1.333: 60 mm along Y.')
        self.assertEqual(how[2][:2],('Extrude','E'));self.assertIn('30 mm up',how[2][2])
        self.assertEqual(how[3][:2],('Inset Faces','I'));self.assertIn('2.4 mm',how[3][2])
        self.assertIn('27.6 mm down',how[4][2])
        self.assertEqual(how[6][:2],('Duplicate','Shift+D'));self.assertIn('Y 22.5 mm',how[6][2])
        self.assertIn('every cutter',how[7][2])

    def test_shapes_are_added_at_the_cursor_then_moved(self):
        add={'id':'s1','group':'holes','operator':'mesh.primitive_cylinder_add','select':'keep',
             'args':{'radius':.05,'depth':.6,'location':[0.,0.,0.],'rotation':[0.,0.,0.],'vertices':32}}
        move={'id':'s2','group':'holes','operator':'transform.translate','select':'keep','args':{'value':[-1.,0.,.5]}}
        self.assertIn('3D cursor',cl.describe_groups({'steps':[add,move],'source_scale':{'center_mm':[0,0,0],'mm_per_unit':22.5}})[0]['operations'][0])
        self.assertEqual(cl.mechanics(move,22.5),('Move','G','G, then move it X -22.5, Z 11.2 mm into place.'))

    def test_duplicate_and_loose_parts_are_accepted(self):
        self.assertTrue(engine.valid_selector('loose_parts'))
        self.assertTrue(engine.is_legacy_step({'operator':'mesh.duplicate_move','args':{'value':[0.,1.,0.]}}))
        bad=recipe_lesson();bad['steps'][6]['args']={'value':[0.,1.]}
        with self.assertRaises(ValueError):engine.validate_spec(bad)


try:
    import cadquery as cq
except ImportError:
    cq=None


@unittest.skipUnless(cq,'needs CadQuery (stepenv)')
class DesignerPartTests(unittest.TestCase):
    """Designer parts with big soft radii decompose into Blender habits."""
    def test_soap_dish_is_a_tray_with_natural_inner_corners(self):
        import tempfile,decompose
        L,W,H,wall,floor,r=110.,76.,20.,3.,4.,26.
        dish=cq.Workplane('XY').box(L,W,H,centered=(True,True,False)).edges('|Z').fillet(r)
        pocket=cq.Workplane('XY').workplane(offset=floor).box(L-2*wall,W-2*wall,H,centered=(True,True,False)).edges('|Z').fillet(r-wall)
        with tempfile.TemporaryDirectory() as d:
            path=d+'/dish.step';cq.exporters.export(dish.cut(pocket),path)
            lesson=decompose.decompose(path)[0]
        ops=[(s['group'],s['operator']) for s in lesson['steps']]
        self.assertEqual(lesson['base'],{'kind':'plane'})
        self.assertEqual([o for _,o in ops],['transform.resize','transform.resize','mesh.extrude_region_move','mesh.bevel',
                                            'mesh.inset','mesh.extrude_region_move'])

        self.assertEqual([[v!=1. for v in s['args']['value']] for s in lesson['steps'][:2]],[[True,False,False],[False,True,False]])   # S X, then S Y
        self.assertEqual(lesson['not_removed'],{'holes':0,'blends':0})
        self.assertFalse(lesson['simplified'])


class CopyHowTests(unittest.TestCase):
    def test_copying_every_cutter_says_to_select_them_first(self):
        step={'operator':'mesh.duplicate_move','select':'loose_parts','args':{'value':[0.,1.,0.]}}
        how=cl.mechanics(step,10.)[2]
        self.assertIn('Select every cutter',how);self.assertIn('Shift+D',how);self.assertIn('Y 10',how)
        step['select']='keep'
        self.assertTrue(cl.mechanics(step,10.)[2].startswith('Shift+D'))


def _D():
    import decompose   # sets the tutorial path
    import native_tutorial.tutorial.generation.decompose as D
    return D


@unittest.skipUnless(cq,'needs CadQuery (stepenv)')
class ArrayCopyTests(unittest.TestCase):
    """Repeated features are copied a row at a time, and a row doubles by
    selecting every cutter so far (benchmark 2026-12-15: a 9 x 23 hole grid)."""
    def test_doubling_takes_fewest_copies(self):
        decompose=_D()
        self.assertEqual(len(decompose._doubling(16)),4)          # 1 -> 2 -> 4 -> 8 -> 16
        self.assertEqual(len(decompose._doubling(9)),4)           # 3 by hand, then 6, then 9
        self.assertEqual(len(decompose._doubling(5)),4)           # a prime row is copied one by one

    def test_hole_grid_needs_a_dozen_copies_not_206(self):
        decompose=_D()
        locs=sorted([[x*.13,y*.13,0.] for y in range(23) for x in range(9)])
        firsts=[{'operator':'mesh.primitive_cylinder_add','args':{}},{'operator':'transform.translate','args':{'value':locs[0]}}]
        plan=decompose._grid_plan(locs,firsts)
        steps=sum(len(v) if k=='extra' else 1 for k,v in plan)
        self.assertLessEqual(steps,20)
        # replay: every grid place is covered exactly once
        made=[np.array(locs[0])];new=[0]
        for kind,v in plan:
            if kind=='extra':
                made.append(np.array(v[-1]['args']['value']));new=[len(made)-1];continue
            src=range(len(made)) if kind=='all' else new
            add=[made[i]+v for i in src];new=list(range(len(made),len(made)+len(add)));made+=add
        self.assertEqual(sorted(map(tuple,np.round(made,4))),sorted(map(tuple,np.round(locs,4))))

    def test_not_a_grid_keeps_one_copy_each(self):
        decompose=_D()
        self.assertIsNone(decompose._grid_plan([[0,0,0],[1,0,0],[3,0,0]],[]))

    def test_identical_windows_are_one_cube_and_copies(self):
        import tempfile,decompose
        plate=cq.Workplane('XY').box(60,40,4)
        for x in (-20,0,20):
            for y in (-10,10):
                plate=plate.cut(cq.Workplane('XY').box(8,6,10).translate((x,y,0)))
        with tempfile.TemporaryDirectory() as d:
            path=d+'/plate.step';cq.exporters.export(plate,path)
            lesson=decompose.decompose(path)[0]
        ops=[s['operator'] for s in lesson['steps']]
        self.assertEqual(ops.count('mesh.primitive_cube_add'),1)
        self.assertEqual(ops.count('mesh.intersect_boolean'),1)
        self.assertLessEqual(ops.count('mesh.duplicate_move'),3)
        self.assertEqual(lesson['steps'][-1]['select'],'loose_parts')


@unittest.skipUnless(cq,'needs CadQuery (stepenv)')
class RoundProfileTests(unittest.TestCase):
    """Outer rounds (discs, bosses, round ends) are added as whole cylinders,
    not carved with boxes; no cut takes the whole block (benchmark 2026-12-15)."""
    def decompose(self,shape):
        import tempfile,decompose
        with tempfile.TemporaryDirectory() as d:
            path=d+'/part.step';cq.exporters.export(shape,path)
            return decompose.decompose(path)[0]

    def test_cylinder_is_a_block_intersected_with_a_cylinder(self):
        lesson=self.decompose(cq.Workplane('XY').circle(15).extrude(30))
        ops=[s['operator'] for s in lesson['steps']]
        self.assertLessEqual(len(ops),8)
        self.assertEqual(ops[-2:],['mesh.primitive_cylinder_add','mesh.intersect_boolean'])   # centred: no move
        self.assertEqual(lesson['steps'][-1]['args']['operation'],'INTERSECT')
        self.assertFalse(lesson['simplified'])

    def test_stepped_shaft_adds_its_steps(self):
        shaft=cq.Workplane('XY').circle(15).extrude(10).faces('>Z').workplane().circle(10).extrude(20).faces('>Z').workplane().circle(5).extrude(15)
        lesson=self.decompose(shaft)
        unions=[s for s in lesson['steps'] if s['operator']=='mesh.intersect_boolean' and s['args']['operation']=='UNION']
        self.assertEqual(len(unions),2)
        self.assertLessEqual(len(lesson['steps']),20)

    def test_round_boss_is_one_cylinder(self):
        part=cq.Workplane('XY').box(60,40,8).union(cq.Workplane('XY').circle(10).extrude(20).translate((0,0,4)))
        lesson=self.decompose(part)
        cylinders=[s for s in lesson['steps'] if s['operator']=='mesh.primitive_cylinder_add']
        self.assertEqual(len(cylinders),1)
        self.assertLessEqual(len(lesson['steps']),30)
        self.assertFalse(lesson['simplified'])

    def test_no_cut_takes_the_whole_block(self):
        import decompose
        shaft=cq.Workplane('XY').box(40,40,6).union(cq.Workplane('XY').circle(6).extrude(30).translate((14,14,3)))
        lesson=self.decompose(shaft)
        scale=lesson['source_scale']['mm_per_unit']
        self.assertLessEqual(len(lesson['steps']),decompose.__dict__.get('MAX_STEPS',80))
        for s in lesson['steps']:
            if s['operator']=='transform.resize' and s['group']!='stock':
                self.assertFalse(all(v*scale>=40 for v in s['args']['value']))


class ComputedPromptTests(unittest.TestCase):
    """The explanation prompt shares the player's teaching rules and forbids geometry edits."""
    def test_prompt(self):
        src=(HERE.parent/'src'/'native_tutorial'/'tutorial'/'generation'/'worker.py').read_text(encoding='utf8')
        self.assertIn('TEACHING_RULES+COMPUTED_RULES',src)
        self.assertIn('do NOT write steps, operators, args or selections',src)
        self.assertIn('speech_short (concise: the same idea, at most 10 words)',src.split('COMPUTED_RULES=')[1])
        rules=src.split('COMPUTED_RULES=')[1].split('def explain_computed')[0]
        for habit in ('Inset then Extrude down','Shift+D','single Boolean','Boolean, Bevel or Inset step','selecting every cutter so far'):
            self.assertIn(habit,rules)


class SelectionWordsTests(unittest.TestCase):
    """The learner is never told to select everything on a step that works on
    one piece ('linked'): a later Boolean would then have no tool (przegub2,
    2026-12-18). Holds for any lesson, whatever model it came from."""
    OPS=runpy.run_path(str(HERE.parent/'src'/'native_tutorial'/'op_actions.py'))
    PIECE_OPS=('mesh.normals_make_consistent','mesh.remove_doubles','mesh.edge_face_add','mesh.extrude_region')

    def step(self,op,select):
        frame={'vertices':[[0,0,0],[1,0,0],[1,1,0],[0,1,0]],'faces':[[0,1,2,3]],'selected_faces':[0]}
        return {'id':'s','operator':op,'args':{'inside':False} if 'normals' in op else {},'select':select,
                'mode':'EDIT_MESH','frames':[frame,frame]}

    def words(self,st):
        texts=[cl.mechanics(st,10.)[2]]+[x.get(k,'') for x in self.OPS['sub_actions'](st,10.) for k in ('say','you')]
        return ' '.join(texts)

    def test_linked_steps_say_select_linked(self):
        for op in self.PIECE_OPS:
            text=self.words(self.step(op,'linked'))
            self.assertNotIn('Select all',text,op);self.assertNotIn('everything selected',text,op)
            self.assertIn('Ctrl+L',text,op)

    def test_whole_mesh_steps_keep_select_all(self):
        for op in ('mesh.normals_make_consistent','mesh.remove_doubles','mesh.edge_face_add'):
            self.assertIn('Select all (A)',cl.mechanics(self.step(op,'all_faces'),10.)[2],op)
        subs=self.OPS['sub_actions'](self.step('mesh.normals_make_consistent','all_faces'),10.)
        self.assertTrue(subs[0]['you'].startswith('With everything selected'))


if __name__=='__main__':
    unittest.main()
