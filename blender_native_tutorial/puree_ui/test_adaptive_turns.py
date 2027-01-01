"""Practice turns: always one step, one card (user decision 2026-12-26)."""
import ast
import runpy
import types
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'
A=runpy.run_path(str(ROOT/'adapt.py'))
PASS={'result':'pass','replays':0,'seconds':20.,'wrong_seconds':0.}


class AdaptRuleTests(unittest.TestCase):
    def test_starts_at_one_ui_action(self):
        # Learners do not know Blender (2026-12-08): start with one UI action per turn.
        self.assertEqual(A['START_LEVEL'],'ACTION')
        self.assertEqual(A['LEVELS'],('ACTION','PAIR','STEP','FEATURE','CHAPTER'))
    def test_turns_never_grow(self):
        # User decision 2026-12-26: always one step, one card, however well it goes.
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        for gone in ('next_level','finer','demoted','split_at_new','STREAK_TO_GROW'):
            self.assertNotIn(gone,A);self.assertNotIn(gone,src)
        self.assertNotIn("pr['level']",src)
    def test_action_holds(self):
        h=A['holds_at']
        self.assertEqual([h('ACTION',p) for p in ('mode','tool','selectmode','select')],[('mode',),('tool',),('selectmode',),('select',)])
        self.assertEqual((h('PAIR','mode'),h('PAIR','tool'),h('PAIR','select')),((),('mode','tool'),('selectmode','select')))
        self.assertEqual(h('STEP','tool'),())
        self.assertEqual([A['turn_level'](l) for l in A['LEVELS']],['STEP','STEP','STEP','FEATURE','CHAPTER'])
    def test_what_counts_as_a_struggle(self):
        for bad in ({'result':'skip'},dict(PASS,replays=2),dict(PASS,seconds=61.),dict(PASS,wrong_seconds=21.)):self.assertTrue(A['struggled'](bad),bad)
        for fine in (PASS,dict(PASS,replays=1),dict(PASS,seconds=60.)):self.assertFalse(A['struggled'](fine),fine)
    def test_missing_is_not_a_wrong_shape(self):
        self.assertNotIn('missing',A['WRONG_SHAPES'])


class PlayerWiringTests(unittest.TestCase):
    """Wiring is read-only and silent: no learner data, no UI text."""
    def setUp(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.fns={n.name:ast.unparse(n) for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)}
    def test_turn_size_is_always_the_same(self):
        self.assertIn('return adapt.START_LEVEL',self.fns['_practice_level'])
    def test_turn_ends_record_outcomes(self):
        self.assertIn("_end_turn('pass'",self.fns['_turn_tick'])
        self.assertIn("_end_turn('pass' if turn['ok_at'] else 'skip'",self.fns['_turn_action'])   # Next after a match is a pass
        self.assertIn("'replays'",self.fns['_turn_action'])
    def test_log_is_local_and_never_raises(self):
        log=self.fns['_log_turn']
        self.assertIn("user_resource('CONFIG')",log);self.assertIn('except',log)
    def test_wiring_never_writes_learner_data(self):
        for name in ('_end_turn','_log_turn','_practice_level'):
            src=self.fns[name]
            for bad in ('bpy.ops','mode_set','tool_set_by_id','.select','undo','mesh_select_mode ='):
                self.assertNotIn(bad,src,(name,bad))
    def test_hidden_card_never_blocks_a_turn(self):
        # Regression (Phone Stand start turn stuck 'waiting'): the card is hidden
        # during a turn, so its wait gates must not stop the turn check.
        tick=self.fns['_tick']
        self.assertIn("if S['playing'] and (not S.get('turn')):",tick)
        self.assertIn("and (not S.get('turn'))",tick.split("tip_hold')")[1].split('\n')[0])
    def test_silent(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertNotIn('Next: the whole decision',src)



class FadingHelpTests(unittest.TestCase):
    """Help fades with turn size and comes back where the learner is stuck
    (user-approved 2026-12-06)."""
    h=staticmethod(A['help_shown'])
    def test_one_step_turns_show_every_guide_at_once(self):
        self.assertEqual(self.h('STEP',0.,'waiting',0.),{'select':True,'checklist':True,'replay':False,'why':False})
    def test_feature_turns_hold_the_yellow_guide_back(self):
        self.assertFalse(self.h('FEATURE',5.,'missing',0.)['select'])
        self.assertTrue(self.h('FEATURE',5.,'missing',0.)['checklist'])
        self.assertTrue(self.h('FEATURE',15.,'missing',0.)['select'])
    def test_decision_turns_hold_the_checklist_back(self):
        self.assertFalse(self.h('CHAPTER',20.,'missing',0.)['checklist'])
        self.assertTrue(self.h('CHAPTER',30.,'missing',0.)['checklist'])
    def test_stuck_how_suggests_replay(self):
        self.assertFalse(self.h('FEATURE',39.,'missing',0.)['replay'])
        self.assertTrue(self.h('FEATURE',40.,'missing',0.)['replay'])
        self.assertFalse(self.h('FEATURE',90.,'shape',0.)['replay'])
    def test_wrong_shape_shows_reason_and_guides(self):
        got=self.h('CHAPTER',12.,'shape',10.)
        self.assertTrue(got['why'] and got['select'] and got['checklist'])
    def test_rule_is_wired_and_draw_only(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        fns={n.name:ast.unparse(n) for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)}
        self.assertIn('adapt.help_shown',fns['_update_help'])
        self.assertIn("_helped(turn, 'checklist')",fns['_draw_turn_callouts'])
        self.assertIn("_helped(turn, 'select')",fns['_turn_checklist'])
        card=fns['_draw_turn_card']
        self.assertIn("('TURN_WHY', 'Why?')] if ok and why_lines",card)   # no Why? button before a match
        self.assertIn("turn.get('why') or not ok",card)                   # the reason shows directly
        for name in ('_update_help','_helped','_differs_feedback'):
            for bad in ('bpy.ops','mode_set','tool_set_by_id','.select =','undo'):
                self.assertNotIn(bad,fns[name],(name,bad))
    def test_unguided_checklist_names_no_colour(self):
        T=runpy.run_path(str(ROOT/'turn_check.py'))
        steps=[{'tool':'Bevel','shortcut':'Ctrl+B','operator':'mesh.bevel','mode':'EDIT_MESH'}]
        items=T['checklist'](steps,{'mode':'EDIT','select_mode':'EDGE','sel':(0,4,0)},'edges',guided=False)
        self.assertIn('Select the edges',[i['text'] for i in items])
    def test_why_before_a_match_shows_the_teacher_not_a_verdict(self):
        T=runpy.run_path(str(ROOT/'turn_check.py'))
        lines=T['differs_feedback']({'operator':'mesh.bevel','args':{'offset':.2},'tool_why':'Round edges print cleanly.'})
        self.assertTrue(lines[0].startswith('The teacher used Bevel'))
        self.assertEqual(lines[1],"Teacher's reason: Round edges print cleanly.")



class TwoLengthTests(unittest.TestCase):
    """Detailed and concise explanations chosen adaptively (user-approved 2026-12-06)."""
    def setUp(self):
        self.att=runpy.run_path(str(ROOT/'attention.py'))
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.fns={n.name:ast.unparse(n) for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)}
    def test_concise_only_for_whole_decisions_without_replay(self):
        c=self.fns['_concise']
        self.assertIn("_practice_level() == 'CHAPTER'",c)
        self.assertIn('not _free()',c);self.assertIn("not S.get('replay_detail')",c)
    def test_replay_forces_detail_until_the_turn_ends(self):
        rep=self.fns['_turn_action'].split("'TURN_REPLAY'")[1].split('elif')[0]
        self.assertLess(rep.index('_time_set'),rep.index("S['replay_detail'] = True"))   # seeking clears it first
        self.assertIn("S['replay_detail'] = False",self.fns['_end_turn'])
        self.assertIn("S['replay_detail'] = False",self.fns['_time_set'])
    def test_spoken_equals_shown_in_both_lengths(self):
        beat={'speech':'Rounded corners stop the print lifting off the bed, at the cost of a softer look.','speech_short':'Round corners print flat.'}
        for concise in (False,True):
            self.assertEqual(self.att['narration'](beat,False,concise),self.att['display_text'](beat,concise))
        self.assertEqual(self.att['narration'](beat,False,True),'Round corners print flat.')
        self.assertTrue(self.att['narration'](beat,False,False).startswith('Rounded corners stop'))
    def test_older_tutorials_fall_back_to_speech(self):
        self.assertEqual(self.att['narration']({'speech':'Old line.'},False,True),'Old line.')
    def test_player_uses_the_choice(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("attention.narration(beat,bool(S.get('beat_turn')),_concise())",src)
        self.assertIn('attention.display_text(beat,_concise())',src)


if __name__=='__main__':unittest.main()


class ActionHoldSourceTests(unittest.TestCase):
    """One UI action at a time (user decision 2026-12-08), read-only."""
    @classmethod
    def setUpClass(cls):
        cls.src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text()
        tree=ast.parse(cls.src)
        cls.fn={n.name:ast.get_source_segment(cls.src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_action_checks_only_read_the_learner(self):
        for name in ('_action_points','_action_applies','_action_done','_action_items','_maybe_action_hold','_action_tick','_learner_vert_count'):
            body=self.fn[name]
            for bad in ('bpy.ops','select_set(','mode_set','mesh_select_mode=','.active=','undo_push'):
                self.assertNotIn(bad,body,(name,bad))
    def test_hold_runs_inside_the_demonstration_and_freezes_the_hand(self):
        self.assertIn('_maybe_action_hold(pos,time.monotonic())',self.fn['_tick'])
        self.assertIn("TEACHER.gesture_frozen=S['turn']['frozen']",self.fn['_maybe_action_hold'])
        self.assertIn("TEACHER.gesture_frozen=None",self.fn['_end_turn'])
        self.assertIn("TEACHER.gesture_frozen=None",self.fn['_time_set'])
        self.assertIn("adapt.holds_at(level,point,groups,teacher.tool_after_select(pos['step']))",self.fn["_maybe_action_hold"])
        self.assertIn('adapt.FINE_LEVELS',self.fn['_maybe_action_hold'])
        self.assertIn("needs.insert(0,'mode')",self.fn['_maybe_action_hold'])   # out of Edit Mode: Tab first
    def test_action_turn_never_marks_the_step_built(self):
        body=self.fn['_end_turn']
        head=body.split("stats=pr['stats']")[0]
        self.assertIn("if turn.get('action'):",head);self.assertIn('return',head)   # returns before done/next_level
        self.assertNotIn('next_level',head);self.assertNotIn("pr['done']",head)
        self.assertIn("else:S['turn_passed']=turn['last']",body)
    def test_operation_turn_is_one_step_at_fine_levels(self):
        self.assertIn('adapt.turn_level(level)',self.fn['_maybe_start_turn'])
    def test_seeing_it_again_brings_every_guide_back(self):
        self.assertIn("S['callouts_hidden']=False",self.fn['_turn_action'])
        self.assertIn("S['held_points']=set()",self.fn['_time_set'])
    def test_loop_cut_turn_looks_for_the_new_loop(self):
        self.assertIn('logic.has_cut(',self.fn['_check_turn'])


class ActionExplanationTests(unittest.TestCase):
    """Every held action is explained, and the teacher's reading is never cut (user feedback 2026-12-08)."""
    @classmethod
    def setUpClass(cls):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text();tree=ast.parse(src)
        cls.fn={n.name:ast.get_source_segment(src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}

    def test_a_turned_part_is_compared_where_it_lies(self):
        # A face picked on a part turned by 60 degrees was never recognised (Radial, steps 100 and 101).
        for name in ('_selection_progress','_learner_parts','_learner_points'):
            self.assertIn('_as_teacher(obj)',self.fn[name]);self.assertNotIn('decompose',self.fn[name])
        self.assertIn('lambda c:m@c',self.fn['_as_teacher'])
    def test_hold_never_cuts_the_voice(self):
        body=self.fn['_maybe_action_hold']
        self.assertNotIn('stop_voice',body)
        self.assertIn('if TEACHER.voice_pending():held.discard(key);return True',body)
        self.assertIn('not TEACHER.voice_pending()',self.fn['_action_tick'])
    def test_every_hold_is_spoken_and_its_text_is_reopenable(self):
        body=self.fn['_maybe_action_hold']
        self.assertIn('_action_explain(',body);self.assertIn('text_override=explain',body)
        self.assertNotIn("pos['step'].get('why')",body)  # rationale belongs to the completed operation turn
        self.assertIn("context=module.turn_context(S['lesson'],first,last)",self.fn['_maybe_start_turn'])
        card=self.fn['_draw_turn_card']
        self.assertIn("[turn.get('you')] if turn.get('action') and turn.get('phase')!='show'",card)
        self.assertIn("else [] if turn.get('action')",card)  # no Goal/explanation block on the teacher action card
        self.assertIn("if turn.get('more') and turn.get('more_open')",card)
        self.assertIn("_illustration(turn.get('more_image'))",card)
        self.assertNotIn("title='Watch'",card)  # visual phase cues replace the text label
        more_action=self.fn['_turn_action'].split("elif action=='TURN_MORE':",1)[1].split("elif action=='TURN_SKIP':",1)[0]
        self.assertNotIn('TEACHER.narrate',more_action)
        for a in ('mode','tool','selectmode'):
            self.assertIn("action=='%s'"%a,self.fn['_action_explain'])
    def test_tool_and_selection_wait_for_the_stage_explanation(self):
        self.assertIn('_maybe_action_hold(pos,time.monotonic(),late=True)',self.fn['_tick'])
        t=self.fn['_tick']
        self.assertLess(t.index('TEACHER.narrate(pos'),t.index('late=True'))
    def test_turn_size_changes_per_step(self):
        self.assertIn("pr['action_skips']",self.fn['_end_turn'])


class TargetFirstTests(unittest.TestCase):
    """The changed region is shown visually; the action card stays compact."""
    @classmethod
    def setUpClass(cls):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text();tree=ast.parse(src)
        cls.fn={n.name:ast.get_source_segment(src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        cls.tc=runpy.run_path(str(ROOT/'turn_check.py'))
    def test_changed_region_is_visual_not_a_redundant_goal_paragraph(self):
        self.assertNotIn("'goal':_step_goal",self.fn['_maybe_action_hold'])
        self.assertNotIn("turn.get('goal')",self.fn['_draw_turn_card'])
        self.assertIn("ghost=_ghost(S['lesson'],turn['first'],turn['last'])",self.fn['_draw_ghost'])
    def test_the_line_around_what_changed_leaves_out_the_cuts_inside_a_flat_face(self):
        space={};exec(self.fn['_around'],space);around=space['_around']
        vs=[(0,0,0),(4,0,0),(4,2,0),(2,3,0),(0,2,0)];faces=[[0,1,2,3,4]]
        part=[vs[i] for t in ((0,1,2),(0,2,3)) for i in t]           # two of the three triangles of one flat face
        lines=around(part,vs,faces);pairs=[tuple(sorted(lines[i:i+2])) for i in range(0,len(lines),2)]
        self.assertEqual(sorted(pairs),sorted(tuple(sorted((vs[a],vs[b]))) for a,b in ((0,1),(1,2),(2,3))))
    def test_learner_ahead_skips_to_the_reason(self):
        body=self.fn['_learner_ahead']
        self.assertIn("_check_turn(index,index)",body);self.assertIn("S['turn_passed']=index",body)
        self.assertIn('TEACHER.voice_pending()',body)
        self.assertIn("if _untouched(first):",self.fn['_check_turn'])     # untouched model never passes
        self.assertIn("sigs[pos['index']]=_signatures(pos['index'])",self.fn['_tick'])
        for bad in ('bpy.ops','select_set(','mode_set','undo_push'):self.assertNotIn(bad,body)
        self.assertIn('_learner_ahead(pos',self.fn['_tick']);self.assertIn('_learner_ahead(turn',self.fn['_action_tick'])
    def test_going_to_another_part_is_not_a_change_of_it(self):
        # the thigh, 2027-01-01: three parts were never rounded, because the part before was remembered
        active=['pin'];S={'lesson':{'steps':[{'part_switch':'there'},{}]},'step_sigs':{}}
        space={'S':S,'_scene_parts':lambda:[('pin',),('body',)],'_same_place':lambda it,place:it[0]=='body'}
        exec(self.fn['_signatures']+'\n'+self.fn['_untouched'],space)
        space['_learner_signature']=lambda obj=None:obj or active[0]
        for i in (0,1):S['step_sigs'][i]=space['_signatures'](i)
        active[0]='body';self.assertTrue(space['_untouched'](0));self.assertFalse(space['_untouched'](1))
        active[0]='body, rounded';self.assertFalse(space['_untouched'](0))
    def test_one_item_at_a_time(self):
        m=self.tc['selection_matches']([(0,0,0),(1,0,0),(2,0,0)],[(1,0,0)],.1)
        self.assertEqual(m,[False,True,False]);self.assertEqual(self.tc['next_pick'](m),0)
        self.assertEqual(self.tc['pick_text']([False],'faces'),'Click the flashing face')
        self.assertEqual(self.tc['pick_text']([True,False,False,False],'edges'),'Shift-click the next flashing edge  ·  2/4')
        self.assertEqual(self.tc['pick_text']([True,True,True,True],'edges',24),'Too many edges selected  ·  click a flashing edge again')
        self.assertEqual(self.tc['pick_text']([True],'faces'),'✓ 1 face selected')
        self.assertIn('_draw_next_pick(',self.fn['_draw_ghost'])
    def test_drag_explained_on_the_operation_turn(self):
        self.assertIn('blender_look.DRAG_HOW',self.fn['_maybe_start_turn'])
        self.assertIn("turn['explain']",self.fn['_turn_tick'])
    def test_no_sentence_is_ever_cut_by_a_transition(self):
        # Found 2026-12-08: narrate() raised while a sentence played, which
        # stopped playback and cut the voice. It now waits; turns end after the voice.
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text()
        self.assertNotIn("raise RuntimeError('Narration transition",src)
        self.assertIn('if self.voice_pending():return False',src)
        self.assertIn("TURN_OK_SECONDS and not TEACHER.voice_pending()",self.fn['_turn_tick'])
    def test_each_sentence_is_said_once_until_a_seek(self):
        # Found 2026-12-08: after a hold spoke its own line, the stage's
        # explanation was read again (two or three times).
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text()
        self.assertIn("key in getattr(self,'said',())",src);self.assertIn('self.said.add(key)',src)
        self.assertIn('TEACHER.said=set()',self.fn['_time_set'])


class SayWhatFirstTests(unittest.TestCase):
    """User feedback 2026-12-08: say what we are doing before asking the learner to do it."""
    @classmethod
    def setUpClass(cls):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text();tree=ast.parse(src)
        cls.fn={n.name:ast.get_source_segment(src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_start_turn_says_what_and_why(self):
        self.assertIn("S['turn']['explain']=_start_explain(",self.fn['_start_turn'])
        self.assertIn('Let’s start from the',self.fn['_start_explain'])   # 2026-12-10: start from the default cube
        self.assertIn('_step_intro_text(i)',self.fn['_step_intro'])       # the step's reason first (script review 2026-12-10)
    def test_greeting_before_the_overview(self):
        import runpy;eng=runpy.run_path(str(ROOT/'engine.py'))
        text=eng['overview_text']({'title':'Phone Stand','overview':'We start from the cube.','steps':[]})
        self.assertTrue(text.startswith('Let’s design a phone stand'))
        self.assertIn('The rear support lets the phone lean backward',text)
        self.assertIn('A broad, low base helps keep it steady',text)
        self.assertIn('why we use particular Blender tools',text)
        self.assertIn('EXCAMPLE, our guide inside Blender',text)
        self.assertEqual(eng['greeting']({'title':'Enclosure'}),
                         'We’ll explore the design choices behind this model.')
    def test_plain_direct_instructions(self):
        body=self.fn['_you_do']
        # Script review 2026-12-10: the mouse, plain words, no key lists, no 'Your turn'.
        self.assertIn("'switch to Edit Mode in the menu at the top left'",body)
        self.assertIn("' in the toolbar on the left'",body)
        self.assertIn("'select every face; check that the whole mesh turns orange'",body)
        self.assertNotIn('Your turn',self.fn['_you_line'])
    def test_each_step_is_announced_before_it_is_shown(self):
        body=self.fn['_step_intro']
        self.assertIn("TEACHER.narrate({'index':('intro',i)",body)
        self.assertIn('TEACHER.gesture_since=now',body)        # the hand waits for the sentence
        self.assertIn('_step_intro(pos,time.monotonic())',self.fn['_tick'])
        t=self.fn['_tick'];self.assertLess(t.index('_step_intro('),t.index('_maybe_action_hold(pos,time.monotonic())'))
        self.assertIn('_step_label(',self.fn['_step_banner'])
    def test_card_names_the_step_not_just_your_turn(self):
        body=self.fn['_draw_turn_card']
        self.assertIn('_turn_label(turn)',body);self.assertNotIn("title='Your turn'",body)
        self.assertNotIn(' of ',self.fn['_step_label'].split('"""')[-1])   # no 'Step 2 of 8' (user 2026-12-10)
        self.assertIn("st.get('title')",self.fn['_step_label'])


class SpotlightTests(unittest.TestCase):
    """User feedback 2026-12-08: one place to look while the teacher waits."""
    @classmethod
    def setUpClass(cls):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text();tree=ast.parse(src)
        cls.fn={n.name:ast.get_source_segment(src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_everything_but_the_target_is_dimmed_and_the_card_stays_bright(self):
        body=self.fn['_draw_viewport_pixels']
        self.assertLess(body.index('_draw_hud()'),body.index('_draw_spotlight()'))
        self.assertLess(body.index('_draw_spotlight()'),body.index('_draw_turn_card()'))
        self.assertIn('_draw_light()',self.fn['_draw_real_ui'])
        self.assertIn('_model_hole(region)',self.fn['_draw_spotlight'])
    def test_a_view_that_went_far_comes_back(self):
        # A copy pulled a long way needs a far view; the next small work does not. A learner's own zoom stays.
        import ast,types
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text();tree=ast.parse(src)
        fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='left_far')
        env={'camera':types.SimpleNamespace(TOO_FAR=1.4)};exec(ast.unparse(fn),env)
        area=lambda d:types.SimpleNamespace(spaces=types.SimpleNamespace(active=types.SimpleNamespace(region_3d=types.SimpleNamespace(view_distance=d))))
        far=lambda placed,now,wanted:env['left_far'](types.SimpleNamespace(placed=placed),area(now),wanted)
        self.assertTrue(far(240.,240.,144.));self.assertFalse(far(240.,300.,144.));self.assertFalse(far(180.,180.,144.));self.assertFalse(far(None,240.,144.))
        self.assertIn('not TEACHER.left_far(found[1],distance)',self.src if hasattr(self,'src') else (ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text())

    def test_the_same_reason_is_given_once(self):
        import ast,re,types
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text())
        fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='_step_reason')
        steps=[{'why':'Same.'},{'why':'Same.'},{'why':'Same.','why_source':'author-written'},{'why':'Other.'}]
        env={'S':{'lesson':{'steps':steps}},'cutting':types.SimpleNamespace(purpose=lambda *a:''),'_step_do':lambda i:'x','re':re};exec(ast.unparse(fn),env)
        self.assertEqual([env['_step_reason'](i) for i in range(4)],['Same.','','Same.','Other.'])

    def test_dark_while_the_teacher_works_and_bright_on_the_learners_turn(self):
        # User decision 2026-12-31: darkening is the teacher's way to say "look here"; the learner is free.
        import sys;sys.path.insert(0,str(ROOT/'tutorial'/'runtime'))
        import performing
        now=[100.];turn={'phase':'show','act':0,'acts':[{'at':('control','mode')}],'shown':{}}
        env={'S':{'turn':turn,'studio_player':True},'time':types.SimpleNamespace(monotonic=lambda:now[0]),'performing':performing,'LIGHT':100,'_k':lambda:1.,
             '_performing':lambda:turn['phase']=='show','_hand':lambda:types.SimpleNamespace(at=lambda t:(500.,400.))}
        exec(self.fn['_teacher_light'],env);light=env['_teacher_light']
        light();now[0]+=.2;self.assertTrue(0<light()[1]<1);now[0]+=.2;box,dark=light()
        self.assertEqual((dark,box),(1.,(400.,300.,200.,200.)))
        turn['phase']='you';now[0]+=.1;self.assertTrue(0<light()[1]<1);now[0]+=.4;self.assertIsNone(light())
        env['S']['turn']={};self.assertIsNone(light())
        self.assertIn('not _learner_operating()',self.fn['_pointing'])
        self.assertIn("turn.get('you_since') or turn.get('since')",self.fn['_learner_operating'])
        self.assertIn('TEACHER.learner_input_at',self.fn['_learner_operating'])
        # User request 2026-12-26: while they work nothing points at anything
        for name in ('_draw_teacher_gesture','_draw_properties','_draw_real_ui','_draw_list','_draw_drag_hint'):self.assertIn('_hands_off()',self.fn[name])
        self.assertNotIn('elif hole',self.fn['_draw_spotlight'])
    def test_of_two_holes_side_by_side_only_the_one_that_is_meant_counts(self):
        import numpy as np
        hole=lambda name,x:(name,8,np.array((x,0.,0.)),np.array((x+3.,3.,20.)))
        parts=[hole('first',0.),hole('second',1.5),hole('far',40.)]
        env={'_scene_parts':lambda:parts,'_model_span':lambda:100.,'_same_place':lambda it,p:abs(it[2][0]-p['lo'][0])<3}
        env['cutting']=types.SimpleNamespace(settings=lambda kind,taught:taught)
        for name in ('_there','_setting_matches','_modifier_matches'):exec(self.fn[name],env)
        spec={'modifier':'BOOLEAN','settings':{'object':{'part':'p2'}},'parts':{'p2':{'lo':[1.6,0,0],'hi':[4.6,3,20]}}}      # placed by hand, a little off
        matches=lambda have:env['_modifier_matches'](types.SimpleNamespace(type='BOOLEAN',object=have),spec)
        self.assertEqual([matches(n) for n in ('first','second','far',None)],[False,True,False,False])
    def test_the_outline_does_not_run_ahead_of_the_face_that_is_pulled(self):
        N=types.SimpleNamespace
        obj=N(name='Cover',type='MESH',mode='OBJECT',matrix_world=((1.,0.,0.,0.),(0.,1.,0.,0.)));plate=lambda y:[(0.,0.,0.),(38.,y,38.)]
        points=[plate(5.)]
        env={'S':{'lesson':{'steps':[{'operator':'mesh.extrude_region_move','frames':[{'vertices':plate(5.)}]}]*2}},'Vector':tuple,'time':N(monotonic=iter(range(99)).__next__),
             'TEACHER':N(world=True),'_learner_window':lambda:(N(view_layer=N(objects=N(active=obj))),0,0),'_world_points':lambda o:points[0],'_model_span':lambda:100.,
             'op_actions':N(TOL_PLACE=.05,box_of=lambda vs:{'lo':vs[0],'hi':vs[1]}),
             'following':N(shift=lambda box,want,most:[((l+h)-(a+b))/2 for l,h,a,b in zip(*box,want['lo'],want['hi'])])}
        exec(self.fn['_part_shift'],env);shift=lambda i=0:tuple(env['_part_shift'](i))
        self.assertEqual(shift(),(0,0,0));points[0]=plate(6.);self.assertEqual(shift(),(0,0,0))        # step 154: half a pull is not a part put aside
        obj.matrix_world=((1.,0.,0.,2.),(0.,1.,0.,0.));points[0]=[(2.,0.,0.),(40.,5.,38.)];self.assertEqual(shift(),(2,0,0))      # moved: follow it
    def test_a_resize_done_by_eye_needs_no_second_look(self):
        pulls=[{'key':'scale_x'},{'key':'scale_y'}];done={'scale_x'}
        steps=[{'operator':'transform.resize','frames':[]}]
        env={'S':{'lesson':{'steps':steps,'project':True}},'_object_step':lambda s:False,'_subs':lambda s:pulls,'_sub_done':lambda i,k:k in done,
             '_learner_window':lambda:(types.SimpleNamespace(view_layer=types.SimpleNamespace(objects=types.SimpleNamespace(active=types.SimpleNamespace(type='MESH')))),None,None),
             'FACE_DIRECTION_ONLY':(),'_turn_target':lambda a,b:{},'_learner_points':lambda o:([(0,0,0)],[(0,)]),'_pulled_share':lambda s:.8,
             '_pulled_enough':lambda s,x:False,'_untouched':lambda i:False}
        exec(self.fn['_check_turn'],env)
        self.assertEqual(env['_check_turn'](0,0)[0],'smaller')
        done.add('scale_y');self.assertEqual(env['_check_turn'](0,0)[0],'match')
    def test_the_view_follows_the_direction_asked_for_now(self):
        env={};exec(self.fn['_asked_keys'],env);keys=env['_asked_keys']
        item=lambda k,done:{'key':k,'done':done}
        turn={'needs':['obj_translate','obj_translate:2'],'checklist':[item('obj_translate',True),item('obj_translate:2',False)]}
        self.assertEqual(keys(turn),('obj_translate:2',))
        self.assertEqual(keys({'needs':['use'],'checklist':[]}),('use',))
        for name in ('_part_move','_request_tool_view'):self.assertIn('_asked_keys(turn)',self.fn[name])
    def test_spotlight_is_draw_only(self):
        for name in ('_start_ending','_ending_tick','_draw_ending','_rest_panel','_draw_spotlight','_model_hole','_dim_except','_focus_ui','_draw_real_ui','_learner_operating','_pointing','_teacher_light','_draw_light'):
            for bad in ('bpy.ops','select_set(','mode_set','.active=','undo_push'):
                self.assertNotIn(bad,self.fn[name],(name,bad))
    def test_part_being_changed_and_the_hand_stay_lit(self):
        self.assertIn("_change_box(turn['first'],turn['last'])",self.fn['_model_hole'])
        self.assertIn("target in (None,'properties')",self.fn['_hand_lit'])     # on the model, or crossing into the Properties editor
        body=self.fn['_draw_viewport_pixels']
        self.assertLess(body.index('_draw_spotlight()'),body.index('if _hand_lit():_draw_outline_marks();_draw_teacher_gesture()'))
        self.assertIn('if not _hand_lit():_draw_outline_marks();_draw_teacher_gesture()',body)
        self.assertIn("if turn.get('phase')!='you':_dim_except",self.fn['_draw_teacher_gesture'])
    def test_soft_edge_adds_up_to_the_same_darkness(self):
        seen=[];env={'DIM':(0.,0.,0.,.68),'_rect':lambda x,y,w,h,c:seen.append((x,y,w,h,c[3])),
                     'gpu':type('G',(),{'state':type('T',(),{'blend_set':staticmethod(lambda *_:None)})})}
        exec(self.fn['_dim_except'],env);env['_dim_except'](1000,800,(400,300,100,100),soft=50)
        def light(px,py):
            v=1.
            for x,y,w,h,a in seen:
                if x<=px<x+w and y<=py<y+h:v*=1-a
            return v
        self.assertEqual(light(450,350),1.);self.assertAlmostEqual(light(10,10),.32,2)
        self.assertGreater(light(395,350),light(370,350));self.assertGreater(light(370,350),light(340,350))
    def test_no_repeated_checklist_in_a_one_action_hold(self):
        self.assertIn("if turn.get('action'):return",self.fn['_draw_turn_callouts'])


class LayoutFallbackSourceTests(unittest.TestCase):
    """Unsure where a control is: frame the whole strip, no arrow, and say where
    to look plus a shortcut (user request 2026-12-08)."""
    @classmethod
    def setUpClass(cls):
        cls.src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')

    def test_place_reports_exactness(self):
        self.assertIn('def _ui_place(ctx,region,target,area=None,edit=None):',self.src)
        self.assertIn('return whole,False',self.src)
        self.assertIn('if box and not exact:return None',self.src)

    def test_words_follow_exactness(self):
        self.assertIn("if not _ui_exact('selectmode'):",self.src)
        self.assertIn("the three small buttons at the top",self.src)   # no shortcut fallback (2026-12-10)
        self.assertIn("if tid and not _ui_exact(('tool',tid)):",self.src)
        self.assertIn("Open Add in the menu bar at the top of the view, then Mesh",self.src)


OPS=runpy.run_path(str(ROOT/'op_actions.py'))


def _cyl_step(rot_axis=None):
    """A cylinder r=0.5 depth 2 added to a 2-unit cube (teacher frames)."""
    import math
    cube=[(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)]
    ring=[(.5*math.cos(i*math.tau/8),.5*math.sin(i*math.tau/8)) for i in range(8)]
    if rot_axis=='X':cyl=[(z,x,y) for x,y in ring for z in (-1,1)]     # lying along X
    else:cyl=[(x+3,y,z) for x,y in ring for z in (-1,1)]
    after=cube+cyl
    faces=[[0,1,3,2]]+[[8+2*i,8+2*((i+1)%8),8+2*((i+1)%8)+1,8+2*i+1] for i in range(8)]
    return {'operator':'mesh.primitive_cylinder_add','select':'keep',
            'args':{'radius':.5,'depth':2.,'location':[3,0,0] if rot_axis is None else [0,0,0],'vertices':8},
            'frames':[{'vertices':cube,'faces':[[0,1,3,2]],'selected_faces':[]},
                      {'vertices':after,'faces':faces,'selected_faces':list(range(1,9))}]}


class OperationActionTests(unittest.TestCase):
    """The operation itself in single UI actions, teacher first (user request 2026-12-08)."""
    def test_cylinder_is_add_size_place(self):
        subs=OPS['sub_actions'](_cyl_step(),22.5)
        self.assertEqual([s['key'] for s in subs],['add','size','place'])
        self.assertEqual(subs[0]['label'],'Add  ▸  Mesh  ▸  Cylinder');self.assertEqual(subs[1]['anchor'],'redo')
        self.assertIn('Radius 11.25 mm',subs[1]['label']);self.assertIn('Vertices 8',subs[1]['label'])
        self.assertIn('Location X 67.5 mm',subs[2]['label'])
        self.assertTrue(subs[0]['say'].startswith('We need a new cylinder'))   # the teacher's voice, reason first
        self.assertNotIn('Your turn',subs[0]['you']);self.assertNotIn('Shift+A',subs[0]['say'])   # 2026-12-10
        for s in subs:self.assertNotRegex(s['say'],r'Enter|, [SG], ')
    def test_lying_cylinder_gets_a_rotation(self):
        subs=OPS['sub_actions'](_cyl_step('X'))
        self.assertEqual([s['key'] for s in subs],['add','size','turn','place'])
        self.assertIn('Rotation Y 90°',subs[2]['label'])
    def test_boolean_menu_then_operation_only_when_not_default(self):
        st={'operator':'mesh.intersect_boolean','args':{'operation':'UNION'},'frames':[{'vertices':[(0,0,0)],'faces':[]}]}
        self.assertEqual([s['key'] for s in OPS['sub_actions'](st)],['boolean','operation'])
        st['args']['operation']='DIFFERENCE'
        self.assertEqual([s['key'] for s in OPS['sub_actions'](st)],['boolean'])
        # The shorthand Boolean (cutter_size) is taught as its single actions:
        # add the cube, size it axis by axis, move it, then Boolean (user's Phone Stand pass, 2026-12-08).
        st['args'].update(cutter_size=[1,1,1],cutter_center=[0,-.5,0])
        subs=OPS['sub_actions'](st)
        keys=[s['key'] for s in subs]
        self.assertEqual(keys,['add','scale_tool','scale_x','scale_y','scale_z','move_tool','move_y','boolean'])   # the tools are picked with the mouse (2026-12-10)
        cutter=next(s for s in subs if s['key']=='boolean')
        self.assertLessEqual(len(cutter['say']),160)  # fits the three-line learner explanation
        self.assertIn('Select only the box',cutter['say'])
        self.assertIn('Difference subtracts the box',cutter['say'])
        self.assertEqual(OPS['pair_groups'](OPS['sub_actions'](st))[-1],('boolean',))
        self.assertEqual(OPS['sub_actions'](st)[-1]['check'],{'type':'joined'})
    def test_cutter_boolean_ticks_when_the_cube_is_consumed(self):
        self.assertEqual(OPS['islands'](4,[(0,1),(2,3)]),2)
        ref={'sig':'a','islands':1};chk=lambda now:OPS['check']({'type':'joined'},ref,now,1.)
        self.assertFalse(chk({'sig':'a','islands':1}))       # nothing done yet
        self.assertFalse(chk({'sig':'b','islands':2}))       # cube added, not yet cut
        self.assertTrue(chk({'sig':'c','islands':1}))        # Boolean took the cube into the stand
    def test_typed_scale_and_move_one_axis_at_a_time(self):
        f=[{'vertices':[(0,0,0),(1,1,1)],'faces':[]}]
        sc=OPS['sub_actions']({'operator':'transform.resize','args':{'value':[2,1,.5]},'frames':f})
        self.assertEqual([s['key'] for s in sc],['scale_x','scale_z'])
        self.assertEqual(sc[0]['label'],'Make the shape wider')
        self.assertNotIn('2×',sc[0]['label']+' '+sc[0]['say']+' '+sc[0]['you'])
        mv=OPS['sub_actions']({'operator':'transform.translate','args':{'value':[0,0,.3]},'frames':f})
        self.assertEqual([s['label'] for s in mv],['Drag the blue arrow up'])
        self.assertNotIn('0.3 m',mv[0]['label']+' '+mv[0]['say']+' '+mv[0]['you'])
        du=OPS['sub_actions']({'operator':'mesh.duplicate_move','args':{'value':[1,0,0]},'frames':f})
        self.assertEqual([s['key'] for s in du],['duplicate','move_x'])
    def test_rough_drags_count(self):
        # Dragged by hand: within 15 % / 4 % of the model counts (script review 2026-12-10).
        ref={'sel_lo':[0,0,0],'sel_hi':[1,1,1]}
        now=lambda hx:{'sel_lo':[0,0,0],'sel_hi':[hx,1,1]}
        spec={'type':'axis_factor','axis':0,'value':2.}
        self.assertTrue(OPS['check'](spec,ref,now(2.25),10));self.assertFalse(OPS['check'](spec,ref,now(2.5),10))
        mv={'type':'axis_move','axis':0,'value':1.}
        self.assertTrue(OPS['check'](mv,ref,{'sel_lo':[1.3,0,0],'sel_hi':[2.3,1,1]},10))
        self.assertFalse(OPS['check'](mv,ref,{'sel_lo':[1.6,0,0],'sel_hi':[2.6,1,1]},10))
        self.assertTrue(OPS['check']({'type':'tool','id':'builtin.scale'},{},{'tool':'builtin.scale'},1))
        small={'type':'axis_factor','axis':0,'value':1.15}     # not scaling at all must not count
        self.assertFalse(OPS['check'](small,ref,now(1.),10));self.assertTrue(OPS['check'](small,ref,now(1.2),10));self.assertTrue(OPS['check'](small,ref,now(1.27),10))   # overshoot by a slip
    def test_drags_stay_one_action(self):
        f=[{'vertices':[(0,0,0),(1,0,0),(1,1,0)],'faces':[[0,1,2]]}]
        for op in ('mesh.extrude_region_move','mesh.bevel','mesh.inset','mesh.loopcut_slide'):
            # One action: using the tool, explained while the hand drags (user 2026-12-10).
            subs=OPS['sub_actions']({'operator':op,'args':{},'frames':f})
            subs=[x for x in subs if x['key']!='segments'];self.assertEqual([x['key'] for x in subs],['use'],op);self.assertTrue(subs[0]['say'].startswith('Now I use it.'))
        ex=OPS['sub_actions']({'operator':'mesh.extrude_region_move','args':{'distance':2.4},'frames':f})[0]
        self.assertIn('yellow handle with a plus',ex['say']);self.assertIn('matches the teacher’s outline',ex['you'])
        self.assertNotIn('2.4 m',ex['you'])
        bv=OPS['sub_actions']({'operator':'mesh.bevel','args':{'offset':.08,'segments':4},'frames':f})
        self.assertEqual([x['key'] for x in bv],['segments','use'])      # in the tool's own bar, where Blender keeps it: asked for once
        self.assertEqual((bv[0]['anchor'],bv[0]['check']['value']),('segments',4));self.assertIn('bar at the top',bv[0]['you'])
        self.assertIn('teacher’s rounded edge',bv[1]['you'])
        one=OPS['sub_actions']({'operator':'mesh.bevel','args':{'offset':.08},'frames':f});self.assertEqual(one[0]['check']['value'],1)     # a flat edge after a round one
        self.assertIn('two thirds',OPS['sub_actions']({'operator':'mesh.loopcut_slide','args':{'factor':.652},'frames':f})[0]['say'])
    def test_select_mode_is_said_even_when_on(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("We are in {blender_look.SELECT_LABELS[m]} select, so a click picks a whole",src)
    def test_checks_read_the_learner_mesh(self):
        c=OPS['check'];ref={'count':8,'sig':1,'lo':[-1,-1,-1],'hi':[1,1,1],'sel_lo':[-1,-1,-1],'sel_hi':[1,1,1]}
        self.assertTrue(c({'type':'count_up'},ref,dict(ref,count=24),2.))
        self.assertFalse(c({'type':'count_up'},ref,ref,2.))
        now=dict(ref,count=24,sel_lo=[2.5,-.5,-1],sel_hi=[3.5,.5,1])
        self.assertTrue(c({'type':'sel_dims_sorted','dims':[2,1,1]},ref,now,2.))
        self.assertFalse(c({'type':'sel_dims','dims':[2,1,1]},ref,now,2.))     # not turned yet
        self.assertTrue(c({'type':'sel_centre','centre':[3,0,0]},ref,now,2.))
        self.assertFalse(c({'type':'sel_centre','centre':[0,0,0]},ref,now,2.))
        self.assertTrue(c({'type':'axis_factor','axis':0,'value':2.},ref,dict(ref,sel_lo=[-2,-1,-1],sel_hi=[2,1,1]),2.))
        self.assertTrue(c({'type':'axis_move','axis':2,'value':.5},ref,dict(ref,sel_lo=[-1,-1,-.5],sel_hi=[1,1,1.5]),2.))
        self.assertTrue(c({'type':'changed'},ref,dict(ref,sig=2),2.))
    def test_pair_level_merges_typed_values(self):
        subs=OPS['sub_actions'](_cyl_step('X'))
        g=OPS['pair_groups'](subs);self.assertEqual(g,[('add',),('size','turn','place')])
        h=A['holds_at']
        self.assertEqual((h('PAIR','add',g),h('PAIR','size',g),h('PAIR','place',g)),(('add',),(),('size','turn','place')))
        self.assertEqual(h('ACTION','size',g),('size',))


class TeacherFirstSourceTests(unittest.TestCase):
    """The teaching phase is distinguished visually, then the learner acts."""
    @classmethod
    def setUpClass(cls):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        cls.fn={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}
    def test_hold_starts_with_the_teacher(self):
        self.assertIn("'phase': 'show'",self.fn['_maybe_action_hold'])
        self.assertIn("_you_line(pos['step'], needs)",self.fn['_maybe_action_hold'])
        self.assertIn("turn['phase'] = 'you'",self.fn['_action_tick'])
        self.assertIn("text_override=_click_line(turn) or turn['you']",self.fn['_action_tick'])
    def test_card_and_spotlight_follow_the_phase(self):
        self.assertNotIn("'Watch' if turn.get('phase') == 'show' else ''",self.fn['_draw_turn_card'])
        self.assertIn("turn.get('phase') != 'show'",self.fn['_draw_turn_card'])
        self.assertIn('TEACHER_SOLID',self.fn['_draw_turn_card'])
        self.assertIn("get('phase') == 'show'",self.fn['_spotlight_on'])
    def test_explanations_in_the_teachers_voice(self):
        src=self.fn['_action_explain']
        # Script review 2026-12-10: what a mode/tool is before using it, with the mouse.
        for s in ("Edit Mode lets us change the shape itself","I switch to Edit Mode up here","tool_intro",
                  "in the toolbar on the left","you choose what a click picks: a point, an edge, or a whole face","select_say"):self.assertIn(s,src)
        self.assertNotIn('I press',src)
    def test_operation_actions_are_held(self):
        self.assertIn('_op_points(pos)',self.fn['_maybe_action_hold'])
        self.assertIn('_sub_done(index, action)',self.fn['_action_done'])
        self.assertIn("'HUD'",(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))


class OpPointTimingTests(unittest.TestCase):
    def test_clock_stops_at_each_operation_action(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("S['elapsed']=_stop_at_op_point(old,engine.advance_with_voice(",src)
        self.assertIn("if (old['index'],sub['key']) not in held and S['elapsed']<at<new:return at",src)


class AheadNeedsOperationActionsTests(unittest.TestCase):
    def test_hidden_cutter_does_not_pass_early(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8'))
        fn={n.name:ast.unparse(n) for n in tree.body if isinstance(n,ast.FunctionDef)}['_learner_ahead']
        self.assertIn("_sub_done(index, sub['key'])",fn)


class TypedToleranceTests(unittest.TestCase):
    def test_a_cutter_two_mm_low_is_not_placed(self):
        # 64-step enclosure (2026-12-08): Z 0 instead of 0.0833 (≈1.9 mm) left the cavity closed.
        ref={'count':16,'sig':1,'lo':[-2,-1.33,-.67],'hi':[2,1.33,.67],'sel_lo':None,'sel_hi':None}
        now=dict(ref,sel_lo=[-.5,-.5,-.5],sel_hi=[.5,.5,.5])
        self.assertFalse(OPS['check']({'type':'sel_centre','centre':[0,0,.0833]},ref,now,4.))
        now=dict(ref,sel_lo=[-.5,-.5,-.4167],sel_hi=[.5,.5,.5833])
        self.assertTrue(OPS['check']({'type':'sel_centre','centre':[0,0,.0833]},ref,now,4.))


class MouseTeachingTests(unittest.TestCase):
    """Script review 2026-12-10: the hand goes to the real controls, select first
    then the tool, Scale/Move one axis at a time by dragging handles."""
    @classmethod
    def setUpClass(cls):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8');tree=ast.parse(src)
        cls.fn={n.name:ast.get_source_segment(src,n) for n in tree.body if isinstance(n,ast.FunctionDef)}
        cls.look=runpy.run_path(str(ROOT/'blender_look.py'))
    def test_hand_goes_to_controls_without_key_caps(self):
        g=self.fn['_draw_teacher_gesture']
        for t in ("_control_point(ctx,'mode')","_control_point(ctx,('tool',tid))","_control_point(ctx,'selectmode',mode)",
                  "{'add':'add','spin':'Mesh'}.get(sub['key'],'Face')","_handle_drag("):self.assertIn(t,g)
        self.assertNotIn("key='Tab'",g);self.assertNotIn('SELECT_KEYS',g)
    def test_one_arrow_to_a_control(self):
        """User 2026-12-10: two sets of arrows (yellow + blue) at the toolbar.
        While the learner's turn is open only its yellow arrow points there."""
        self.assertIn("not turn.get('ok_at')",self.fn['_turn_points_at_ui'])
        card=self.fn['_draw_turn_card']
        self.assertIn('point=_focus_point_in_view(ctx) if not ok and _pointing() else None',card)
        self.assertIn('_arrow(x+24*k,y+h,point[0]+6*k',card)
    def test_select_then_tool(self):
        src=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        self.assertIn('def tool_after_select(step):',src)
        self.assertIn("'TOOLPICK'",self.fn['_gesture_phase']);self.assertIn("(['tool'] if late and done else [])",self.fn['_action_points'])
        ad=runpy.run_path(str(ROOT/'adapt.py'))
        self.assertEqual(ad['holds_at']('PAIR','select',(),True),('mode','selectmode','select'))
        self.assertEqual(ad['holds_at']('PAIR','tool',(),True),('tool',))
        self.assertEqual(ad['holds_at']('PAIR','tool',(),False),('mode','tool'))
    def test_one_axis_at_a_time(self):
        pr,axes=self.look['axis_progress']([1.65,1.15,.12],1.,.5)
        self.assertEqual(axes,[0,1,2]);self.assertEqual(pr[0],1.);self.assertGreater(pr[1],0.);self.assertEqual(pr[2],0.)
        step={'operator':'transform.resize','args':{'value':[2.,1.,.5]},
              'frames':[{'vertices':[[-1,-1,-1],[1,1,1]],'faces':[],'selected_faces':[]}]}
        half=OPS['axis_frame'](step,.5,types.SimpleNamespace(axis_progress=self.look['axis_progress']))
        self.assertAlmostEqual(half['vertices'][1][0],2.);self.assertAlmostEqual(half['vertices'][1][2],1.)   # X done, Z not yet
        self.assertIn('along global X',self.look['header_text'](step,.3))
    def test_looping_drag_hint(self):
        self.assertIn('_draw_drag_hint()',self.fn['_draw_viewport_pixels'])
        self.assertIn('time.monotonic()',self.fn['_draw_drag_hint'])
        self.assertIn('if _drag_hint():return',self.fn['_draw_teacher_gesture'])


class TeacherCueTests(unittest.TestCase):
    """The hand says one thing at a time, in the teacher's own colour (user request 2026-12-24)."""
    def test_keys_and_numbers_are_told_from_mouse_moves(self):
        for label in ('Scale (S)  ▸  type X 25.4  ▸  Enter','Type X 25.4','Press Enter','Press Ctrl+A','Count 4'):
            self.assertTrue(OPS['is_typing'](label),label)
        for label in ('Drag the yellow handle to round the edge','Modifiers (wrench)','Click the Base'):
            self.assertFalse(OPS['is_typing'](label),label)

    def test_label_becomes_single_actions(self):
        parts=OPS['cue_parts']
        self.assertEqual(parts('Scale (S)  ▸  type X 3.175  ▸  Enter'),['Press S','Type X 3.175','Press Enter'])
        self.assertEqual(parts('Mesh  ▸  Duplicate  ▸  right-click'),['Mesh','Duplicate','Right-click'])
        self.assertEqual(parts('Shift-click the parts, this one last  ▸  Ctrl+J')[-1],'Press Ctrl+J')
        self.assertEqual(parts('Properties  ▸  Modifiers (wrench)  ▸  Add Modifier')[1],'Modifiers (wrench)')
        self.assertEqual(parts('Face  ▸  Intersect (Boolean)')[1],'Intersect (Boolean)')
        self.assertEqual(parts('Modifier panel  ▸  Count 4  ·  Constant Offset on'),['Modifier panel','Count 4','Constant Offset on'])
        self.assertEqual(parts('Drag the red arrow right'),['Drag the red arrow right'])
    def test_each_part_can_be_read_and_the_last_stays(self):
        now=OPS['cue_now'];label='Scale (S)  ▸  type X 3  ▸  Enter'
        self.assertGreaterEqual(OPS['CUE_SECONDS'],.8)
        self.assertEqual([now(label,t) for t in (0,1,2,60)],['Press S','Type X 3','Press Enter','Press Enter'])
        self.assertEqual(now(label,0,1.),'Press Enter');self.assertEqual(now('',5),'')
    def test_the_task_leads_and_the_key_is_the_small_line(self):
        # User request 2026-12-24: the cursor names the task being completed, not only what is pressed.
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        fn={n.name:ast.get_source_segment(src,n) for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)}
        steps=[{'id':'a','title':'Scale the Base'},{'id':'b','title':'Bevel'}]
        lesson={'steps':steps,'decisions':[{'title':'Stand','sections':[{'title':'Model the base plate','step_ids':['a']}]}]}
        env={'S':{'lesson':lesson},'_step_label':lambda i:steps[i]['title'],
             'engine':type('E',(),{'design_decisions':staticmethod(lambda l:l['decisions']),'decision_index':staticmethod(lambda l,i:0)})}
        exec(fn['_task_name'],env)
        self.assertEqual([env['_task_name'](i) for i in (0,1)],['Model the base plate','Bevel'])
        steps[0]['part']='Plate';steps[1]['part']='Screw';lesson['decisions'][0]['sections'][0]['step_ids']=['a','b']
        self.assertEqual(env['_task_name'](0),'Scale the Base')        # a section of several parts: the step's own name
        self.assertIn("_task_name(p['index']) if stage=='OPERATE'",fn['_draw_teacher_gesture'])
    def test_the_caption_never_covers_the_handle_to_take(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        fn={n.name:ast.get_source_segment(src,n) for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)}
        env={};exec(fn['_clear_of']+'\n\n\n'+fn['_beside'],env);card=(200,40,600,180)
        for box in ((300,300,80,60),(480,260,90,120),(20,230,60,60)):
            lx,ly=env['_beside'](box,260,60,620,860,card,1.)
            for other in (box,card):
                self.assertTrue(lx+260<=other[0] or lx>=other[0]+other[2] or ly+60<=other[1] or ly>=other[1]+other[3])
        self.assertIsNone(env['_beside']((0,0,620,860),260,60,620,860,card,1.))
    def test_whole_line_stays_on_the_learners_turn(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("get('phase')!='you':label=_cue(",src)
        self.assertIn('_cursor(x,y,2.2*k,(1,1,1,1),TEACHER_HAND)',src)


class SpinGuidanceTests(unittest.TestCase):
    """Spin for learners who never used it (user request 2026-12-15): menu, then
    the Adjust panel's Center/Axis, Angle/Steps and Use Duplicates, each checked
    on Blender's own record of the learner's last Spin."""
    def _step(self,**a):
        args=dict(angle=-5.969026,steps=19,dupli=True,center=[0.0,0.0,0.0],axis=[0.0,0.0,1.0]);args.update(a)
        return {'operator':'mesh.spin','args':args,'frames':[{'vertices':[(0,0,0)],'faces':[]}]}
    def test_menu_then_panel_actions(self):
        subs=OPS['sub_actions'](self._step(),2.5)
        self.assertEqual([s['key'] for s in subs],['spin','spin_where','spin_turn','spin_copies'])
        self.assertEqual(subs[0]['label'],'Mesh  ▸  Extrude  ▸  Spin');self.assertEqual(subs[0]['anchor'],'Mesh')
        for s in subs[1:]:self.assertEqual(s['anchor'],'redo')
        self.assertIn('Angle -342°',subs[2]['label']);self.assertIn('Steps 19',subs[2]['label'])
        self.assertIn('anticlockwise',subs[2]['say']);self.assertIn('minus sign',subs[2]['say'])
        self.assertIn('Use Duplicates',subs[3]['you'])
        self.assertIn('Axis X 0',subs[1]['label'])
    def test_no_duplicates_action_when_off(self):
        subs=OPS['sub_actions'](self._step(dupli=False,angle=1.2))
        self.assertEqual([s['key'] for s in subs],['spin','spin_where','spin_turn'])
        self.assertIn('clockwise',subs[2]['say']);self.assertNotIn('minus',subs[2]['say'])
    def test_last_op_check(self):
        m=OPS['last_op_matches'];op={'id':'MESH_OT_spin','angle':-5.97,'steps':19,'dupli':True,'center':(0.,0.,0.),'axis':(0.,0.,1.)}
        self.assertTrue(m({'id':'MESH_OT_spin','angle':-5.969026,'steps':19},op,4.))
        self.assertFalse(m({'id':'MESH_OT_spin','angle':5.969026},op,4.))          # wrong direction
        self.assertFalse(m({'id':'MESH_OT_spin','steps':12},op,4.))
        self.assertFalse(m({'id':'MESH_OT_spin','axis':[1,0,0]},op,4.))
        self.assertFalse(m({'id':'MESH_OT_spin','center':[.5,0,0]},op,4.))
        self.assertFalse(m({'id':'MESH_OT_spin'},dict(op,id='MESH_OT_bevel'),4.))
        self.assertFalse(m({'id':'MESH_OT_spin','dupli':True},None,4.))
        self.assertTrue(OPS['check']({'type':'last_op','id':'MESH_OT_spin','dupli':True},{},{'last_op':op},4.))
    def test_pair_level_keeps_the_menu_alone(self):
        subs=OPS['sub_actions'](self._step())
        self.assertEqual(OPS['pair_groups'](subs),[('spin',),('spin_where','spin_turn','spin_copies')])
    def test_menu_action_needs_a_new_spin(self):
        op={'id':'MESH_OT_spin','angle':6.28,'steps':12}
        spec={'type':'last_op','id':'MESH_OT_spin'}
        self.assertFalse(OPS['check'](spec,{'sig':1},{'sig':1,'last_op':op},4.))    # the Spin of the step before
        self.assertTrue(OPS['check'](spec,{'sig':1},{'sig':2,'last_op':op},4.))
    def test_recalculate_outside_is_a_menu_action(self):
        subs=OPS['sub_actions']({'operator':'mesh.normals_make_consistent','args':{},'frames':[{'vertices':[(0,0,0)],'faces':[]}]})
        self.assertEqual([s['key'] for s in subs],['recalc']);self.assertEqual(subs[0]['anchor'],'Mesh')
        op={'id':'MESH_OT_normals_make_consistent','inside':False}
        self.assertTrue(OPS['check'](subs[0]['check'],{'sig':1},{'sig':1,'last_op':op},4.))   # only face directions change
        self.assertFalse(OPS['check'](subs[0]['check'],{'sig':1},{'sig':1,'last_op':dict(op,inside=True)},4.))
        import json
        cat=json.loads((ROOT/'tutorial'/'tool_catalog.json').read_text(encoding='utf8'))
        self.assertIn('mesh.normals_make_consistent',cat['tools'])
    def test_merge_by_distance_is_a_menu_action(self):
        subs=OPS['sub_actions']({'operator':'mesh.remove_doubles','args':{},'frames':[{'vertices':[(0,0,0)],'faces':[]}]})
        self.assertEqual([s['key'] for s in subs],['merge_near']);self.assertEqual(subs[0]['anchor'],'Mesh')
        self.assertIn('By Distance',subs[0]['label'])
        self.assertTrue(OPS['check'](subs[0]['check'],{'sig':1},{'sig':2,'last_op':{'id':'MESH_OT_remove_doubles'}},4.))
        self.assertFalse(OPS['check'](subs[0]['check'],{'sig':1},{'sig':2,'last_op':{'id':'MESH_OT_spin'}},4.))
        import json
        cat=json.loads((ROOT/'tutorial'/'tool_catalog.json').read_text(encoding='utf8'))
        self.assertIn('mesh.remove_doubles',cat['tools'])
    def test_spin_words_follow_its_axis(self):
        import math
        def says(axis,angle):
            subs=OPS['sub_actions']({'operator':'mesh.spin','args':{'angle':angle,'steps':8,'axis':axis,'center':[0,0,0],'dupli':False},
                                     'frames':[{'vertices':[(1,0,0)],'faces':[]}]})
            return {s['key']:s['say'] for s in subs}
        z=says([0,0,1],math.pi/2)                       # unchanged for the usual upright pin
        self.assertIn('straight up, so Z is 1',z['spin_where']);self.assertIn('clockwise seen from above',z['spin_turn'])
        y=says([0,1,0],math.pi/2)                       # a section drawn in the front view
        self.assertIn('Y is 1',y['spin_where']);self.assertIn('anticlockwise seen from the front',y['spin_turn'])
    def test_player_reads_last_operation_only(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        fn=src[src.index('def _learner_last_op'):src.index('def _refresh_op_ref')]
        self.assertIn('window_manager.operators',fn)
        self.assertNotRegex(fn,r'bpy\.ops|setattr|\.select_set|mode_set')     # learner autonomy: reads only


class WireTurnCheckTests(unittest.TestCase):
    """Vertex/edge outlines (user request 2026-12-15): the turn check samples
    loose vertices and loose edges, so a wire state can match."""
    @classmethod
    def setUpClass(cls):
        cls.tc=runpy.run_path(str(ROOT/'turn_check.py'))
    def test_wire_samples(self):
        vs=[(0,0,0),(1,0,0),(1,1,0),(5,5,5)]
        pts=self.tc['wire_samples'](vs,[],[(0,1),(1,2)],per_edge=4)
        self.assertIn((0.5,0.,0.),pts);self.assertIn((5,5,5),pts)       # along an edge; a loose vertex
        self.assertEqual(len(pts),2*5+1)
    def test_face_edges_are_not_wire(self):
        vs=[(0,0,0),(1,0,0),(1,1,0),(0,1,0)]
        self.assertEqual(self.tc['wire_samples'](vs,[[0,1,2,3]],[(0,1),(1,2),(2,3),(3,0)]),[])
    def test_is_wire(self):
        self.assertTrue(self.tc['is_wire']({'vertices':[(0,0,0)],'faces':[]}))
        self.assertTrue(self.tc['is_wire']({'vertices':[(0,0,0),(1,0,0)],'faces':[],'wire_edges':[[0,1]]}))
        self.assertFalse(self.tc['is_wire']({'vertices':[(0,0,0),(1,0,0),(0,1,0)],'faces':[[0,1,2]]}))
    def test_player_uses_wire_check_and_compiler_records_wire(self):
        src=(ROOT/'tutorial'/'runtime'/'blender_adapter.py').read_text(encoding='utf8')
        self.assertIn("if t.get('wire'):return _check_wire_turn(obj,first,last,t)",src)
        comp=(ROOT/'tutorial'/'compiler'/'native_compiler.py').read_text(encoding='utf8')
        self.assertIn("frame['wire_edges']=wire",comp)
