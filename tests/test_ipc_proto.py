"""Offline unit tests for the kipy IPC proto construction in draw_curve."""
from __future__ import annotations

import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'plugins'))

import space_filling_curve_geom as geom
import space_filling_curve_ipc as ipc
from kipy.board_types import BoardSegment, Group, Track
from kipy.proto.board import board_types_pb2


class FakeBoard:
    def __init__(self):
        self.created = []
        self.commits = []
        self.dropped = 0
        self.pushed = []

    def begin_commit(self):
        self.commits.append('begin')
        return types.SimpleNamespace(id='commit-1')

    def create_items(self, items):
        self.created.extend(items)
        return list(items)

    def push_commit(self, commit, message=''):
        self.pushed.append(message)

    def drop_commit(self, commit):
        self.dropped += 1

    def get_enabled_layers(self):
        return [board_types_pb2.BoardLayer.Value('BL_F_Cu'),
                board_types_pb2.BoardLayer.Value('BL_B_Cu')]

    def get_layer_name(self, layer):
        return board_types_pb2.BoardLayer.Name(layer).removeprefix('BL_').replace('_', '.', 1)


class TestIpcProto(unittest.TestCase):
    def setUp(self):
        self.board = FakeBoard()
        self.sess = types.SimpleNamespace(
            board=self.board,
            _make_item=ipc.KiCad11Session._make_item,
            call=lambda fn, *args, **kwargs: fn(*args, **kwargs),
        )
        self.points = geom.SpaceFillingCurveMethods.generate_points(0, 0, 20_000_000, 20_000_000, 3)

    def test_track_batch_and_group(self):
        res = ipc.KiCad11Session.draw_curve(
            self.sess, self.points, 0.25, 0,
            board_types_pb2.BoardLayer.Value('BL_F_Cu'))
        self.assertEqual(res['segments'], 63)
        self.assertEqual(res['group'], 'Space-Filling Curve')
        self.assertEqual(self.board.dropped, 0)
        self.assertEqual(len(self.board.pushed), 1)

        tracks = [i for i in self.board.created if isinstance(i, Track)]
        groups = [i for i in self.board.created if isinstance(i, Group)]
        self.assertEqual(len(tracks), 63)
        self.assertEqual(len(groups), 1)
        self.assertEqual(tracks[0].start.x, self.points[0][0])
        self.assertEqual(tracks[0].end.x, self.points[1][0])
        self.assertEqual(tracks[0].width, 250_000)
        self.assertEqual(tracks[0].layer, board_types_pb2.BoardLayer.Value('BL_F_Cu'))
        self.assertEqual([v.value for v in groups[0].proto.items],
                         [t.id.value for t in tracks])

    def test_graphic_lines(self):
        res = ipc.KiCad11Session.draw_curve(
            self.sess, self.points, 0.15, 1,
            board_types_pb2.BoardLayer.Value('BL_F_SilkS'))
        self.assertEqual(res['segments'], 63)
        lines = [i for i in self.board.created if isinstance(i, BoardSegment)]
        self.assertEqual(len(lines), 63)
        self.assertEqual(lines[0].proto.shape.attributes.stroke.width.value_nm, 150_000)
        self.assertEqual(lines[0].proto.shape.segment.start.x_nm, self.points[0][0])
        self.assertEqual(lines[0].proto.shape.segment.end.y_nm, self.points[1][1])

    def test_batching_large_curve(self):
        points = geom.SpaceFillingCurveMethods.generate_points(0, 0, 40_000_000, 40_000_000, 5)
        res = ipc.KiCad11Session.draw_curve(
            self.sess, points, 0.2, 0, board_types_pb2.BoardLayer.Value('BL_F_Cu'))
        self.assertEqual(res['segments'], len(points) - 1)
        self.assertGreater(len(points) - 1, ipc.BATCH_SIZE)

    def test_layer_choices(self):
        choices = ipc.KiCad11Session.layer_choices(self.sess)
        self.assertEqual(choices[0][1], 'F.Cu')
        self.assertIn('B.Cu', [name for _, name in choices])


if __name__ == '__main__':
    unittest.main()
