"""Regression tests for phase gating. No Blender or network needed."""
import runpy
import unittest
from pathlib import Path
core=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'engine.py'))
position=core['position']
advance=core['advance_with_voice']
narration=core['narration']

class ClockTests(unittest.TestCase):
    def lesson(self):
        return {'steps':[{'duration':10,'frames':[{}, {}, {}],'tool':'Extrude','why':'Preserve the base'},
                         {'duration':6,'frames':[{}, {}, {}],'tool':'Bevel'}]}
    def test_long_voice_holds_every_boundary(self):
        lesson=self.lesson()
        for lo,hi in [(0,1.6),(1.6,3.2),(3.2,7.9),(7.9,9),(9,10),(10,10.96),(10.96,11.92),(11.92,14.74),(14.74,15.4),(15.4,16)]:
            t=lo+.0002
            p=position(lesson,t)
            for _ in range(200):t=advance(lesson,t,.3,True)
            self.assertLess(t,hi)
            self.assertEqual(position(lesson,t)['stage'],p['stage'])
            self.assertEqual(position(lesson,t)['index'],p['index'])
            self.assertGreaterEqual(advance(lesson,t,.3,False),hi-1e-8)
    def test_short_voice_does_not_skip_visual_duration(self):
        self.assertAlmostEqual(advance(self.lesson(),.2,.1,False),.3)
    def test_routine_narration(self):
        step={'tool':'Extrude','how':'Press E','teaching':{'emphasis':'routine'}}
        self.assertEqual(narration(step,'TOOL'),'')
        self.assertEqual(narration(step,'OPERATE'),'Press E')

class DecisionTests(unittest.TestCase):
    def setUp(self):
        self.lesson={'steps':[{'id':'a','duration':4,'frames':[{}, {}, {}]},
                              {'id':'b','duration':4,'frames':[{}, {}, {}]},
                              {'id':'c','duration':4,'frames':[{}, {}, {}]}],
                     'decisions':[{'id':'d1','title':'Stability','reasoning':'Stable base','source':'ai-inferred','step_ids':['a']},
                                  {'id':'d2','title':'Retention','reasoning':'Keep phone in place','source':'ai-inferred','step_ids':['b','c']}]}
    def test_group_navigation(self):
        chapters=core['design_decisions'](self.lesson)
        self.assertEqual([(d['start'],d['end']) for d in chapters],[(0,0),(1,2)])
        self.assertEqual(core['decision_index'](self.lesson,2),1)
    def test_only_chapter_start_is_narrated(self):
        speak=core['decision_narration']
        self.assertEqual(speak(self.lesson,{'index':0,'stage':'TOOL'}),'Stable base')
        self.assertEqual(speak(self.lesson,{'index':1,'stage':'WHY'}),'')
        self.assertEqual(speak(self.lesson,{'index':1,'stage':'TOOL'}),'Keep phone in place')
        self.assertEqual(speak(self.lesson,{'index':2,'stage':'TOOL'}),'')
        self.assertEqual(speak(self.lesson,{'index':2,'stage':'WHY'}),'')
    def test_reject_out_of_order(self):
        self.lesson['decisions'][1]['step_ids']=['c','b']
        with self.assertRaises(ValueError):core['validate_decisions'](self.lesson)

if __name__=='__main__':unittest.main()
