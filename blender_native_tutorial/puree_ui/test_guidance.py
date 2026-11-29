"""Regression tests for first-visit guidance and replay."""
import runpy
import unittest
from pathlib import Path
Tour=runpy.run_path(str(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'guidance.py'))['Tour']
D={'id':'support','start':0}
E={'id':'retention','start':2}
P={'index':0,'stage':'TOOL'}
class GuidanceTests(unittest.TestCase):
    def test_first_visit_waits_until_next(self):
        t=Tour()
        self.assertEqual(t.check(P,D),'support:intro')
        self.assertEqual(t.check(P,D),'support:intro')
        self.assertEqual(t.acknowledge(),'support:intro')
        self.assertIsNone(t.check(P,D))
    def test_reopen_remembers_acknowledged_cue(self):
        self.assertIsNone(Tour(['support:intro']).check(P,D))
    def test_repeat_chapter_does_not_block_or_disable_future_chapters(self):
        t=Tour();t.repeat('support')
        self.assertIsNone(t.check(P,D))
        self.assertEqual(t.check({'index':2,'stage':'TOOL'},E),'retention:intro')
    def test_full_replay_never_waits(self):
        t=Tour();t.repeat()
        self.assertIsNone(t.check(P,D))
        self.assertIsNone(t.check({'index':2,'stage':'TOOL'},E))
    def test_no_pause_for_internal_operations(self):
        t=Tour()
        self.assertIsNone(t.check({'index':3,'stage':'TOOL'},E))
    def test_unsupported_toolbar_uses_geometry(self):
        t=Tour()
        self.assertIsNone(t.check(P,D,False))
        self.assertEqual(t.check({'index':0,'stage':'SELECT'},D,False),'support:intro')
if __name__=='__main__':unittest.main()
