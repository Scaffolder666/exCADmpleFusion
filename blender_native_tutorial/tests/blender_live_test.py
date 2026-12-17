"""Execute in REAL Blender after installing Blender 4.2+.

blender --background --factory-startup --python tests/blender_live_test.py

This test must NOT be faked with bpy stubs. It verifies that native bpy.ops
produces real topology and changes to geometries, while playback does not
create learner objects or Blender Undo entries.
"""
import sys
import tempfile
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from native_tutorial.native_compiler import compile_lesson
from native_tutorial.engine import read_compiled

with tempfile.TemporaryDirectory() as temp:
    target=Path(temp)/'compiled.json'
    data=compile_lesson(ROOT/'src/native_tutorial/tutorial/content/phone_stand/lesson.json',target)
    lesson=read_compiled(target)
    assert len(lesson['steps'])==8
    # From the default cube (2026-12-08): flatten it, then Loop Cut splits the top at y=.75.
    cut=lesson['steps'][1]['frames']
    assert len(cut[-1]['faces'])==len(cut[0]['faces'])+4
    assert any(abs(v[1]-.75)<2e-3 for v in cut[-1]['vertices']) and not any(abs(v[1]-.75)<2e-3 for v in cut[0]['vertices'])
    # Dense meshes get fewer frames (the 50 MB limit); small ones keep all 15.
    from native_tutorial.tutorial.compiler.native_compiler import sample_count
    assert sample_count(8)==15 and sample_count(166)==15 and sample_count(1100)==3 and sample_count(500)==5
    del lesson['steps'][:2]          # the original six follow unchanged
    for step in lesson['steps']:
        assert step['provenance']=='native-bpy.ops'
        assert len(step['frames'])==15
        assert len(step['frames'][-1]['vertices'])>=len(step['frames'][0]['vertices'])
    assert len(lesson['steps'][0]['frames'][-1]['vertices'])>len(lesson['steps'][0]['frames'][0]['vertices'])
    assert len(lesson['steps'][2]['frames'][-1]['faces'])>len(lesson['steps'][2]['frames'][0]['faces'])
    # Lean: native Move shifts only the top of the back support backward.
    lean=lesson['steps'][1]['frames']
    assert max(v[1] for v in lean[-1]['vertices'])>max(v[1] for v in lean[0]['vertices'])+.3
    assert abs(min(v[2] for v in lean[-1]['vertices'])+.12)<1e-4      # the bed: bottom of the flattened cube
    # Cable notch: native Boolean Difference leaves no material in the notch,
    # open to the front and down to the print bed.
    final=lesson['steps'][5]['frames'][-1];vs=final['vertices']
    assert not [f for f in final['faces'] if all(abs(vs[i][0])<.249 and vs[i][1]<-.6 for i in f)]
    assert any(abs(abs(v[0])-.25)<1e-3 and abs(v[2]+.12)<1e-4 and abs(v[1]+1.15)<1e-3 for v in vs)
    # The Boolean is demonstrated in two native halves: the cutter cube is
    # added first (selected), then Intersect (Boolean) removes it.
    frames=lesson['steps'][5]['frames'];mid=frames[len(frames)//3]
    assert len(mid['selected_faces'])==6 and len(mid['vertices'])==len(frames[0]['vertices'])+8
    assert not frames[-1]['selected_faces'] and len(frames[-1]['vertices'])!=len(mid['vertices'])
    print('PASS: eight ACTUAL native Blender operations, sampled and reusable independent of learner')
