"""Upload format rules (pure). Real file reading needs CadQuery and is
exercised separately with tutorial/generation/model_readers.py."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'extension'))
import model_readers as mr

class UploadFormatTests(unittest.TestCase):
    def test_supported_formats(self):
        for name,fmt in (('a.step','STEP'),('a.STP','STEP'),('a.igs','IGES'),('a.iges','IGES'),
                         ('a.FCStd','FreeCAD'),('a.blend','Blender')):
            self.assertEqual(mr.check_upload(name),fmt)
    def test_proprietary_files_ask_for_step(self):
        for name,app in (('a.f3d','Fusion'),('a.SLDPRT','SolidWorks'),('a.ipt','Inventor')):
            with self.assertRaises(ValueError) as e:mr.check_upload(name)
            self.assertIn('export',str(e.exception));self.assertIn(app,str(e.exception))
    def test_meshes_are_refused(self):
        for name in ('a.stl','a.obj','a.glb'):
            with self.assertRaises(ValueError) as e:mr.check_upload(name)
            self.assertIn('Mesh',str(e.exception))
    def test_blend_opened_without_running_its_scripts(self):
        src=(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'tutorial'/'generation'/'model_readers.py').read_text(encoding='utf8')
        self.assertIn("'--disable-autoexec'",src);self.assertIn("'--factory-startup'",src)
        reader=(Path(__file__).resolve().parent.parent/'src'/'native_tutorial'/'tutorial'/'generation'/'blend_reader.py').read_text(encoding='utf8')
        self.assertNotIn('save_as_mainfile',reader);self.assertNotIn('save_mainfile',reader)

if __name__=='__main__':unittest.main()
