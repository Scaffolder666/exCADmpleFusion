"""Adaptive turn size in Practice mode (user-approved 2026-12-06)."""
import ast
import runpy
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'
A=runpy.run_path(str(ROOT/'adapt.py'))
nxt=A['next_level']
PASS={'result':'pass','replays':0,'seconds':20.,'wrong_seconds':0.}


class AdaptRuleTests(unittest.TestCase):
    def test_starts_at_one_feature(self):
        self.assertEqual(A['START_LEVEL'],'FEATURE')
    def test_two_clean_turns_promote_one_level(self):
        lv,st=nxt('FEATURE',0,PASS);self.assertEqual((lv,st),('FEATURE',1))
        self.assertEqual(nxt(lv,st,PASS),('CHAPTER',0))
        self.assertEqual(nxt('CHAPTER',1,PASS),('CHAPTER',2))       # already the largest
    def test_any_struggle_demotes_at_once(self):
        for bad in ({'result':'skip'},dict(PASS,replays=2),dict(PASS,seconds=61.),dict(PASS,wrong_seconds=21.)):
            self.assertEqual(nxt('FEATURE',1,bad),('STEP',0),bad)
            self.assertEqual(nxt('CHAPTER',0,bad),('FEATURE',0),bad)   # one level per turn
        self.assertEqual(nxt('STEP',0,{'result':'skip'}),('STEP',0))
    def test_one_replay_is_neither(self):
        self.assertEqual(nxt('FEATURE',1,dict(PASS,replays=1)),('FEATURE',0))
    def test_thresholds_are_the_approved_draft(self):
        self.assertEqual((A['CLEAN_STREAK'],A['MAX_REPLAYS'],A['SLOW_SECONDS'],A['WRONG_SHAPE_SECONDS']),(2,1,60.,20.))
        self.assertEqual(nxt('FEATURE',0,dict(PASS,seconds=60.)),('FEATURE',1))
    def test_missing_is_not_a_wrong_shape(self):
        self.assertNotIn('missing',A['WRONG_SHAPES'])


class PlayerWiringTests(unittest.TestCase):
    """Wiring is read-only and silent: no learner data, no UI text."""
    def setUp(self):
        src=(ROOT/'__init__.py').read_text(encoding='utf8')
        self.fns={n.name:ast.unparse(n) for n in ast.parse(src).body if isinstance(n,ast.FunctionDef)}
    def test_turn_size_comes_from_adapt_not_a_setting(self):
        self.assertIn('_practice_level()',self.fns['_maybe_start_turn'])
        self.assertIn("adapt.next_level",self.fns['_end_turn'])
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
        src=(ROOT/'__init__.py').read_text(encoding='utf8')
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
        src=(ROOT/'__init__.py').read_text(encoding='utf8')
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
        src=(ROOT/'__init__.py').read_text(encoding='utf8')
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
        src=(ROOT/'__init__.py').read_text(encoding='utf8')
        self.assertIn("attention.narration(beat,bool(S.get('beat_turn')),_concise())",src)
        self.assertIn('attention.display_text(beat,_concise())',src)


if __name__=='__main__':unittest.main()
