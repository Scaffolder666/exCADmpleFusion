"""A Boolean as a person teaches it: what will be cut, which piece, what came of it (runtime/cutting.py)."""
import unittest

import numpy as np

from test_step_picture import box, load, picture, step

load('runtime.clips')
outline = load('runtime.outline')
plain_steps = load('runtime.plain_steps')
cutting = load('runtime.cutting')
camera = load('runtime.camera')
following = load('runtime.following')


def cut(i, target, piece, **more):
    name = f'{piece} in {target}'
    return [step(f'{i}a', target, 'object.modifier_add', box((0, 0, 0), (2, 2, 2)), type='BOOLEAN', name=name),
            step(f'{i}b', target, 'object.modifier_set', box((0, 0, 0), (2, 2, 2)), name=name, settings={'object': {'part': piece}, **more})]


def lesson(*cuts):
    steps = [step('l', 'lower', 'object.primitive_add', box((0, 0, 0), (2, 2, 2))), step('u', 'upper', 'object.primitive_add', box((0, 0, 3), (2, 2, 2))),
             step('p', 'pin', 'object.primitive_draw', box((5, 0, 0), (1, 1, 1))), step('m', 'pin', 'object.transform', box((0, 0, 0), (1, 1, 1)))]
    for c in cuts:
        steps += c
    for s in steps:
        s['part'] = {'lower': 'Lower shell', 'upper': 'Upper shell', 'pin': 'Pin block'}[s['object']]
    return steps


class CuttingTests(unittest.TestCase):
    def test_a_piece_says_what_it_will_cut_as_it_is_begun(self):
        steps = lesson(cut(1, 'lower', 'pin'))
        self.assertEqual(cutting.purpose(steps, 2), 'It will cut a piece out of the lower shell.')
        self.assertEqual((cutting.begins(steps, 2), cutting.begins(steps, 3), cutting.begins(steps, 0)), (5, None, None))
        self.assertEqual(cutting.which(steps, 5), ', the piece you just made')
        self.assertEqual(cutting.result(steps, 5), 'It is cut. The piece you cut with still covers it.')
        self.assertEqual(cutting.result(steps, 4), '')

    def test_a_piece_that_cuts_twice_is_kept_and_known_again(self):
        steps = lesson(cut(1, 'lower', 'pin'), cut(2, 'upper', 'pin'))
        self.assertEqual(cutting.purpose(steps, 2), 'It will cut a piece out of the lower shell and the upper shell.')
        self.assertEqual(cutting.result(steps, 5), 'It is cut. Keep the piece: we use it again on the upper shell.')
        self.assertEqual(cutting.which(steps, 7), ', the same piece again')
        self.assertEqual(cutting.result(steps, 7), 'It is cut. The piece you cut with still covers it.')

    def test_a_join_is_no_cut(self):
        steps = lesson(cut(1, 'lower', 'pin', operation='UNION'))
        self.assertIsNone(cutting.piece(steps, 5))
        self.assertEqual((cutting.purpose(steps, 2), cutting.result(steps, 5)), ('', ''))

    def test_the_operation_left_alone_by_the_teacher_is_wanted_too(self):
        piece = {'object': {'part': 'pin'}}
        self.assertEqual(cutting.settings('BOOLEAN', piece)['operation'], 'DIFFERENCE')
        self.assertEqual(cutting.settings('BOOLEAN', {**piece, 'operation': 'UNION'})['operation'], 'UNION')
        self.assertEqual(cutting.settings('BOOLEAN', {}), {})               # only added so far
        self.assertEqual(cutting.settings('ARRAY', {'count': 3}), {'count': 3})
        self.assertEqual(following.verdict('you', False, following.other_setting('operation', 'Difference')), 'wrong')
        self.assertIn('Cube.004', following.other_setting('object', 'Cube.004')['text'])

    def test_the_picture_after_a_cut_is_the_part_alone_with_the_new_faces(self):
        steps = lesson(cut(1, 'lower', 'pin'))
        steps[5]['frames'] = [box((0, 0, 0), (2, 2, 2)), box((0, 0, -.5), (2, 2, 1))]
        out = picture.cut(steps, 5)
        self.assertEqual((out['context'], out['before'], out['after'][0][:, 2].max()), ([], None, 0.))
        self.assertTrue(out['new'].any() and not out['new'].all())

    def test_the_part_that_is_cut_is_seen_large_enough_to_click(self):
        steps = lesson(cut(1, 'lower', 'pin'))
        centre, radius, distance = camera.work_target(steps, 5, 60 * camera.sphere(steps[5]['frames'][0]['vertices'])[1])
        self.assertGreaterEqual(radius / distance, .9 * camera.SMALLEST_CHANGE)

    def test_a_title_said_twice_is_no_sentence(self):
        steps = lesson(cut(1, 'lower', 'pin'))
        steps[5].update(rec=9, title='Set the pin modifier', do='Set the pin modifier.')
        plain_steps.fill({'steps': steps})
        self.assertEqual(steps[5]['title'], 'Pick the pin block')
        self.assertEqual(steps[5]['do'], 'Pick the pin block, to cut that shape out of the lower shell.')


if __name__ == '__main__':
    unittest.main()


def test_a_piece_is_put_away_after_its_last_cut():
    """A large disc stayed in front of a chair for the rest of the lesson (user decision 2027-01-01)."""
    cut = lambda ob, tool, **more: {'object': ob, 'part': ob, 'operator': 'object.modifier_set', 'args': {'name': 'Cut ' + tool, 'settings': {'object': {'part': tool}, **more}}}
    add = lambda ob, tool: {'object': ob, 'part': ob, 'operator': 'object.modifier_add', 'args': {'name': 'Cut ' + tool, 'type': 'BOOLEAN'}}
    make = lambda ob: {'object': ob, 'part': ob, 'operator': 'object.primitive_add', 'args': {'kind': 'cube'}}
    steps = [make('rail'), make('disc'), add('rail', 'disc'), cut('rail', 'disc'), make('back'), add('back', 'disc'), cut('back', 'disc'),
             make('pin'), add('back', 'pin'), cut('back', 'pin'), {'object': 'pin.001', 'part': 'pin.001', 'operator': 'object.duplicate', 'args': {'source': 'pin'}}]
    cutting.put_away(steps, ['disc', 'pin'])
    assert [i for i, s in enumerate(steps) if s.get('put_away')] == [6] and steps[6]['put_away'] == ['disc']      # the pin is copied later
    assert cutting.result(steps, 6) == 'It is cut. The piece is only hidden, and it still cuts.'
    assert cutting.result(steps, 3) == 'It is cut. Keep the piece: we use it again on the back.'
    cutting.put_away(steps, [])                 # a part of the model that also cuts stays in sight
    assert not any('put_away' in s for s in steps)
