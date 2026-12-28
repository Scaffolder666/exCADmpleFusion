"""Run: python -m unittest discover -s tests -v"""
import ast
import importlib.util
import copy
import json
import math
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def load_pure(name):
    path=ROOT/'src/native_tutorial'/(name+'.py')
    spec=importlib.util.spec_from_file_location('pure_'+name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module

engine=load_pure('engine')
starter=load_pure('starter')
hud=load_pure('viewport_hud')
sys.path.insert(0,str(ROOT/'src'))
from native_tutorial.tutorial.modules.design_goal import turn_context
from native_tutorial.tutorial.modules.orientation import (
    present as present_orientation, greeting as orientation_greeting,
    overview_text as orientation_overview_text,
)


class AuthoredNativeTutorialTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads((ROOT/'src/native_tutorial/tutorial/content/phone_stand/lesson.json').read_text())

    def test_blender_builtin_operators_explicit(self):
        valid=engine.validate_spec(self.spec)
        # From Blender's default cube (2026-12-08): flatten it, Loop Cut the top, then the original six.
        self.assertEqual(valid['base'],{'kind':'cube'})
        # The lip is inset, moved to the front edge, then raised (2026-12-14).
        self.assertEqual(len(valid['steps']),9)
        ops=[step['operator'] for step in valid['steps']]
        self.assertEqual(ops,[
            'transform.resize','mesh.loopcut_slide','mesh.extrude_region_move','transform.translate','mesh.bevel','mesh.inset',
            'transform.translate','mesh.extrude_region_move','mesh.intersect_boolean'])
        self.assertTrue(all(s.get('why_source')=='authored-example' for s in valid['steps']))

    def test_scale_reason_and_tool_are_introduced_once_each(self):
        step=next(s for s in self.spec['steps'] if s['id']=='base-scale')
        # Goal first in the intro, the tool's reason once in tool_intro (2026-12-14).
        self.assertIn('broad footprint',step['intro'])
        self.assertIn('low base',step['intro'])
        self.assertNotIn('width, depth and thickness',step['intro'])
        self.assertIn('width, depth and thickness separately',step['tool_intro'])
        self.assertNotIn('Scale tool',step['tool_intro'])

    def test_completed_turn_context_uses_step_why_and_matching_visual(self):
        lesson={'steps':[{'id':'a','why':'first','teaching':{'emphasis':'key'}},
                         {'id':'b','why':'second','teaching':{'emphasis':'key'}}],
                'decisions':[{'script':[{'step_id':'b','phase':'WHY','image':'visuals/b.png',
                                         'image_caption':'Compare the open route.'}]}]}
        self.assertEqual(turn_context(lesson,1,1),{'step_id':'b','reasoning':'second',
                         'image':'visuals/b.png','caption':'Compare the open route.'})
        self.assertEqual(turn_context(lesson,0,1)['step_id'],'a')
        self.assertIsNone(turn_context({'steps':[{'id':'x'}]},0,0))
        bevel=next(b for d in self.spec['decisions'] for b in d.get('script',[]) if b.get('step_id')=='back-bevel')
        self.assertEqual(bevel['image'],'visuals/bevel_layer_steps.png')

    def test_phone_stand_opening_pairs_design_reason_with_live_focus(self):
        lesson={'title':'Phone Stand'}
        beats=[present_orientation(lesson,i) for i in range(8)]
        self.assertEqual([beat['visual_focus'] for beat in beats],[
            'whole_model','leaning_back','base','blender_interface','blender_view',
            'blender_toolbar','blender_mode','excam_panel'])
        self.assertEqual([beat['guidance_type'] for beat in beats],[
            'design_task','design_reasoning','design_reasoning','interface_overview',
            'interface_function','interface_function','interface_function','teaching_layer_orientation'])
        self.assertTrue(all(beat['participation']=='OBSERVE' for beat in beats))
        self.assertTrue(all(beat['learner_action']=='observe the current focus' for beat in beats))
        self.assertEqual([beat['teacher_action'] for beat in beats],[
            'frame_model','move_camera_to_focus','move_camera_to_focus','frame_workspace',
            'frame_interface_region','frame_interface_region','frame_interface_region','frame_interface_region'])
        self.assertEqual([beat['visual_cue']['kind'] for beat in beats],[
            'whole_model','geometry_focus','geometry_focus','workspace_overview',
            'region_outline','region_outline','control_focus','region_outline'])
        self.assertEqual([beat['visual_cue']['accent'] for beat in beats[1:]],['yellow']*7)
        self.assertTrue(all(beat['visual_cue']['dim_surroundings'] and beat['visual_cue']['arrow']
                            for beat in beats[1:3]))
        self.assertIn('Let’s design a phone stand',beats[0]['text'])
        self.assertEqual(orientation_greeting(lesson),beats[0]['text'])
        self.assertTrue(all(beat['text'] in orientation_overview_text(lesson) for beat in beats))
        self.assertIn('lean backward',beats[1]['text'])
        self.assertNotIn('base',beats[1]['text'].lower())
        self.assertIn('A broad, low base',beats[2]['text'])
        self.assertIn('why we use particular Blender tools',beats[3]['text'])
        self.assertIn('This 3D view',beats[4]['text'])
        self.assertIn('Object Mode',beats[6]['text'])
        self.assertIn('Edit Mode',beats[6]['text'])
        self.assertIn('EXCAMPLE, our guide inside Blender',beats[7]['text'])
        self.assertNotIn('This is the back',beats[1]['text'])
        self.assertEqual([beat['index'] for beat in beats],list(range(8)))

    def test_phone_stand_participant_instructions_are_visual_and_unambiguous(self):
        by_id={step['id']:step for step in self.spec['steps']}
        self.assertEqual(by_id['base-scale']['select'],'all_faces')
        # The cube's initial selection is said where it is selected (select_say), 2026-12-14.
        self.assertIn('starts with every face selected',by_id['base-scale']['select_say'])
        self.assertIn('orange shows',by_id['base-scale']['select_say'])
        self.assertNotIn('1.65',by_id['base-scale']['how'])
        self.assertEqual(by_id['cable-notch']['select'],'keep')
        self.assertIn('only the cutter',by_id['cable-notch']['selection_why'])
        self.assertIn('four top edges',by_id['back-bevel']['select_say'])
        self.assertIn('Adjust Last Operation panel',by_id['back-bevel']['how'])

    def test_loop_cut_step(self):
        # Ctrl+R on the side edges (2026-12-08): validated, hover-picked, shown with its slide factor.
        cut=next(s for s in self.spec['steps'] if s['operator']=='mesh.loopcut_slide')
        self.assertEqual(cut['args']['axis'],'Y')
        self.assertTrue(engine.is_legacy_step(cut))
        bad=copy.deepcopy(self.spec);next(s for s in bad['steps'] if s['id']=='back-cut')['args']['factor']=1.5
        with self.assertRaises(ValueError):engine.validate_spec(bad)
        bad=copy.deepcopy(self.spec);next(s for s in bad['steps'] if s['id']=='back-cut')['args']['axis']='W'
        with self.assertRaises(ValueError):engine.validate_spec(bad)
        look=load_pure('blender_look')
        self.assertEqual(look.header_text(cut,.5),'Number of Cuts: 1   Factor: 0.3260')
        self.assertEqual(look.redo_rows(cut),[('Number of Cuts','1'),('Factor','0.652')])
        self.assertIn('mesh.loopcut_slide',look.HOVER_OPERATORS)
        self.assertEqual(look.TOOL_TIERS['mesh.loopcut_slide'],'advanced')

    def test_disallow_arbitrary_native_code_and_unsupported_commands(self):
        data=copy.deepcopy(self.spec)
        data['steps'][0]['operator']='wm.open_mainfile'
        with self.assertRaises(ValueError):engine.validate_spec(data)
        data=copy.deepcopy(self.spec)
        data['steps'][0]['args']={'__import__':'os'}
        with self.assertRaises(ValueError):engine.validate_spec(data)
        data=copy.deepcopy(self.spec)
        data['steps'][0]['select']='execute_python'
        with self.assertRaises(ValueError):engine.validate_spec(data)

    def test_reject_malformed_schema_and_unverified_design_rationale(self):
        d=copy.deepcopy(self.spec)
        d['steps'][0]['why_source']='AI-inferred-from-geometry'
        with self.assertRaises(ValueError):engine.validate_spec(d)
        d=copy.deepcopy(self.spec)
        d['steps'].append(d['steps'][0])
        with self.assertRaises(ValueError):engine.validate_spec(d)
        d=copy.deepcopy(self.spec)
        d['steps'][0]['duration']=-12
        with self.assertRaises(ValueError):engine.validate_spec(d)
        d=copy.deepcopy(self.spec)
        d['steps'][0]['args']={'distance':float('nan')}
        with self.assertRaises(ValueError):engine.validate_spec(d)

    def test_practice_mesh_is_watertight_and_has_selectable_rear_face(self):
        vertices,faces=starter.practice_mesh()
        self.assertEqual(len(vertices),12)
        self.assertEqual(len(faces),10)
        counts=Counter()
        for f in faces:
            for a,b in zip(f,f[1:]+f[:1]):counts[tuple(sorted((a,b)))]+=1
        self.assertTrue(all(n==2 for n in counts.values()))
        rear_top=[f for f in faces if all(abs(vertices[i][2]-starter.THICKNESS)<1e-5
                       and vertices[i][1]>=starter.REAR_Y-1e-5 for i in f)]
        self.assertEqual(len(rear_top),1)

    def test_gpu_geometry_reconstructed_from_compiled_operator_snapshots(self):
        frame={'vertices':[[0,0,0],[1,0,0],[1,1,0],[0,1,0]],
               'faces':[[0,1,2,3]],'selected_faces':[0],
               'triangles':[[0,1,2],[0,2,3]],'triangle_faces':[0,0],
               'selected_edges':[[0,1]],'target':[.5,.5,0]}
        regular,highlight,edges=engine.triangles(frame)
        self.assertEqual(len(regular),0)
        self.assertEqual(len(highlight),6)
        self.assertEqual(len(edges),8)
        self.assertEqual(engine.selected_centroid(frame),[.5,.5,0])

    def test_native_compiler_actually_calls_bpy_ops(self):
        src=(ROOT/'src/native_tutorial/tutorial/compiler/native_compiler.py').read_text()
        ops=['mesh.extrude_region_move','mesh.bevel','mesh.inset',
             'transform.translate','transform.rotate','transform.resize','mesh.subdivide']
        for op in ops:self.assertIn('bpy.ops.'+op,src)
        self.assertIn('bpy.ops.object.mode_set',src)
        self.assertIn('bmesh.from_edit_mesh',src)
        self.assertNotIn('eval(',src)
        self.assertNotIn('exec(',src)

    def test_compiled_timeline_seeking_across_steps_and_phases(self):
        f={'vertices':[[0,0,0],[1,0,0],[0,1,0]],
           'faces':[[0,1,2]],'selected_faces':[0]}
        compiled={'format':engine.COMPILED_FORMAT,'steps':[
            dict(s,frames=[copy.deepcopy(f) for _ in range(5)]) for s in self.spec['steps']]}
        engine.validate_compiled(compiled)
        self.assertGreater(engine.total_seconds(compiled),20)
        at=engine.position(compiled,.01)
        self.assertEqual(at['stage'],'TOOL')
        self.assertEqual(at['sample'],0)
        at=engine.position(compiled,.6*float(self.spec['steps'][0].get('duration',10)))
        self.assertEqual(at['stage'],'OPERATE')
        self.assertGreater(at['sample'],0)
        at=engine.position(compiled,engine.total_seconds(compiled))
        self.assertEqual(at['stage'],'WHY')
        self.assertEqual(at['index'],len(self.spec['steps'])-1)
        self.assertEqual(at['sample'],4)
        p=engine.position(compiled,engine.step_start(compiled,5))
        self.assertEqual(p['step']['operator'],'mesh.inset')

    def test_player_never_mutates_learner_scene(self):
        source=(ROOT/'src/native_tutorial/tutorial/runtime/blender_adapter.py').read_text()
        # Legacy mutating operators and modes are gone from the Player.
        for legacy in ('EXCAD_OT_apply_step','EXCAD_OT_practice','FollowSession','PREVIEW','OVERLAY',
                       'bpy.ops.mesh.','bpy.data.objects.new','from_pydata','select_set('):
            self.assertNotIn(legacy,source)
        self.assertIn('viewport_hud.PlayerHUD',source)
        self.assertIn('modal_handler_add',source)
        self.assertIn("{'PASS_THROUGH'}",source)
        self.assertIn("'POST_VIEW'",source)
        self.assertIn("'POST_PIXEL'",source)
        compiler=(ROOT/'src/native_tutorial/tutorial/runtime/compilation.py').read_text()
        self.assertIn('subprocess.Popen',compiler)
        self.assertIn('--background',compiler)


class ViewportHUDTests(unittest.TestCase):
    def setUp(self):
        self.player=hud.PlayerHUD()
        self.state={'steps':[{'title':f'Operation {i}'} for i in range(80)],
                    'index':0,'stage':'TOOL','ready':True,
                    'elapsed':5,'total':800,'speed':1}
        self.actions=[]

    def layout(self):
        return self.player.layout(1100,800,self.state)

    def event(self,kind,value,x,y):
        e=type('Event',(),{'type':kind,'value':value})()
        return self.player.handle(e,x,y,1100,800,self.state,
                                  lambda a,v:self.actions.append((a,v)))

    def click(self,action,value=None):
        _,items,_=self.layout()
        item=next(i for i in items if i['action']==action and
                  (value is None or i['value']==value))
        x,y,w,h=item['rect']
        self.assertTrue(self.event('LEFTMOUSE','PRESS',x+w/2,y+h/2))
        self.assertTrue(self.event('LEFTMOUSE','RELEASE',x+w/2,y+h/2))

    def test_direct_chapter_navigation(self):
        _,items,_=self.layout()
        visible=[i['value'] for i in items if i['action']=='STEP']
        self.click('STEP',visible[-1])
        self.assertEqual(self.actions[-1],('STEP',visible[-1]))
        self.assertFalse(any(i['action'] in ('PHASE','INCLUDE','REPEAT') for i in items))

    def test_scroll_and_native_events_pass_through(self):
        (x,y,w,h),_,max_scroll=self.layout()
        self.assertGreater(max_scroll,60)
        self.assertTrue(self.event('WHEELDOWNMOUSE','PRESS',x+50,y+h/2))
        self.assertGreater(self.player.scroll,0)
        self.assertFalse(self.event('WHEELDOWNMOUSE','PRESS',2,2))
        self.assertFalse(self.event('LEFTMOUSE','PRESS',2,2))
        self.assertFalse(self.event('E','PRESS',x+50,y+h/2))
        self.assertFalse(self.event('MIDDLEMOUSE','PRESS',x+50,y+h/2))
        self.player.scroll=max_scroll
        _,items,_=self.layout()
        self.assertTrue(any(i['action']=='STEP' and i['value']==79 for i in items))

    def test_drag_collapse_resize_and_seek(self):
        (x,y,w,h),_,_=self.layout()
        self.assertTrue(self.event('LEFTMOUSE','PRESS',x+30,y+h-15))
        self.assertTrue(self.event('MOUSEMOVE','NOTHING',x-100,y+h-45))
        self.assertTrue(self.event('LEFTMOUSE','RELEASE',x-100,y+h-45))
        self.assertLess(self.layout()[0][0],x)
        self.click('COLLAPSE')
        self.assertAlmostEqual(self.layout()[0][3],42*self.player._scale(1100,800))
        self.click('COLLAPSE')
        self.assertGreater(self.layout()[0][3],42*self.player._scale(1100,800))
        (x,y,w,h),_,_=self.layout()
        self.assertTrue(self.event('LEFTMOUSE','PRESS',x+w-8,y+8))
        self.assertTrue(self.event('MOUSEMOVE','NOTHING',x+w+42,y-32))
        self.assertTrue(self.event('LEFTMOUSE','RELEASE',x+w+42,y-32))
        self.assertGreater(self.layout()[0][2],w)
        self.click('SEEK')
        self.assertEqual([a for a,_ in self.actions[-2:]],['SEEK','SETTLE'])      # let go: that step begins
        self.assertAlmostEqual(self.actions[-2][1],.5)
        self.assertFalse(self.event('MOUSEMOVE','NOTHING',2,2))

    def test_layout_stays_in_viewport_after_resize(self):
        self.player.x=-500
        self.player.top=3000
        panel,_,_=self.player.layout(500,400,self.state)
        x,y,w,h=panel
        self.assertGreaterEqual(x,0)
        self.assertGreaterEqual(y,0)
        self.assertLessEqual(x+w,500)
        self.assertLessEqual(y+h,400)


if __name__=='__main__':unittest.main()
