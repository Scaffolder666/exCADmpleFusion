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

if __name__=='__main__':unittest.main()
