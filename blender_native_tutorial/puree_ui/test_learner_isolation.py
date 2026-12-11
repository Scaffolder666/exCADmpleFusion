"""Regression guard: the playback controller must never mutate learner models.

This checks source-level isolation without a Blender installation. Interactive
viewport and Undo behavior still need validation on a running Blender.
"""
import ast
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent/'src'/'native_tutorial'

class IsolationTests(unittest.TestCase):
    def test_teacher_has_no_blender_model_mutation(self):
        source=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        tree=ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node,ast.Call):
                call=ast.unparse(node.func)
                self.assertFalse(call.startswith(('bpy.ops.','bpy.data.')),call)
                self.assertFalse(call.endswith(('.select_set','.mode_set','.tool_set_by_id','.from_pydata')),call)
            if isinstance(node,(ast.Assign,ast.AnnAssign,ast.AugAssign)):
                targets=node.targets if isinstance(node,ast.Assign) else [node.target]
                for target in targets:
                    value=ast.unparse(target)
                    self.assertNotIn(value,('win.scene','window.scene','obj.data','obj.mode','bpy.context.view_layer.objects.active'))
    def test_playback_uses_native_compiler_outputs(self):
        tree=ast.parse((ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8'))
        update=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='update')
        source=ast.unparse(update)
        self.assertIn("step['frames'][sample]",source)
        self.assertIn('self._display(frame',source)
    def test_native_operator_execution_remains_in_compiler(self):
        source=(ROOT/'tutorial'/'compiler'/'native_compiler.py').read_text(encoding='utf8')
        for op in ('bpy.ops.mesh.extrude_region_move','bpy.ops.mesh.bevel','bpy.ops.mesh.inset','bpy.ops.mesh.intersect_boolean'):
            self.assertIn(op,source)

    def test_speech_is_padded_and_not_cut_short(self):
        source=(ROOT/'tutorial'/'runtime'/'teacher.py').read_text(encoding='utf8')
        self.assertIn('[[slnc',source)          # trailing silence in the rendered file
        self.assertIn('AUDIO_TAIL',source)      # wait for the device tail after the voice ends

if __name__=='__main__':unittest.main()
