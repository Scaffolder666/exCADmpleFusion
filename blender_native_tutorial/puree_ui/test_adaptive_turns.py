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


if __name__=='__main__':unittest.main()
