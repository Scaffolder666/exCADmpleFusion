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
class FacadeStateTests(unittest.TestCase):
    """2026-12-11 refactor: the root native_tutorial package is a lazy facade.
    Rebinding backend.TOUR there shadowed the player's TOUR, so seen Next stops
    were forgotten and the player waited on a stop nobody could see."""
    def test_studio_never_rebinds_backend_globals(self):
        import ast
        src=(Path(__file__).resolve().parent/'native_extension.py').read_text(encoding='utf8')
        bad=[ast.unparse(t) for n in ast.walk(ast.parse(src)) if isinstance(n,(ast.Assign,ast.AugAssign,ast.AnnAssign))
             for t in (n.targets if isinstance(n,ast.Assign) else [n.target])
             if isinstance(t,ast.Attribute) and isinstance(t.value,ast.Name) and t.value.id=='backend']
        self.assertEqual(bad,[])
        self.assertIn("runtime.TOUR=runtime.guidance.Tour(studio_store.guide_seen(ident))",src)

if __name__=='__main__':unittest.main()
