"""Regression checks for camera guidance (F14), Blender-look teacher cues
(F11/F12) and the read-only Next preview (F16). No Blender needed."""
import ast
import math
import runpy
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'
cam=runpy.run_path(str(ROOT/'camera.py'))
look=runpy.run_path(str(ROOT/'blender_look.py'))
Tour=runpy.run_path(str(ROOT/'guidance.py'))['Tour']

CUBE={'vertices':[[x,y,z] for x in (-1,1) for y in (-1,1) for z in (0,2)],
      'faces':[[1,3,7,5],[0,4,6,2]],'selected_faces':[0],'selected_edges':[]}

class CameraTests(unittest.TestCase):
    def test_selection_normal_is_top(self):
        n=cam['selection_normal'](CUBE)
        self.assertAlmostEqual(abs(n[2]),1.)
    def test_view_goes_to_work_that_is_too_small_or_out_of_sight(self):
        box=lambda at,r:{'vertices':[(at+x,y,z) for x in (-r,r) for y in (-r,r) for z in (-r,r)]}
        steps=[{'frames':[box(0,1),box(40,1)]},{'frames':[box(0,1),box(0,2)]}]
        centre,radius,distance=cam['work_target'](steps,0,60)
        self.assertAlmostEqual(centre[0],20);self.assertTrue(cam['fits'](centre,radius,centre,distance))
        centre,radius,distance=cam['work_target'](steps,1,60)
        self.assertEqual(distance,51)                                   # never so close that the rest is lost
        self.assertFalse(cam['fits'](centre,radius,(0,0,0),260))        # a speck in the whole engine
        self.assertFalse(cam['fits'](centre,radius,(90,0,0),100))       # off to the side
        self.assertTrue(cam['fits'](centre,radius,(3,0,0),60,51))       # seen well: the view stays
        self.assertFalse(cam['fits'](centre,radius,(0,0,0),30,51))      # so near that the parts around it are lost
    def test_the_hand_turns_the_view_the_way_that_shows_the_face(self):
        drag=cam['turning_drag']
        x,y=drag((0,0,-1),(0,-.8,.6));self.assertAlmostEqual(x,0);self.assertGreater(y,.9)       # from below: drag up
        x,y=drag((1,0,0),(0,-1,0));self.assertLess(x,-.9);self.assertAlmostEqual(y,0)             # from the right: drag left
    def test_an_edge_to_click_also_says_which_way_to_turn(self):
        box={'vertices':[[x,y,z] for x in (-1,1) for y in (-1,1) for z in (0,2)],'faces':[[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]],
             'selected_faces':[],'selected_edges':[[0,4]]}              # the lower front edge of a box
        x,y,z=cam['facing'](box);self.assertAlmostEqual(x,0);self.assertLess(y,-.6);self.assertLess(z,-.6)
        self.assertGreater(cam['turning_drag']((x,y,z),(0,-.8,.6))[1],.9)    # seen from above: drag up
    def test_nothing_is_pulled_toward_the_eye(self):
        import math
        for normal,eye in (((0,-1,0),(0,-1,0)),((0,0,1),(.1,0,.99)),((1,0,0),(.95,.3,0))):
            new=cam['pulling_eye'](normal,eye)
            self.assertAlmostEqual(sum(a*b for a,b in zip(new,normal)),math.cos(math.radians(50)))
        self.assertIsNone(cam['pulling_eye']((0,0,1),(.7,0,.7)))         # leans enough: the learner's angle stays
    def test_a_face_is_drawn_on_from_a_slant(self):
        eye=cam['drawing_eye'];n=(0,0,1)
        self.assertIsNone(eye(n,(.7,0,.7)))                              # good as it is
        for seen in ((0,0,1),(1,0,.1),(.3,.2,-1)):                       # from straight above, edge-on, from behind
            self.assertAlmostEqual(eye(n,seen)[2],.68)
        self.assertEqual(tuple(eye(n,(.7,0,.7),(0,-.73,.68))),(cam['normalize']((0,-.73,.68))))       # another part is in front from here
        self.assertIsNone(eye(n,(.1,-.7,.7),(0,-.73,.68)))               # much like the free side: it stays
    def test_edges_on_two_sides_are_seen_together(self):
        v=[(x,y,z) for x in (-4,4) for y in (-.5,.5) for z in (0,4)]
        box={'vertices':v,'faces':[[0,1,3,2],[2,3,7,6],[6,7,5,4],[4,5,1,0],[2,6,4,0],[7,3,1,5]],'selected_faces':[]}
        top=dict(box,selected_edges=[[1,3],[5,7]]);low=dict(box,selected_edges=[[0,2],[4,6]])
        self.assertIsNone(cam['edges_eye'](top,(.5,-.7,.5)))             # both ends of the top: seen already
        eye=cam['edges_eye'](low,(.5,-.7,.5))
        self.assertLess(eye[2],0);self.assertGreater(eye[0]*.5-eye[1]*.7,.4)      # from below, on the side the learner is
        self.assertIsNone(cam['edges_eye'](dict(box,selected_edges=[]),(.5,-.7,.5)))
        for a,b in zip(cam['edges_normal'](low),(0,0,-1)):self.assertAlmostEqual(a,b)      # Blender's handle: straight down, between the two
        self.assertIsNone(cam['edges_normal'](dict(box,selected_edges=[])))
        upright=[[i,j] for i,a in enumerate(box['vertices']) for j,b in enumerate(box['vertices']) if i<j and a[2]!=b[2] and a[:2]==b[:2]]
        self.assertEqual(len(upright),4);self.assertIsNone(cam['edges_normal'](dict(box,selected_edges=upright)))      # all around: on any side
    def test_a_part_is_moved_with_the_whole_way_in_the_picture(self):
        zoom=cam['move_zoom']
        self.assertEqual(zoom(200,((0,0,0),2),(0,0,0),20),1.)
        self.assertLess(zoom(6,((0,0,0),1),(0,0,0),20),.5)                       # a few pixels: nearer
        self.assertAlmostEqual(zoom(900,((0,0,36),36),(0,0,0),20),36/4.8)          # goes up out of the picture: farther
        self.assertGreater(zoom(200,((0,0,9),2),(0,0,0),20),1.)                    # all beside the picture: go there
    def test_a_ring_is_never_seen_from_its_edge(self):
        import math
        for axis,eye in (((0,1,0),(.9,.2,.4)),((0,1,0),(.9,-.2,.4)),((0,0,1),(1,0,0))):
            new=cam['turning_eye'](axis,eye);self.assertAlmostEqual(abs(sum(a*b for a,b in zip(new,axis))),math.cos(math.radians(50)))
            self.assertGreater(sum(a*b for a,b in zip(new,eye)),.5)                 # still from the learner's side
        self.assertIsNone(cam['turning_eye']((1,0,0),(.7,0,.71)))
        flat=cam['turning_eye']((1,0,0),(-.84,-.26,.47))               # flat from the front: it lies on Blender's white circle
        self.assertAlmostEqual(flat[0],-math.cos(math.radians(50)));self.assertGreater(flat[2],0)

    def test_an_arrow_is_not_seen_from_near_its_end(self):
        eye=(.53,-.71,.47);new=cam['handle_eye']((0,1,0),eye)          # there it lies on the small green square
        self.assertTrue(-.63<new[1]<0<new[0] and new[2]>0)             # and the view stays on their side
        for axis,eye in (((1,0,0),(-.68,.04,.73)),((1,0,0),(-.78,.62,.01)),((1,0,0),(-.67,0,.74))):     # steps 254, 376, 587: two arrows in one line
            new=cam['handle_eye'](axis,eye);self.assertGreater(sum(a*b for a,b in zip(new,eye)),.75)
            for other in ((1,0,0),(0,1,0),(0,0,1)):self.assertIsNone(cam['handle_eye'](other,new))        # then one view for all three
        for axis in ((1,0,0),(0,1,0),(0,0,1)):self.assertIsNone(cam['handle_eye'](axis,(.6,-.53,.6)))
    def test_an_arrow_does_not_end_on_the_square_of_its_colour(self):
        for eye in ((.54,-.6,.59),(.56,-.61,.56),(.6,-.63,.49),(.61,-.65,.46)):       # steps 113, 356, 323, 542, 537: the green square was taken
            new=cam['handle_eye']((0,1,0),eye);self.assertGreater(sum(a*b for a,b in zip(new,eye)),.9)
            for axis in cam['AXES']:self.assertIsNone(cam['handle_eye'](axis,new))
    def test_a_part_beside_the_middle_is_seen_from_the_wanted_side(self):
        eye,beside,far=cam['normalize']((-.58,.58,.57)),(20.,-5.,30.),110.
        v=cam['aside'](eye,beside,far);seen=cam['normalize'](tuple(b+far*x for b,x in zip(beside,v)))
        for a,b in zip(seen,eye):self.assertAlmostEqual(a,b)
        for a,b in zip(cam['aside'](eye,(0,0,0),far),eye):self.assertAlmostEqual(a,b)
    def test_a_tiny_pull_is_seen_from_nearer(self):
        zoom=cam['pull_zoom']
        self.assertEqual(zoom(60,None,1,100),1)
        self.assertAlmostEqual(zoom(15,None,1,100),.5)
        self.assertEqual(zoom(3,None,1,100),.3)
        self.assertAlmostEqual(zoom(15,None,20,100),20/24)      # the work stays in the picture
        self.assertAlmostEqual(zoom(130,78,1,100),130/(.65*78))      # an inset cannot be wider than its circle
    def test_adding_scaling_and_turning_a_part_share_one_view(self):
        box=lambda at,r:{'vertices':[(at+x,y,z) for x in (-r,r) for y in (-r,r) for z in (-r,r)]}
        make=lambda op,at,r,**args:{'operator':op,'object':'p1','args':args,'frames':[box(at,r)]}
        steps=[make('object.primitive_add',0,1),make('object.transform',0,3,transform='resize'),make('object.transform_apply',0,3),
               make('object.transform',0,3,transform='rotate'),make('object.transform',90,3,transform='translate')]
        views=[cam['work_target'](steps,i,60) for i in range(5)]
        self.assertTrue(all(v==views[0] for v in views[:4]));self.assertNotEqual(views[4],views[0])
        self.assertAlmostEqual(views[0][0][0],0)                         # not pulled away by the place it goes to later

    def test_focus_targets(self):
        c,d=cam['focus_target'](CUBE['vertices'],cam['selection_points'](CUBE),'chapter',(5,0,0))
        self.assertAlmostEqual(c[0],5.);self.assertGreater(d,2.)
        c2,d2=cam['focus_target'](CUBE['vertices'],cam['selection_points'](CUBE),'detail')
        self.assertAlmostEqual(c2[2],2.);self.assertLess(d2,d)
    def test_keep_learner_orbit_when_referent_visible(self):
        current=(0.,-.6,.8)
        self.assertEqual(cam['eye_direction']((0,0,1),current),cam['normalize'](current))
        turned=cam['eye_direction']((0,0,1),(0,0,-1))
        self.assertGreater(turned[2],.5)
    def test_never_refocus_during_learner_activity(self):
        self.assertFalse(cam['may_refocus'](10.,9.5))
        self.assertTrue(cam['may_refocus'](10.,8.))
        self.assertTrue(cam['may_refocus'](10.,None))
    def test_ease_bounds(self):
        self.assertEqual(cam['ease'](-1),0.);self.assertEqual(cam['ease'](2),1.)

class OpeningGeometryTests(unittest.TestCase):
    def test_panel_dimming_uses_alpha_blending(self):
        source=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        tree=ast.parse(source)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_dim_rect')
        class State:
            def __init__(self):self.blends=[]
            def blend_set(self,value):self.blends.append(value)
        state=State();rect_calls=[]
        namespace={'gpu':type('GPU',(),{'state':state})(),
                   '_rect':lambda *args:rect_calls.append((state.blends[-1],args))}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<dim_rect>','exec'),namespace)
        namespace['_dim_rect']((10,20,30,40),.12)
        self.assertEqual(state.blends,['ALPHA','NONE'])
        self.assertEqual(rect_calls[0][0],'ALPHA')

    def test_hud_stays_left_of_the_blender_sidebar(self):
        source=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        tree=ast.parse(source)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_hud_width')
        namespace={'_dpi':lambda:1.}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<hud_width>','exec'),namespace)
        area=type('Area',(),{'regions':[
            type('Region',(),{'type':'UI','width':260,'height':600,'x':720})(),
            type('Region',(),{'type':'WINDOW','width':980,'height':600,'x':40})(),
        ]})()
        ctx=type('Context',(),{'area':area,'region':area.regions[1]})()
        self.assertEqual(namespace['_hud_width'](ctx),670)

    def test_teacher_frames_referent_in_the_free_view(self):
        # With the sidebar open the panel sits over the 3D view; the teacher's
        # framing moves its referent into the part the panel leaves free.
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        node=next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='shifted_location')
        ns={};exec(compile(ast.Module(body=[node],type_ignores=[]),'<shift>','exec'),ns)
        class V(tuple):
            def __new__(c,*a):return tuple.__new__(c,a)
            def __sub__(a,b):return V(*(x-y for x,y in zip(a,b)))
            def __mul__(a,s):return V(*(x*s for x in a))
        moved=ns['shifted_location'](V(0.,0.,0.),V(1.,0.,0.),-200.,100.)
        self.assertAlmostEqual(moved[0],2.)          # 200 px left at 100 px/unit: view centre 2 units right
        farther=ns['shifted_location'](V(0.,0.,0.),V(1.,0.,0.),-200.,50.)
        self.assertAlmostEqual(farther[0],4.)        # twice as far: half the pixels per unit
        self.assertEqual(ns['shifted_location'](V(1.,2.,3.),V(1.,0.,0.),0.,100.),(1.,2.,3.))
        self.assertIn('_shifted_centre(goal,area)',src)
        self.assertNotIn('location_3d_to_region_2d',src[src.index('def _shifted_centre'):src.index('def looking_from')])      # the drawn picture is still the old one right after a move
        adapter=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn('teacher.VIEW_SHIFT=_free_view_shift',adapter)
        node=next(n for n in ast.parse(adapter).body if isinstance(n,ast.FunctionDef) and n.name=='_free_view_shift')
        ns={'_free_right':lambda ctx:620}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<free>','exec'),ns)
        R=lambda t,w,x=0:type('R',(),{'type':t,'width':w,'height':600,'x':x})()
        area=type('A',(),{'regions':[R('TOOLS',40,0),R('WINDOW',1000,0),R('UI',260,740)]})()
        self.assertEqual(ns['_free_view_shift'](area),(40+620)/2-500)
        ns['_free_right']=lambda ctx:1000
        self.assertEqual(ns['_free_view_shift'](area),0.)   # panel closed or clear of the view: no shift

    def test_tool_card_follows_the_selection_in_select_first_steps(self):
        # User report 2026-12-12: the Scale card flashed by (silent) before Face
        # select, then "Click Scale". The card belongs after the selection.
        adapter=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        nodes=[n for n in ast.parse(adapter).body if isinstance(n,ast.FunctionDef) and n.name in ('_stage_beat','_tool_card_more')]
        card={'generated_tool_cue':True,'target':'tool','caption':'Scale sets the footprint.','details':['Check stability.']}
        def presented(step,stage,scripted,first):return scripted if scripted else dict(card) if stage=='TOOL' else None
        late=lambda step:step.get('select') not in (None,'keep')
        ns={'attention':type('A',(),{'presented_beat':staticmethod(presented)}),
            'teacher':type('T',(),{'tool_after_select':staticmethod(late)}),
            'S':{'lesson':{'steps':[{'operator':'transform.resize','select':'all_faces'}]}},
            '_holds_active':lambda index=None:True,'_gesture_phase':lambda pos:('TOOLPICK',1.),
            '_action_applies':lambda step,a:True}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'<stage_beat>','exec'),ns)
        step=ns['S']['lesson']['steps'][0]
        pos=lambda stage:{'step':step,'stage':stage,'index':0}
        self.assertIsNone(ns['_stage_beat'](pos('TOOL'),None,True))          # not before the selection
        self.assertIsNone(ns['_stage_beat'](pos('SELECT'),None,True))        # holds: the tool hold carries it
        self.assertEqual(ns['_tool_card_more'](step,0),'Scale sets the footprint. Check stability.')
        ns['_holds_active']=lambda index=None:False
        self.assertTrue(ns['_stage_beat'](pos('SELECT'),None,True)['generated_tool_cue'])   # at the hand's tool pick
        ns['_gesture_phase']=lambda pos:('SELECT',.5)
        self.assertIsNone(ns['_stage_beat'](pos('SELECT'),None,True))        # not while the teacher still selects
        # Tool-first steps (Loop Cut): the card is the tool hold's, not a second silent card.
        hover={'operator':'mesh.loopcut_slide','select':None}
        ns['S']['lesson']['steps'].append(hover)
        self.assertTrue(ns['_stage_beat']({'step':hover,'stage':'TOOL','index':1},None,True)['generated_tool_cue'])   # no holds: card stays
        ns['_holds_active']=lambda index=None:True
        self.assertIsNone(ns['_stage_beat']({'step':hover,'stage':'TOOL','index':1},None,True))   # holds: one spoken card
        self.assertEqual(ns['_tool_card_more'](hover,1),'Scale sets the footprint. Check stability.')
        scripted={'target':'tool','title':'Authored'}
        self.assertIs(ns['_stage_beat']({'step':hover,'stage':'TOOL','index':1},scripted,True),scripted)   # authored beats untouched
        self.assertIn("more=_tool_card_more(pos['step'],pos['index']) if 'tool' in needs else ''",adapter)
        self.assertIn('beat=_stage_beat(pos,scripted,first_use)',adapter)

    def test_opening_arrows_end_where_the_header_and_toolbar_begin(self):
        # Region overlap: WINDOW runs beneath header, tool header and toolbar, so
        # the Object Mode and toolbar arrows must stop at their visible edges.
        adapter=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        nodes=[n for n in ast.parse(adapter).body if isinstance(n,ast.FunctionDef) and n.name in ('_visible_top','_visible_left')]
        ns={};exec(compile(ast.Module(body=nodes,type_ignores=[]),'<visible>','exec'),ns)
        R=lambda t,x,y,w,h:type('R',(),{'type':t,'x':x,'y':y,'width':w,'height':h})()
        win=R('WINDOW',0,0,1600,952)
        area=type('A',(),{'regions':[R('HEADER',0,925,1600,27),R('TOOL_HEADER',0,898,1600,27),
                                    R('TOOLS',0,0,58,898),R('UI',1309,0,291,898),win]})()
        ctx=type('C',(),{'area':area,'region':win})()
        self.assertEqual(ns['_visible_top'](ctx),898)
        self.assertEqual(ns['_visible_left'](ctx),58)
        bare=type('C',(),{'area':type('A',(),{'regions':[win]})(),'region':win})()
        self.assertEqual((ns['_visible_top'](bare),ns['_visible_left'](bare)),(952,0))
        body=adapter[adapter.index('def _draw_orientation_arrow'):adapter.index('def _opening_ui_region')]
        self.assertNotIn('ctx.region.height-4*k',body)

    def test_orientation_edges_are_flat_line_endpoints(self):
        source=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        tree=ast.parse(source)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_orientation_part')
        namespace={}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<orientation_part>','exec'),namespace)
        frame={'vertices':[[-1,-1,0],[1,-1,0],[1,1,0],[-1,1,0],[-1,-1,2],[1,-1,2],[1,1,2],[-1,1,2]],
               'faces':[[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7],[4,5,6,7],[0,3,2,1]]}
        points,tris,edges=namespace['_orientation_part'](frame,'back')
        self.assertTrue(points);self.assertTrue(tris)
        self.assertGreaterEqual(len(edges),2)
        self.assertEqual(len(edges)%2,0)
        self.assertTrue(all(len(endpoint)==3 and all(isinstance(v,(int,float)) for v in endpoint) for endpoint in edges))
    def test_opening_is_not_dimmed_by_the_turn_spotlight(self):
        source=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        tree=ast.parse(source)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_draw_spotlight')
        body=ast.unparse(node)
        self.assertIn("S.get('overview_active')",body)

class LookTests(unittest.TestCase):
    STEP={'operator':'mesh.extrude_region_move','args':{'distance':2.4},'select':'rear_top_face'}
    def test_modal_header_tracks_progress(self):
        self.assertIn('D: 1.2000',look['header_text'](self.STEP,.5))
        self.assertIn('global Z',look['header_text'](self.STEP,1))
        self.assertEqual(look['constraint_axis'](self.STEP),'Z')
    def test_boolean_header_adds_cutter_then_cuts(self):
        step={'operator':'mesh.intersect_boolean','args':{'cutter_center':[0,0,0],'cutter_size':[.5,.7,1.2],'operation':'DIFFERENCE'}}
        self.assertIn('Add Cube',look['header_text'](step,.25))
        self.assertIn('Intersect (Boolean)',look['header_text'](step,.75))
    def test_redo_panel_rows(self):
        rows=dict(look['redo_rows']({'operator':'mesh.bevel','args':{'offset':.08,'segments':4}}))
        self.assertEqual(rows['Segments'],'4')
        rot=dict(look['redo_rows']({'operator':'transform.rotate','args':{'angle':math.pi/2,'orient_axis':'X'}}))
        self.assertEqual(rot['Angle'],'90.0°')
    def test_lengths_shown_in_mm_when_the_scale_is_known(self):
        look['MM'][0]=25.
        try:
            self.assertIn('D: 30.00 mm',look['header_text'](self.STEP,.5))
            self.assertEqual(dict(look['redo_rows'](self.STEP))['Z'],'60 mm')
            self.assertIn('Scale X: 2.0000',look['header_text']({'operator':'transform.resize','args':{'value':[2.,1.,1.]}},1))  # a factor, no unit
        finally:
            look['MM'][0]=None
    def test_select_modes(self):
        self.assertEqual(look['select_mode']('highest_edges'),'EDGE')
        self.assertEqual(look['select_mode']('top_face'),'FACE')
        self.assertEqual(look['select_mode']('all_verts'),'VERT')
    def test_no_follow_along_hint(self):
        # Follow-along was removed; the turn checklist covers Tab / select mode.
        self.assertNotIn('learner_mode_hint',look)
    def test_toolbar_slot(self):
        entries=[('builtin.select_box','builtin.select_circle'),('builtin.cursor',),None,
                 ('builtin.move',),('builtin.rotate',),None,('builtin.extrude_region','builtin.extrude_manifold'),('builtin.inset_faces',)]
        y,h=look['toolbar_slot'](entries,'builtin.extrude_region',1.,40)
        self.assertAlmostEqual(h,34.2)
        self.assertAlmostEqual(y,8.6+4*34.2+2*6.1)
    def test_toolbar_slot_matches_real_blender_53_pixels(self):
        # Measured in Blender 5.3 at display scale 1.0417: Extrude tile top
        # 353 px and Bevel 424 px below the toolbar region top.
        entries=[('s',),('c',),None,('m',),('r',),('sc',),('t',),None,('a',),('me',),None,('cube',),None,
                 ('builtin.extrude_region',),('builtin.inset_faces',),('builtin.bevel',)]
        for tool,actual in (('builtin.extrude_region',353),('builtin.inset_faces',388),('builtin.bevel',424)):
            y,_=look['toolbar_slot'](entries,tool,1.0417,58)
            self.assertLess(abs(y-actual),3,tool)
        self.assertIsNone(look['toolbar_slot'](entries,'builtin.missing',1.,40))
        # Multi-column toolbars are not estimated; fall back to region cue.
        self.assertIsNone(look['toolbar_slot'](entries,'builtin.move',1.,200))

class NextPreviewTests(unittest.TestCase):
    def test_would_wait_is_read_only(self):
        t=Tour()
        self.assertTrue(t.would_wait('d:a:SELECT','d'))
        self.assertIsNone(t.waiting)
        t.seen.add('d:a:SELECT')
        self.assertFalse(t.would_wait('d:a:SELECT','d'))
        t=Tour();t.repeat('d')
        self.assertFalse(t.would_wait('d:a:SELECT','d'))
        t=Tour();t.repeat()
        self.assertFalse(t.would_wait('e:b:SELECT','e'))

attention=runpy.run_path(str(ROOT/'attention.py'))
teaching=runpy.run_path(str(ROOT/'teaching.py'))

class WalkthroughTests(unittest.TestCase):
    """Learners know general modeling: teach CAD-specific tools once, with why."""
    def test_basic_transforms_get_a_compact_card_once(self):
        # Learners are Blender novices (2026-12-08): every tool is named the first time.
        for op in ('transform.translate','transform.rotate','transform.resize'):
            first=attention['presented_beat']({'id':'m','tool':'Move','operator':op},'TOOL',None,True)
            self.assertTrue(first['compact']);self.assertFalse(first['confirm']);self.assertEqual(first['speech'],'')
            self.assertIsNone(attention['presented_beat']({'id':'m','tool':'Move','operator':op},'TOOL',None,False))
    def test_advanced_tool_explained_once_with_why(self):
        step={'id':'a','tool':'Inset Faces','operator':'mesh.inset','tool_why':'Inset keeps an even border.'}
        first=attention['presented_beat'](step,'TOOL',None,True)
        self.assertTrue(first['confirm']);self.assertEqual(first['speech'],'Inset keeps an even border.')
        self.assertNotIn('This is',first['speech'])
        self.assertEqual(teaching['cue_key']({'id':'d'},first),'d:a:TOOL')
        again=attention['presented_beat'](step,'TOOL',None,False)
        self.assertFalse(again['confirm']);self.assertEqual(again['speech'],'');self.assertTrue(again['compact'])
    def test_core_tool_is_a_quiet_compact_hint(self):
        beat=attention['presented_beat']({'id':'e','tool':'Extrude Region','operator':'mesh.extrude_region_move'},'TOOL',None,True)
        self.assertEqual(beat['speech'],'');self.assertTrue(beat['compact'])
        # It waits only because its card offers a Tip (Tip or Next, first use).
        self.assertEqual(beat['confirm'],bool(beat['details']))
    def test_details_are_disclosed_not_spoken(self):
        beat=attention['presented_beat']({'id':'b','tool':'Bevel','operator':'mesh.bevel','tool_why':'Why.','how':'Ctrl+B, 0.08'},'TOOL',None,True)
        self.assertEqual(len(beat['details']),1)   # tip only; no key-list 'how' (user 2026-12-10)
        self.assertNotIn('Ctrl+B, 0.08',beat['details'])
        self.assertNotIn('Scroll',attention['narration'](beat,True))
        t=Tour();self.assertEqual(t.check_key('d:b:TOOL','d'),'d:b:TOOL')
        t.acknowledge();self.assertIsNone(t.check_key('d:b:TOOL','d'))

class OptionalTipTests(unittest.TestCase):
    """Deeper layer: offered as a choice, spoken = shown only when chosen."""
    def test_tip_text_is_the_disclosed_details(self):
        beat=attention['presented_beat']({'id':'c','tool':'Intersect (Boolean)','operator':'mesh.intersect_boolean',
                                          'tool_why':'Why.','tip':'Tip.','how':'How.'},'TOOL',None,True)
        self.assertEqual(beat['details'][0],'Tip.');self.assertNotIn('How.',beat['details'])   # no key lists (2026-12-10)
        self.assertIn('Face ▸ Intersect (Boolean)',beat['details'][1])
        self.assertEqual(attention['tip_text'](beat),' '.join(beat['details']))
        self.assertNotIn('Tip.',attention['narration'](beat,True))
    def test_tool_intro_is_not_spoken_twice(self):
        st={'id':'b','tool':'Bevel','operator':'mesh.bevel','tool_why':'Why.','tool_intro':'Bevel rounds an edge.'}
        self.assertEqual(attention['presented_beat'](st,'TOOL',None,True)['speech'],'')
    def test_tip_always_comes_with_next_and_only_at_first_use(self):
        first=attention['presented_beat']({'id':'e','tool':'Extrude Region','operator':'mesh.extrude_region_move'},'TOOL',None,True)
        self.assertTrue(first['details']);self.assertTrue(first['confirm'])  # Tip + Next: the card waits
        self.assertEqual(first['speech'],'');self.assertEqual(first.get('turn',''),'')  # silent: nothing unspoken shown
        later=attention['presented_beat']({'id':'f','tool':'Bevel','operator':'mesh.bevel'},'TOOL',None,False)
        self.assertEqual(later['details'],[]);self.assertFalse(later['confirm'])
    def test_pauses_leave_time_to_react_and_click(self):
        self.assertGreaterEqual(attention['minimum_dwell']({'compact':True}),2.5)
        self.assertGreaterEqual(attention['minimum_dwell']({'compact':False}),4.0)
        self.assertGreaterEqual(attention['after_speech_dwell']({'compact':False}),1.5)
        self.assertGreaterEqual(attention['after_speech_dwell']({'compact':True}),1.0)
    def test_tip_holds_and_next_resumes_in_controller(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertIn("S['tip_hold'] = cue",fns['_toggle_tip'])
        self.assertIn("TEACHER.spoken = cue",fns['_finish_tip'])
        self.assertIn("S.get('tip_hold') == cue",fns['_tick'])

class SpokenEqualsShownTests(unittest.TestCase):
    def test_card_shows_exactly_what_is_spoken(self):
        step={'id':'a','tool':'Inset Faces','operator':'mesh.inset','shortcut':'I','tool_why':'Inset keeps an even border.'}
        beat=attention['presented_beat'](step,'TOOL',None,True)
        spoken=attention['narration'](beat,True)
        shown=' '.join([attention['display_text'](beat),attention['turn_text'](beat,True)])
        self.assertEqual(spoken,shown)
        self.assertNotIn('Your turn',spoken)   # the turn card owns that invitation (2026-12-06)
        self.assertNotIn('Your turn',attention['narration'](beat,False))
    def test_scripted_beat_shows_speech_not_caption(self):
        beat={'speech':'Look at the rear face.','caption':'Different words','confirm':True}
        self.assertEqual(attention['display_text'](beat),'Look at the rear face.')
        self.assertEqual(attention['narration'](beat,True),'Look at the rear face. Take a look, then press Next.')
    def test_silent_beat_shows_caption_says_nothing(self):
        beat={'speech':'','caption':'Routine bevel.'}
        self.assertEqual(attention['display_text'](beat),'Routine bevel.')
        self.assertEqual(attention['narration'](beat,True),'')

class IllustrationTests(unittest.TestCase):
    def test_schema_confines_paths_and_requires_provenance(self):
        ok={'image':'visuals/d1_a_WHY.png','image_source':'ai-generated','image_caption':'Assumed FDM'}
        teaching['validate_image'](ok)
        for bad in ({'image':'../secret.png','image_source':'ai-generated'},{'image':'visuals/a.png'},
                    {'image':'visuals/a.svg','image_source':'ai-generated'},{'image':'visuals/a.png','image_source':'web'}):
            with self.assertRaises(ValueError):teaching['validate_image'](bad)
    def test_player_never_loads_images_into_blend_data(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        # Code only: skip the docstring, which may mention bpy.data.
        def code(n):
            body=n.body[1:] if ast.get_docstring(n) else n.body
            return '\n'.join(ast.unparse(b) for b in body)
        fns={n.name:code(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        for name in ('_illustration','_draw_texture'):
            self.assertNotIn('bpy.data',fns[name]);self.assertNotIn('images.load',fns[name])
        self.assertIn("'.rgba.z'",fns['_illustration'])
    def test_worker_renders_once_and_is_non_fatal(self):
        import base64,io,json,tempfile,urllib.request
        worker=runpy.run_path(str(ROOT.parent.parent/'puree_ui'/'extension'/'step_worker.py'))
        png=b'\x89PNG\r\n\x1a\n'+b'0'*64
        calls=[]
        def fake(req,timeout=0):
            calls.append(req.full_url)
            if len(calls)==2:raise OSError('quota')
            return io.BytesIO(json.dumps({'candidates':[{'content':{'parts':[{'inlineData':{'mimeType':'image/png','data':base64.b64encode(png).decode()}}]}}]}).encode())
        draft={'decisions':[{'id':'d1','script':[{'step_id':'a','phase':'WHY','visual_prompt':'overhang','image_caption':'c'}]},
                            {'id':'d2','script':[{'step_id':'b','phase':'WHY','visual_prompt':'wall','image_caption':'c'}]}]}
        original=urllib.request.urlopen;urllib.request.urlopen=fake
        try:
            with tempfile.TemporaryDirectory() as tmp:
                made,problems=worker['render_illustrations'](draft,Path(tmp),'test-key')
                self.assertEqual((made,len(problems)),(1,1))
                first=draft['decisions'][0]['script'][0];second=draft['decisions'][1]['script'][0]
                self.assertEqual(first['image'],'visuals/d1_a_WHY.png');self.assertEqual(first['image_source'],'ai-generated')
                self.assertTrue((Path(tmp)/first['image']).is_file())
                self.assertNotIn('image',second);self.assertNotIn('visual_prompt',second)
                teaching['validate_image'](first)
        finally:urllib.request.urlopen=original

class GenerationPromptTests(unittest.TestCase):
    """The STEP-to-tutorial prompt must state the same teaching rules as the player."""
    def test_prompt_matches_player_rules(self):
        src=(ROOT/'tutorial'/'generation'/'worker.py').read_text(encoding='utf8')
        for rule in ('novices who do not know Blender',"spoken right after the player's greeting",'do not greet or repeat the title','start from Blender’s cube','single UI actions','the player writes these lines','never as \'Step 2 of 8\'','SPOKEN STEP LINES','"intro"','"tool_intro"','"select_say"','TALK LIKE A PERSON','never list keys','never say \'Your turn\'','Tell me more',"match the teacher's outline",'do not invent a rough ratio or magnitude','until the learner has done it right once','ONE operation with its own selection',
                     "every face is already selected (orange)",'do not ask the learner to repeat that selection','compact card naming it at its first use',
                     'tool_why','compared with an alternative','do NOT write TOOL-phase beats',
                     'PROGRESSIVE DISCLOSURE','"tip"','"how"','shown verbatim','ILLUSTRATIONS',
                     'Do not narrate these mechanics','goes round the finished faces that part will rest on','say that the same parts are needed once more and copy them together','fabrication','Add ▸ Mesh ▸ Cylinder','available illustration is revealed with the step-specific rationale',
                     'DESIGNER VOICE','Never invent intent','plain words','Avoid lecture-like definitions','default action card stays compact','additional step-specific design/fabrication reasoning belongs in','completed modeling turn','not at every intermediate mode, tool or selection hold','led by the image','not a transcript of the spoken action',
                     'TWO LENGTHS','speech_short','replays a turn',
                     'KEY GEOMETRY','flagged true','assumes 3D printing','Use only the numbers given in key_geometry',
                     'shows WHERE each control is','cannot be sure of the learner','never describe screen positions',
                     'the teacher first shows it','Adjust Last Operation panel','one axis at a time','selecting FIRST and then clicking the toolbar tool','naming the select mode before every selection','drag the yellow plus handle','dragging the Scale/Move handles','looping arrow','no upper limit: as many as the design needs','WHOLE FIRST, THEN DETAIL','HUMAN MODELING LOGIC','a noun phrase naming what the feature is',"never a nameless 'Add a cube'",'spoken = shown','the view that shows the change best',"'Layout · Engine block'",'stays after the operations of the part it reads'):
            self.assertIn(rule,src,rule)
        self.assertIn('never "spin" (Spin is another tool)',src);self.assertIn('rounding a few edges names how many',src)
        self.assertIn('never a "tube"',src);self.assertIn('the shape that cuts is the knife',src)
        self.assertIn('write so a 14-year-old understands',src)
        self.assertIn('use the simplest words and say nothing twice',src)
        self.assertIn('do not teach again what an earlier step taught, and do not describe in words what the player points at',src)
        self.assertIn('do not preview or name a tool introduced later',src)
        self.assertIn('introduces the mode before the tool',src)
        self.assertIn('name the tool once when showing where to click',src)
    def test_drag_guidance_matches_visible_geometry(self):
        src=(ROOT/'tutorial'/'generation'/'worker.py').read_text(encoding='utf8')
        self.assertIn("match the teacher's outline",src)
        self.assertIn('do not invent a rough ratio or magnitude',src)
        self.assertNotIn('say roughly how much and why',src)
    def test_concept_picture_only_on_request(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("concept_button=bool(beat.get('image'))",src)        # button only when there is one
        self.assertIn("if beat.get('image') and S.get('card_concept') else None",src)   # picture on request
        self.assertIn("S['card_concept']=False;S['card_more_cue']=cue",src)              # closed again on the next cue

class ChapterOpeningTests(unittest.TestCase):
    """No chapter-intro banner (wording audit 2026-12-06): the decision title lives in the timeline list."""
    def setUp(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        self.fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_no_intro_banner(self):
        self.assertNotIn('_chapter_intro',self.fns)
        self.assertNotIn('_draw_chapter_intro',self.fns)
        self.assertNotIn('_chapter_intro',self.fns['_tick'])
    def test_card_waits_for_tab(self):
        self.assertIn("_gesture_phase(p)[0] == 'MODE'",self.fns['_draw_teaching_card'])

class ThesisWordingTests(unittest.TestCase):
    """Every visible word serves the research thesis (user decision 2026-12-06)."""
    def setUp(self):
        self.src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.hud=(ROOT/'tutorial'/'runtime'/'viewport_hud.py').read_text(encoding='utf8')
    def test_card_buttons_are_how_and_why(self):
        self.assertIn("'How  ›'",self.src);self.assertIn("'Why  ›'",self.src)
        self.assertNotIn("'Tip  ›'",self.src);self.assertNotIn("'Concept  ›'",self.src)
    def test_no_duplicate_turn_invitation(self):
        beat=attention['presented_beat']({'id':'s','operator':'mesh.bevel','tool':'Bevel','tool_why':'Why.'},'TOOL',None,True)
        self.assertNotIn('try Bevel on your own model',attention['narration'](beat,True))
    def test_studio_and_status_words(self):
        for w in ('Open a lesson…','How it’s used · how it’s made'):
            self.assertIn(w,self.hud,w)
        for gone in ('New tutorial from a design','Build tutorial','All chapters','Upload Model','Load Context','Artifact, use and fabrication context','WHY · BACKGROUND','AI-inferred design rationale','Animation speed','WHY: FABRICATION'):
            self.assertNotIn(gone,self.hud,gone)
        compile_ui=(ROOT/'tutorial'/'runtime'/'compilation.py').read_text(encoding='utf8')
        self.assertIn('Building with real Blender operations',compile_ui)

class ComputedStepPresentationTests(unittest.TestCase):
    """Steps computed from the B-rep: adding a shape is basic; the redo panel tells the real solver."""
    def test_primitive_add_gets_no_card(self):
        for op in ('mesh.primitive_cube_add','mesh.primitive_cylinder_add','mesh.primitive_cone_add'):
            self.assertIsNone(attention['presented_beat']({'id':'s','operator':op,'tool':'Add'},'TOOL',None))
    def test_solver_shown_truthfully(self):
        step={'operator':'mesh.intersect_boolean','args':{'operation':'UNION','solver':'FLOAT'}}
        self.assertIn(('Solver','Fast'),look['redo_rows'](step))
        self.assertIn('Solver: Fast',look['header_text'](step,.8))
    def test_duplicate_reads_like_shift_d(self):
        step={'operator':'mesh.duplicate_move','args':{'value':[0.,.8,0.]}}
        self.assertEqual(look['header_text'](step,.5),'D: 0.4000 along global Y')
        self.assertEqual(look['redo_rows'](step)[1],('Y','0.8 m'))

class TurnTakingTests(unittest.TestCase):
    """Teacher demonstrates a turn, then waits; the learner's mesh is only read."""
    def setUp(self):
        self.eng=runpy.run_path(str(ROOT/'engine.py'))
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        self.fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_three_turn_sizes(self):
        steps=[{'group':'a','operator':'x'},{'group':'b','operator':'mesh.primitive_cube_add'}]+\
              [{'group':'b','operator':'mesh.duplicate_move'}]*3+[{'group':'b','operator':'mesh.intersect_boolean'}]
        lesson={'steps':steps,'decisions':[{'id':'d1','title':'All','step_ids':[]}]}
        tb=self.eng['turn_bounds']
        self.assertEqual([tb(lesson,i,'STEP') for i in range(6)],[(0,0),(1,1),(2,2),(3,4),(3,4),(5,5)])
        self.assertEqual(tb(lesson,3,'FEATURE'),(1,5))
    def test_check_only_reads_the_learner(self):
        for name in ('_check_turn','_learner_points','_turn_target','_turn_tick','_draw_turn_card'):
            for banned in ('bpy.ops','select_set','mode_set','tool_set_by_id','update_edit_mesh','from_pydata',
                           'index_update','ensure_lookup_table','.co =','objects.active ='):
                self.assertNotIn(banned,self.fns[name],(name,banned))
    def test_ghost_appears_only_on_the_learners_turn(self):
        self.assertIn("turn = S.get('turn')",self.fns['_draw_ghost'])
        self.assertIn("turn is None",self.fns['_draw_ghost'])
    def test_turn_starts_only_after_the_demonstration_advanced(self):
        self.assertIn('_maybe_start_turn(old',self.fns['_tick'])
        self.assertLess(self.fns['_tick'].index('advance_with_voice'),self.fns['_tick'].index('_maybe_start_turn'))
        self.assertIn("S.get('turn_passed') == last",self.fns['_maybe_start_turn'])

class TurnCheckTests(unittest.TestCase):
    """The learner's attempt at the design move passes; exact numbers only give feedback."""
    def setUp(self):
        self.tc=runpy.run_path(str(ROOT/'turn_check.py'))
    def test_other_wall_thickness_still_passes(self):
        # inner wall 0.6 mm away from the teacher's (2.4 mm wall, 4-unit part, 22.5 mm/unit)
        appeared=[(.6/22.5,2.4/22.5)]*20+[(.01,1.2)]*10
        r=self.tc['judge'](appeared,[],[.01]*50,4.)
        self.assertTrue(r['ok'])
        lines=self.tc['feedback'](r,{'operator':'mesh.inset','args':{'thickness':2.4/22.5},'tool_why':'Even walls print solid.'},22.5)
        self.assertIn('0.6 mm',lines[0]);self.assertIn('Inset 2.4 mm',lines[0]);self.assertIn('Even walls',lines[-1])
    def test_unscaled_axis_is_missing(self):
        # Learner did S X 2 but not S Y 1.382: a 2-triangle plane whose growth
        # only shows away from the triangle centroids must still read "missing".
        rect=lambda h:([(-1,-h,0),(1,-h,0),(1,h,0),(-1,h,0)],[(0,1,2),(0,2,3)])
        av,at=rect(.691);pts=self.tc['surface_samples'](av,at,600)
        out=lambda h:lambda q:max(0.,abs(q[1])-h)      # distance to a rectangle of half-height h (in plane)
        before,learner=out(.5),out(.5)
        appeared=[(learner(q),before(q)) for q in pts if before(q)>self.tc['NEAR']*2]
        self.assertTrue(appeared)
        r=self.tc['judge'](appeared,[],[learner(q) for q in pts],2.)
        self.assertEqual(r['reason'],'missing')
        done=out(.691);r=self.tc['judge']([(done(q),before(q)) for q in pts if before(q)>self.tc['NEAR']*2],[],[done(q) for q in pts],2.)
        self.assertTrue(r['ok'])
    def test_untouched_plane_is_not_there_yet_not_smaller(self):
        # Turn "S X 2": teacher plane 2x2 -> 4x2. Untouched learner plane stays 2x2.
        self.assertTrue(self.tc['still_before']((2,2,0),(2,2,0),(4,2,0)))
        self.assertFalse(self.tc['still_before']((4,2,0),(2,2,0),(4,2,0)))          # done
        self.assertFalse(self.tc['still_before']((3,3,3),(2,2,2),(4,4,4)))          # turn keeps proportions
        # Each feature: S X, S Y, E; after S X only it is no longer "untouched"
        self.assertFalse(self.tc['still_before']((4,2,0),(2,2,0),(4,2.76,.73)))
    def test_blue_fill_only_for_part_of_the_shape(self):
        self.assertTrue(self.tc['fill_target'](20,80))
        self.assertFalse(self.tc['fill_target'](90,10))
        self.assertFalse(self.tc['fill_target'](0,0))
    def test_exact_copy_reads_as_same(self):
        r=self.tc['judge']([(0.,.1)]*10,[],[0.]*20,4.)
        self.assertEqual(self.tc['feedback'](r,{'operator':'mesh.extrude_region_move','args':{'distance':1.333}},22.5)[0],"Same as the teacher's result (Extrude 30 mm).")
    def test_missing_design_move_does_not_pass(self):
        appeared=[(.5,.5)]*30          # learner surface where the start shape was
        self.assertEqual(self.tc['judge'](appeared,[],[.01]*50,4.)['reason'],'missing')
    def test_boolean_not_run_does_not_pass(self):
        vanished=[(0.,.2)]*30          # the cutter is still there
        self.assertEqual(self.tc['judge']([],vanished,[.01]*50,4.)['reason'],'missing')
    def test_wrong_proportions_do_not_pass(self):
        self.assertEqual(self.tc['judge']([],[],[.5]*50,4.)['reason'],'shape')
    def test_size_roughly_the_same_but_not_much_bigger_or_smaller(self):
        sv=self.tc['size_verdict']
        self.assertEqual(sv(3.,4.),'ok')                       # 0.75x the teacher as shown
        self.assertEqual(sv(.09,4.,.09),'ok')                  # real size: 90 mm typed in metres
        self.assertEqual(sv(1.,4.,.09),'smaller')
        self.assertEqual(sv(90.,4.,.09),'bigger')              # "90" typed without a unit
    def test_start_turn_one_thing_at_a_time(self):
        st=self.tc['start_state']
        cube=(2.,2.,2.);plane=(2.,2.,0.)
        self.assertEqual(st('plane',[cube],'EDIT'),'start_mode')        # leave Edit Mode first
        self.assertEqual(st('plane',[cube]),'start_delete')             # then delete the default cube
        self.assertEqual(st('plane',[]),'start_add')                    # then Shift+A > Plane
        self.assertEqual(st('plane',[plane]),'match')
        self.assertEqual(st('plane',[plane,cube]),'start_delete')
        self.assertEqual(st('cube',[cube]),'match')                     # a cube the learner added
        # 2026-12-10 (user): a cube lesson starts from Blender's default cube.
        self.assertEqual(st('cube',[cube],'OBJECT',[False]),'match')
        self.assertEqual(st('cube',[cube],'EDIT',[False]),'match')
        self.assertEqual(st('cube',[(2.,2.,.2)],'OBJECT',[False]),'start_delete')   # some other shape: replaced
        self.assertEqual(st('cube',[],'OBJECT',[]),'start_add')
        self.assertEqual(st('cube',[cube],'OBJECT',[True]),'match')
        self.assertEqual(st('cube',[cube,cube],'OBJECT',[True,False]),'start_delete')
    def test_real_ui_is_lit_not_drawn_copies(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("draw_handler_add(_draw_real_ui,(),'HEADER','POST_PIXEL')",src)
        self.assertIn("draw_handler_add(_draw_real_ui,(),'TOOLS','POST_PIXEL')",src)
        body=src[src.index('def _draw_real_ui():'):src.index('def _draw_turn_callouts():')]
        for write in ('bpy.ops','.select_set','mode_set','tool_set','.data='):self.assertNotIn(write,body)
        self.assertIn('_focus_ui()',body)
        self.assertIn("bpy.context.mode!='EDIT_MESH':target='mode'",src)     # mesh tools exist only in Edit Mode
        callouts=src[src.index('def _draw_turn_callouts():'):src.index('\ndef ',src.index('def _draw_turn_callouts():')+5)]
        header_x=src[src.index('def _header_control_x(ctx,anchor):'):src.index('\ndef ',src.index('def _header_control_x(ctx,anchor):')+5)]
        self.assertIn("anchor in ('mode','selectmode','Face','Mesh')",callouts)  # Boolean's Face menu and Spin's Mesh menu get their own arrow
        self.assertIn('_ui_place(ctx,header,anchor)',header_x)
        start=src[src.index('def _start_turn(now):'):src.index('def _base_kind():')]
        self.assertIn('session_uid',start)                              # remembers, never deletes, the default cube
    def test_start_turn_reads_only(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        body=src[src.index('def _check_start():'):src.index('def _turn_tick(now):')]
        for write in ('bpy.ops','.select_set','mode_set','.data=','objects.link','.remove('):self.assertNotIn(write,body)
        self.assertIn('_start_turn(time.monotonic())',src)              # right after the overview
        for fn in ('def _draw_teacher_gesture','def _draw_teacher_blender_ui'):
            body=src[src.index(fn):src.index('\ndef ',src.index(fn)+5)]
            self.assertIn('_starting()',body,fn)                          # the teacher waits while the learner sets up
    def test_untouched_model_reads_not_there_yet_before_size(self):
        missing=self.tc['judge']([(.5,.5)]*30,[],[.01]*50,4.)
        match=self.tc['judge']([(0.,.1)]*10,[],[0.]*20,4.)
        self.assertEqual(self.tc['state'](missing,'smaller'),'missing')
        self.assertEqual(self.tc['state'](match,'smaller'),'smaller')
        self.assertEqual(self.tc['state'](match,'ok'),'match')
    def test_no_score_on_the_card_details_only_on_request(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertNotIn('% match',src)                        # user decision: no score
        self.assertIn("'✓  Right' if ok",src)
        r=self.tc['judge']([(.027,.107)]*20,[],[.0116]*50,4.)
        lines=self.tc['feedback'](r,{'operator':'mesh.inset','args':{'thickness':2.4/22.5}},22.5)
        self.assertEqual(len(lines),1)                         # no reason given -> no reason line

class SelectionGuideTests(unittest.TestCase):
    """2026-12-06: yellow edges/faces to select, with live read-only progress on the turn card."""
    def setUp(self):
        self.tc=runpy.run_path(str(ROOT/'turn_check.py'))
        # unit cube; teacher selects the 4 vertical edges before Bevel
        v=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
        f=[[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
        self.step={'operator':'mesh.bevel','frames':[{'vertices':v,'faces':f,'selected_edges':[[0,4],[1,5],[2,6],[3,7]]}]}
    def test_target_and_progress(self):
        t=self.tc['selection_target'](self.step)
        self.assertEqual(t['kind'],'edges');self.assertEqual(len(t['lines']),4)
        two=[(-1,-1,0),(1,-1,0)];self.assertEqual(self.tc['selection_progress'](t['mids'],two,.05),(2,4,0))
        top=[(0,-1,1)];self.assertEqual(self.tc['selection_progress'](t['mids'],top,.05),(0,4,1))
        self.assertEqual(self.tc['selection_text']((3,4,0),'edges'),'Select the 4 yellow edges:  3/4')
        self.assertEqual(self.tc['selection_text']((4,4,0),'edges','Ctrl+B'),'✓ 4 edges selected  ·  now Ctrl+B')
        self.assertEqual(self.tc['selection_text']((4,4,1),'edges'),'Too many edges selected  ·  click a flashing edge again')
    def test_one_click_on_a_face_is_asked_as_a_face(self):
        # Radial step 19: Bevel all round a face picked in Face select. "Select the 4 flashing edges" was wrong.
        frame=dict(self.step['frames'][0],selected_faces=[1],selected_edges=[[4,5],[5,6],[6,7],[7,4]])
        bevel=dict(self.step,select={'mode':'FACE','indices':[1]},frames=[frame])
        self.assertEqual([self.tc['selection_target'](bevel)[k] for k in ('kind','mids')],['faces',[(0,0,1)]])
        self.assertEqual(self.tc['selection_target'](dict(bevel,select={'mode':'EDGE'}))['kind'],'edges')
        # Scaling the face just pulled out: a lost selection is noticed there too.
        scale={'operator':'transform.resize','select':'keep','frames':[frame]}
        self.assertEqual(self.tc['selection_target'](scale)['kind'],'faces')
        self.assertIsNone(self.tc['selection_target'](dict(scale,select='all_faces')))
    def test_card_title_names_the_four_edges(self):
        # The card's top line must agree with the learner line below it ("4 edges", not "the flashing edge").
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_action_text')
        tc=self.tc
        ns={'_sub':lambda step,action:None,'blender_look':look,
            '_selection_logic':lambda:type('L',(),{'selection_target':staticmethod(tc['selection_target'])})}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<action_text>','exec'),ns)
        self.assertEqual(ns['_action_text'](self.step,'select'),'Select the 4 flashing edges')
        one=dict(self.step,frames=[dict(self.step['frames'][0],selected_edges=[[0,4]])])
        self.assertEqual(ns['_action_text'](one,'select'),'Click the flashing edge')
    def test_four_edge_action_names_the_count(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("'select the '+str(n)+' flashing '+kind",src)
        self.assertNotIn('Deselect 24 other edges',src)
    def test_no_guide_when_everything_or_nothing_selected(self):
        st=dict(self.step);st['operator']='mesh.extrude_region_move'
        st['frames']=[dict(self.step['frames'][0],selected_faces=list(range(6)))]
        self.assertIsNone(self.tc['selection_target'](st))
        self.assertIsNone(self.tc['selection_target']({'operator':'transform.resize','frames':self.step['frames']}))
    def test_fit_maps_learner_box_onto_teacher(self):
        pts,span=self.tc['fit']([(2,2,2)],(0,0,0),(2,2,2),(-1,-1,-1),(1,1,1))
        self.assertEqual(pts,[(1.,1.,1.)]);self.assertEqual(span,2)
    def test_player_reads_selection_only(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        tree=ast.parse(src);fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        body=fns['_selection_progress']
        for w in ('select_set','.select =','.select=','bpy.ops'):self.assertNotIn(w,body)
        self.assertIn('selection_text',fns['_draw_turn_card'])
        self.assertIn('SELECT_GUIDE',fns['_draw_ghost'])

class NoStopsAndHideTests(unittest.TestCase):
    """Watch mode skips every turn; the checklist's × hides it."""
    def setUp(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        self.fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_wiring(self):
        self.assertIn('_free()',self.fns['_maybe_start_turn']);self.assertIn('_free()',self.fns['_start_turn'])
        self.assertIn('return False',self.fns['_free'])      # Practice only (2026-12-08)
        self.assertIn("S.get('callouts_hidden')",self.fns['_draw_turn_callouts'])
        self.assertIn("'CALLOUTS_HIDE'",self.fns['_draw_turn_callouts'])
        self.assertNotIn('_assist',''.join(self.fns.values()))

class TraceOpacityTests(unittest.TestCase):
    """User decision 2026-12-06: nearly solid while the teacher models, see-through on the learner's turn."""
    def test_opacity_follows_turn(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        env={'S':{}}
        for n in tree.body:
            if isinstance(n,ast.Assign) and any(getattr(t,'id','') in ('TRACE_ALPHA','DEMO_ALPHA') for t in n.targets):
                exec(ast.unparse(n),env)
            if isinstance(n,ast.FunctionDef) and n.name=='_trace_alpha':exec(ast.unparse(n),env)
        self.assertGreater(env['DEMO_ALPHA'],.7);self.assertLess(env['TRACE_ALPHA'],.5)
        self.assertEqual(env['_trace_alpha'](),env['DEMO_ALPHA'])
        env['S']['turn']={'first':0}
        self.assertEqual(env['_trace_alpha'](),env['TRACE_ALPHA'])

class GhostTargetTests(unittest.TestCase):
    """Semi-transparent target on the learner's own mesh: draw-only, one turn = one feature."""
    def test_teacher_is_tracing_paper_on_the_learner_model(self):
        # User decision 2026-12-05: the teacher's model is always there, semi-transparent,
        # on the learner's own model (not beside it); drawing only.
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        draw=fns['_draw_3d']
        self.assertIn('_trace_alpha()',draw)
        self.assertIn('color_mask_set(False, False, False, False)',draw)       # depth pre-pass: front surface only
        self.assertIn('teacher.learner_origin',draw)
        self.assertIn('Matrix.Translation(TEACHER.offset)',fns['_draw_ghost'])
        self.assertNotIn("turn.get('fit')",fns['_draw_ghost'])
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        place=src[src.index('def _place'):src.index('def _display')]
        self.assertIn('learner_origin(self.scene',place)
        origin=src[src.index('def learner_origin'):src.index('class ')]
        for write in ('.location=','.select_set','mode_set','matrix_world='):self.assertNotIn(write,origin)
    def test_turn_unit_is_the_feature_group(self):
        eng=runpy.run_path(str(ROOT/'engine.py'))
        lesson={'steps':[{'group':'stock'},{'group':'boss1'},{'group':'boss1'},{'group':'hole1'},{}]}
        self.assertEqual(eng['turn_unit'](lesson,2),(1,2))
        self.assertEqual(eng['turn_unit'](lesson,0),(0,0))
        self.assertEqual(eng['turn_unit'](lesson,4),(4,4))
    def test_ghost_only_reads_the_learner(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        for name in ('_draw_ghost','_ghost'):
            for banned in ('bpy.ops','select_set','.data.','mode_set','tool_set_by_id','from_pydata','objects.active ='):
                self.assertNotIn(banned,fns[name],name)
        self.assertIn("obj.mode != 'EDIT'",fns['_draw_ghost'])

class TextBudgetTests(unittest.TestCase):
    """Learners must follow speech while watching: short, one idea per step."""
    def test_phone_stand_respects_the_budget(self):
        import json
        d=json.loads((ROOT/'tutorial'/'content'/'phone_stand'/'lesson.json').read_text(encoding='utf8'))
        self.assertLessEqual(len(d['overview'].split()),30)
        for x in d['decisions']:
            self.assertLessEqual(len(x['title'].split()),7,x['title'])
            for b in x.get('script',[]):
                self.assertLessEqual(len(b['speech'].split()),20,b['speech'])
        for st in d['steps']:
            self.assertLessEqual(len(st.get('tool_why','').split()),18,st['id'])
            self.assertLessEqual(len(st.get('tip','').split()),20,st['id'])
    def test_default_tips_are_short(self):
        for tip in look['TOOL_TIPS'].values():self.assertLessEqual(len(tip.split()),20,tip)
    def test_prompt_states_the_budget(self):
        src=(ROOT/'tutorial'/'generation'/'worker.py').read_text(encoding='utf8')
        self.assertIn('TEXT BUDGET',src);self.assertIn('at most 30 words',src);self.assertNotIn('15–40 words',src)
        self.assertNotIn('"Decision N: <title>"',src)      # no chapter-intro banner since 2026-12-06

class BubbleTests(unittest.TestCase):
    def test_bubble_avoids_model_and_hud(self):
        model=(300,300,300,300);hud=(1100,0,500,1000)
        x,y,w,h=attention['best_bubble']((330,450),(400,200),(10,10,1090,990),(model,hud))
        overlap=lambda r:max(0,min(x+w,r[0]+r[2])-max(x,r[0]))*max(0,min(y+h,r[1]+r[3])-max(y,r[1]))
        self.assertEqual(overlap(model),0);self.assertEqual(overlap(hud),0)

class NoFollowAlongTests(unittest.TestCase):
    """User decision 2026-12-06: the automatic follow-along is gone; the player
    never changes the learner's mode, select mode or active tool. Callouts with
    check marks next to the controls guide the learner instead."""
    def setUp(self):
        self.tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        self.funcs={n.name:n for n in self.tree.body if isinstance(n,ast.FunctionDef)}
    def owners(self,needle):
        return {name for name,fn in self.funcs.items() if any(needle in ast.unparse(b) for b in fn.body)}
    def test_no_learner_mode_or_tool_writes(self):
        for needle in ('mode_set(','mesh_select_mode =','tool_set_by_id('):
            self.assertEqual(self.owners(needle),set(),needle)
        for gone in ('_follow_mode','_follow_select_mode','_follow_tool','_follow_teacher_modes'):
            self.assertNotIn(gone,self.funcs)
    def test_checklist_marks_each_ui_action(self):
        tc=runpy.run_path(str(ROOT/'turn_check.py'))
        steps=[{'operator':'mesh.bevel','tool':'Bevel','shortcut':'Ctrl+B','mode':'EDIT_MESH'}]
        items=tc['checklist'](steps,{'mode':'OBJECT','select_mode':'VERT','sel':(0,4,0),'ok':False},'edges')
        self.assertEqual([i['text'] for i in items],['Mode menu  ▸  Edit Mode','Edge select  ·  at the top','Select the yellow edges  0/4','Bevel  ·  in the toolbar'])
        self.assertEqual([i['anchor'] for i in items],['mode','selectmode','model','tool:mesh.bevel'])
        self.assertEqual(tc['current_item'](items),0)
        items=tc['checklist'](steps,{'mode':'EDIT','select_mode':'EDGE','sel':(4,4,0),'ok':False},'edges')
        self.assertEqual([i['done'] for i in items],[True,True,True,False]);self.assertEqual(tc['current_item'](items),3)
        items=tc['checklist'](steps,{'mode':'EDIT','select_mode':'VERT','sel':None,'ok':True},'edges')
        self.assertTrue(all(i['done'] for i in items));self.assertIsNone(tc['current_item'](items))
        # Object Mode: nothing can be selected yet, so the selection row is not done
        items=tc['checklist'](steps,{'mode':'OBJECT','select_mode':'VERT','sel':None,'ok':False},'edges')
        self.assertFalse(items[2]['done'])
        # resize x3 in one turn: one action row
        rs=[{'operator':'transform.resize','tool':'Scale','shortcut':'S'}]*3
        self.assertEqual(len(tc['checklist'](rs,{'mode':'EDIT'})),2)
    def test_callouts_are_draw_only(self):
        src=ast.unparse(self.funcs['_draw_turn_callouts'])+ast.unparse(self.funcs['_turn_checklist'])
        for b in ('bpy.ops','select_set','mode_set','tool_set_by_id','objects.active ='):self.assertNotIn(b,src)

class IsolationTests(unittest.TestCase):
    def test_pure_modules_have_no_blender(self):
        for name in ('camera.py','blender_look.py'):
            tree=ast.parse((ROOT/name).read_text(encoding='utf8'))
            imports={a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}
            imports|={n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)}
            self.assertFalse(imports&{'bpy','bmesh','mathutils'},name)
    def test_focus_only_writes_the_view(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8'))
        fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='step_focus')
        targets={ast.unparse(t) for n in ast.walk(fn) if isinstance(n,ast.Assign) for t in n.targets}
        writes={t for t in targets if t.startswith('view.')}
        self.assertEqual(writes,{'view.view_location','view.view_distance','view.view_rotation'})

if __name__=='__main__':unittest.main()


class TeacherColourTests(unittest.TestCase):
    """The teacher's model has its own colour, not the learner's (user feedback 2026-12-08)."""
    def test_own_colour(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("_draw_shaded(mesh,TEACHER_GIVEN if engine.is_given(S['lesson']['steps'][p['index']]) else TEACHER_NOW if project else TEACHER_SOLID,theme['light'],_trace_alpha())",src)
        self.assertIn("TEACHER_GIVEN=(.25,.55,.95)",src)     # parts without steps
        self.assertIn("GEOMETRY_FOCUS_FILL=(.87,.72,1.,.34)",src)
        self.assertIn("GEOMETRY_FOCUS_EDGE=(.91,.78,1.,.92)",src)
        self.assertIn("FOCUS_ARROW=(1.,.78,.05,1.)",src)
        self.assertIn("OPENING_DIM=(0.,0.,0.,.18)",src)
        self.assertNotIn("_draw_shaded(mesh,theme['solid'],theme['light'],_trace_alpha())",src)


class VoiceTests(unittest.TestCase):
    """Narration uses the best free macOS voice installed (user decision 2026-12-10)."""
    def _pick(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8'))
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pick_voice')
        ns={'re':__import__('re')};exec(compile(ast.Module([fn],[]),'teacher.py','exec'),ns)
        return ns['pick_voice']
    def test_prefers_premium_ava(self):
        listing=('Albert              en_US    # Hello! My name is Albert.\n'
                 'Samantha (Enhanced) en_US    # Hello! My name is Samantha.\n'
                 'Zoe (Premium)       en_US    # Hello! My name is Zoe.\n'
                 'Ava (Premium)       en_US    # Hello! My name is Ava.\n'
                 'Amélie (Premium)    fr_CA    # Bonjour! Je m’appelle Amélie.\n')
        self.assertEqual(self._pick()(listing),'Ava (Premium)')
    def test_enhanced_then_default(self):
        self.assertEqual(self._pick()('Samantha (Enhanced) en_US    # Hi.\nAlex                en_US    # Hi.\n'),'Samantha (Enhanced)')
        self.assertIsNone(self._pick()('Alex                en_US    # Hi.\n'))
    def test_voice_passed_to_say(self):
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        self.assertIn("(['-v',self.voice_used] if self.voice_used else [])",src)


class VoicePaceTests(unittest.TestCase):
    """User 2026-12-10: "too fast", and only "Hi" was heard before it moved on."""
    def _fns(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8'))
        keep=[n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name in ('voice_rate','spoken_script'))
              or (isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='VOICE_WPM')]
        ns={'re':__import__('re')};exec(compile(ast.Module(keep,[]),'teacher.py','exec'),ns)
        return ns
    def test_calm_pace_independent_of_playback_speed(self):
        ns=self._fns()
        self.assertLessEqual(ns['voice_rate'](1),150)
        self.assertLessEqual(ns['voice_rate'](3),190);self.assertGreaterEqual(ns['voice_rate'](.25),120)
    def test_breath_between_sentences(self):
        t=self._fns()['spoken_script']('Hi everyone! Today, let’s design a phone stand. We start from the cube.')
        self.assertIn('Hi everyone! [[slnc 350]] Today',t);self.assertTrue(t.endswith('[[slnc 600]]'))
        self.assertIn('0.95 m',self._fns()['spoken_script']('about 0.95 m'))     # decimals are not sentence ends
    def test_spoken_directly_and_greeting_pause(self):
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        self.assertNotIn("'/usr/bin/afplay'",src);self.assertNotIn("'-o'",src)
        adapter=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn('OVERVIEW_BEAT_PAUSE=.45',adapter)
        self.assertIn("narration_pos=dict(p,index=('orientation',index),stage='ORIENTATION')",adapter)
        self.assertIn('_set_orientation_focus(overview,',adapter)

    def test_orientation_focus_tracks_the_spoken_beat(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("S.get('orientation_started')!=index",src)
        self.assertIn("S['orientation_focus']=focus",src)
        self.assertIn("if S.get('overview_active') and S.get('orientation_triangles')",src)
        self.assertIn("focus in\n            ('blender_toolbar','blender_header','blender_mode','blender_select_modes','excam_panel')",src)
        self.assertIn("'blender_toolbar':'TOOLS'",src)
        self.assertIn("'blender_header':'HEADER'",src)
        self.assertIn("'blender_mode':'HEADER'",src)
        self.assertIn("'excam_panel':'WINDOW'",src)
        self.assertIn("OPENING_DIM=(0.,0.,0.,.18)",src)
        self.assertIn("_dim_except(ctx.region.width,ctx.region.height,hole,OPENING_DIM)",src)
        self.assertIn('_draw_opening_window_spotlight()',src)
        self.assertIn("if focus not in ('leaning_back','base')",src)
        self.assertIn('_draw_light()',src)
        self.assertIn("'move_camera_to_focus'",src)
        self.assertIn("'orientation_point'",src)
        self.assertIn("_draw_orientation_arrow()",src)
        tree=ast.parse(src);fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        arrow=fns['_draw_orientation_arrow']
        self.assertIn("focus == 'blender_header'",arrow)
        self.assertIn("focus == 'blender_toolbar'",arrow)
        self.assertIn("focus in ('blender_mode', 'blender_select_modes')",arrow)
        self.assertIn("if focus == 'excam_panel'",arrow)
        self.assertIn('_arrow(x, top - 54 * k, x, top - 4 * k',arrow)
        self.assertIn('_arrow(left + 56 * k, y, left + 4 * k, y',arrow)
        self.assertIn("_draw_shaded(mesh,TEACHER_GIVEN if engine.is_given(S['lesson']['steps'][p['index']]) else TEACHER_NOW if project else TEACHER_SOLID,theme['light'],_trace_alpha())",src)
        self.assertIn("GEOMETRY_FOCUS_FILL=(.87,.72,1.,.34)",src)
        self.assertIn("FOCUS_ARROW=(1.,.78,.05,1.)",src)
        self.assertIn("FOCUS_ARROW[0],FOCUS_ARROW[1],FOCUS_ARROW[2]",src)
        self.assertIn("OPENING_DIM=(0.,0.,0.,.18)",src)

    def test_start_base_prompt_is_conversational(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        tree=ast.parse(src);fns={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        self.assertIn('Let’s add a {base} and shape it into the stand.',fns['_start_explain'])
        self.assertNotIn('First we need a {base} to start from.',fns['_start_explain'])

    def test_teaching_and_learner_focus_use_the_same_yellow(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("_ring(*box,k,FOCUS_YELLOW)",src)
        self.assertIn("_draw_focus_frame(panel,FOCUS_YELLOW)",src)
        self.assertIn("FOCUS_YELLOW=(1.,.78,.05,1.)",src)
        self.assertNotIn("(1.,.78,.05,1.) if _spotlight_on() else ACCENT",src)
        ring=src[src.index('def _ring('):src.index('\n\n# --- Spotlight',src.index('def _ring('))]
        self.assertIn('color=(1.,.78,.05,1.)',ring)
        self.assertIn('color[0],color[1],color[2],a',ring)
        self.assertIn('GHOST_CHANGE=(*FOCUS_YELLOW[:3],.42)',src)


class SimplestWordsTests(unittest.TestCase):
    """The simplest words and nothing twice on one card (user decision 2026-12-28)."""
    def test_words(self):
        self.assertEqual(attention['without_name']('Scale makes a part bigger or smaller.','Scale'),'Makes a part bigger or smaller.')
        self.assertEqual(attention['without_name']('Base frame. Holds the engine.','Base Frame'),'Holds the engine.')
        self.assertEqual(attention['without_name']('Movement is slow.','Move'),'Movement is slow.')
        self.assertEqual(attention['speech_text']({'speech':'Group 1 of 4: Base Frame. Holds the engine.'}),'Base Frame. Holds the engine.')
        beat=attention['presented_beat']({'operator':'object.transform','tool':'Move'},'TOOL',None)
        self.assertEqual(beat['caption'],'Move slides a part.')
        for text in list(attention['TOOL_COPY'].values())+list(attention['TOOL_WORDS'].values()):self.assertLessEqual(len(text.split()),12,text)
    def test_every_module_used_is_imported(self):
        # 1.26.0 while being made: a missing import showed only when Blender drew the card.
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        for name in ('re','math','time'):self.assertIn('\nimport '+name+'\n',src)


class AuthorWordsOnCardTests(unittest.TestCase):
    """A recorded lesson's author/AI instruction replaces the action label on the card (user request 2026-12-24)."""
    def test_card_uses_told_how_only_for_recorded_action_turns(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("if told:what=label;label='';why_lines=[told]",src)
        self.assertIn("lab_h=fs*1.6 if label else 0",src)     # no empty row on the card
        self.assertIn("not any('rec' in st for st in lesson['steps'])",src)     # STEP lessons keep their cards
        self.assertIn("if not turn.get('action') or turn['first']==START",src)

    def test_task_card_leads_with_the_task_and_has_no_exact_sizes(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        body=src.split('def _draw_task_card')[1].split('\ndef ')[0]
        self.assertIn("else done or _step_do(first)\n",body)
        self.assertNotIn('TURN_MORE',body)             # no exact sizes and shortcuts (user decision 2026-12-28)
        self.assertIn("_step_reason(first)",body)
        self.assertIn("now=_now_line(turn)\n        if now:words,reason=now,'' if now==words else words",body)     # their turn: the action is large, the goal grey (2027-01-01)
        self.assertIn("if turn.get('phase')=='you' and not (ok or fix or looking or aside)",body)                 # the reason was the teacher's
        self.assertIn('CONTROLS',body)                 # what one presses is on its own ground
        self.assertIn("turn.get('action') and turn['first']!=START and _step_do(turn['first'])",src)   # other lessons keep their card
