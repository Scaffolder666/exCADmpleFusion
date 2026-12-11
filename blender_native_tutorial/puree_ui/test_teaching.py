"""Semantic choreography regression tests, independent of Blender."""
import runpy
import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'
core=runpy.run_path(str(ROOT/'teaching.py'))
engine=runpy.run_path(str(ROOT/'engine.py'))
Tour=runpy.run_path(str(ROOT/'guidance.py'))['Tour']

class TeachingTests(unittest.TestCase):
    def setUp(self):
        self.lesson=json.loads((ROOT/'tutorial'/'content'/'phone_stand'/'lesson.json').read_text())
        # The lean decision: one step whose first beat is a SELECT/geometry cue.
        self.decision=next(d for d in engine['design_decisions'](self.lesson) if d['id']=='lean')
        self.step=next(s for s in self.lesson['steps'] if s['id']=='back-lean')
    def test_demo_scripts_validate(self):
        engine['validate_spec'](self.lesson)
        for d in self.lesson['decisions']:core['validate_script'](d)
    def test_meaningful_targets_and_silent_operation(self):
        tool=core['beat_at'](self.decision,{'step':self.step,'stage':'TOOL','index':0})
        geo=core['beat_at'](self.decision,{'step':self.step,'stage':'SELECT','index':0})
        op=core['beat_at'](self.decision,{'step':self.step,'stage':'OPERATE','index':0})
        why=core['beat_at'](self.decision,{'step':self.step,'stage':'WHY','index':0})
        # Script review 2026-12-10: the reason, the tool and the selection are said
        # in the action holds (step intro / tool_intro / select_say), so the script
        # keeps only the result beat; typed values are no longer spoken.
        self.assertIsNone(tool);self.assertIsNone(geo);self.assertIsNone(op)
        self.assertEqual(why['target'],'result');self.assertTrue(why['speech'])
        for f in ('intro','tool_intro','select_say'):self.assertTrue(self.step[f].strip())
        self.assertNotIn('0.32',self.step['select_say']+self.step['intro'])
    def test_wait_until_all_tracks_finish(self):
        hold=core['hold_for_beat']
        self.assertTrue(hold(True,False,False))
        self.assertTrue(hold(False,True,False))
        self.assertTrue(hold(False,False,True))
        self.assertFalse(hold(False,False,False))
    def test_contextual_next_and_replay(self):
        beat=self.decision['script'][0]
        key=core['cue_key'](self.decision,beat)
        t=Tour()
        self.assertEqual(t.check_key(key,self.decision['id']),key)
        self.assertEqual(t.acknowledge(),key)
        self.assertIsNone(t.check_key(key,self.decision['id']))
        t=Tour();t.repeat(self.decision['id'])
        self.assertIsNone(t.check_key(key,self.decision['id']))
    def test_reject_impossible_target(self):
        self.decision['script'][0]['target']='tool'
        with self.assertRaises(ValueError):core['validate_script'](self.decision)
if __name__=='__main__':unittest.main()
