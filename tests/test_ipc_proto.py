"""Offline unit tests for the kipy IPC proto construction in draw_curve."""
from __future__ import annotations

import math
import os
import sys
import types
import unittest
import uuid

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'plugins'))

import space_filling_curve_geom as geom
import space_filling_curve_ipc as ipc
from kipy.board_types import (BoardArc, BoardCircle, BoardPolygon,
                              BoardRectangle, BoardSegment, Group, Track, Zone)
from kipy.geometry import Vector2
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
            _normalize_polylines=ipc.KiCad11Session._normalize_polylines,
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

    def test_draw_curve_accepts_multiple_polylines(self):
        polylines = [[(0, 0), (10_000_000, 0), (10_000_000, 10_000_000)],
                     [(100_000_000, 0), (110_000_000, 0)]]
        res = ipc.KiCad11Session.draw_curve(
            self.sess, polylines, 0.2, 0,
            board_types_pb2.BoardLayer.Value('BL_F_Cu'))
        self.assertEqual(res['segments'], 3)
        tracks = [i for i in self.board.created if isinstance(i, Track)]
        self.assertEqual(len(tracks), 3)
        self.assertEqual((tracks[2].start.x, tracks[2].start.y),
                         (100_000_000, 0))
        self.assertEqual((tracks[2].end.x, tracks[2].end.y),
                         (110_000_000, 0))


MM = 1_000_000


def _graphic_proto(layer='BL_F_Cu'):
    proto = board_types_pb2.BoardGraphicShape()
    proto.id.value = str(uuid.uuid4())
    proto.layer = board_types_pb2.BoardLayer.Value(layer)
    return proto


def make_rect(x0, y0, x1, y1, layer='BL_F_Cu'):
    proto = _graphic_proto(layer)
    proto.shape.rectangle.top_left.CopyFrom(Vector2.from_xy(x0, y0).proto)
    proto.shape.rectangle.bottom_right.CopyFrom(Vector2.from_xy(x1, y1).proto)
    return BoardRectangle(proto=proto)


def make_circle(cx, cy, r, layer='BL_F_Cu'):
    proto = _graphic_proto(layer)
    proto.shape.circle.center.CopyFrom(Vector2.from_xy(cx, cy).proto)
    proto.shape.circle.radius_point.CopyFrom(Vector2.from_xy(cx + r, cy).proto)
    return BoardCircle(proto=proto)


def make_segment(x0, y0, x1, y1, layer='BL_Edge_Cuts'):
    proto = _graphic_proto(layer)
    proto.shape.segment.start.CopyFrom(Vector2.from_xy(x0, y0).proto)
    proto.shape.segment.end.CopyFrom(Vector2.from_xy(x1, y1).proto)
    return BoardSegment(proto=proto)


def make_arc(x0, y0, xm, ym, x1, y1, layer='BL_Edge_Cuts'):
    proto = _graphic_proto(layer)
    proto.shape.arc.start.CopyFrom(Vector2.from_xy(x0, y0).proto)
    proto.shape.arc.mid.CopyFrom(Vector2.from_xy(xm, ym).proto)
    proto.shape.arc.end.CopyFrom(Vector2.from_xy(x1, y1).proto)
    return BoardArc(proto=proto)


def make_polygon(points, layer='BL_Edge_Cuts'):
    proto = _graphic_proto(layer)
    poly = proto.shape.polygon.polygons.add()
    poly.outline.closed = True
    for x, y in points:
        poly.outline.nodes.add().point.CopyFrom(Vector2.from_xy(x, y).proto)
    return BoardPolygon(proto=proto)


def make_polygon_with_hole(outer, hole, layer='BL_Edge_Cuts'):
    proto = _graphic_proto(layer)
    poly = proto.shape.polygon.polygons.add()
    poly.outline.closed = True
    for x, y in outer:
        poly.outline.nodes.add().point.CopyFrom(Vector2.from_xy(x, y).proto)
    hole_line = poly.holes.add()
    hole_line.closed = True
    for x, y in hole:
        hole_line.nodes.add().point.CopyFrom(Vector2.from_xy(x, y).proto)
    return BoardPolygon(proto=proto)


def make_zone(points):
    proto = board_types_pb2.Zone()
    proto.id.value = str(uuid.uuid4())
    poly = proto.outline.polygons.add()
    poly.outline.closed = True
    for x, y in points:
        poly.outline.nodes.add().point.CopyFrom(Vector2.from_xy(x, y).proto)
    return Zone(proto=proto)


class FakeSelectionBoard(FakeBoard):
    def __init__(self, items):
        super().__init__()
        self.items = items
        self.requested_types = None

    def get_selection(self, types=None):
        self.requested_types = types
        return self.items


class TestSelectionRegion(unittest.TestCase):
    def _region(self, items):
        return ipc.region_from_selection(items)

    def test_rectangle_shape(self):
        region = self._region([make_rect(10 * MM, 20 * MM, 50 * MM, 40 * MM)])
        self.assertEqual(region['shape'], ipc.SHAPE_RECTANGLE)
        self.assertEqual(region['size_nm'], 40 * MM)
        self.assertEqual(region['height_nm'], 20 * MM)
        self.assertEqual(region['bbox'], (10 * MM, 20 * MM, 50 * MM, 40 * MM))
        self.assertEqual(region['label'], 'Rectangle')

    def test_square_shape_uses_square_contour(self):
        region = self._region([make_rect(-5 * MM, 3 * MM, 25 * MM, 33 * MM)])
        self.assertEqual(region['shape'], ipc.SHAPE_SQUARE)
        self.assertEqual(region['size_nm'], 30 * MM)
        self.assertEqual(region['height_nm'], 30 * MM)

    def test_square_outline_from_four_edge_segments(self):
        s = 30 * MM
        items = [
            make_segment(0, 0, s, 0), make_segment(s, 0, s, s),
            make_segment(s, s, 0, s), make_segment(0, s, 0, 0),
        ]
        region = self._region(items)
        self.assertEqual(region['shape'], ipc.SHAPE_SQUARE)
        self.assertEqual(region['size_nm'], s)
        self.assertEqual(region['bbox'], (0, 0, s, s))
        self.assertEqual(region['items'], 4)

    def test_circle_item(self):
        region = self._region([make_circle(20 * MM, 30 * MM, 10 * MM)])
        self.assertEqual(region['shape'], ipc.SHAPE_CIRCLE)
        self.assertEqual(region['size_nm'], 20 * MM)
        self.assertEqual(region['height_nm'], 20 * MM)
        self.assertEqual(region['bbox'], (10 * MM, 20 * MM, 30 * MM, 40 * MM))

    def test_circle_polygon(self):
        r = 12 * MM
        pts = [(round(r * math.cos(2 * math.pi * i / 32)),
                round(r * math.sin(2 * math.pi * i / 32))) for i in range(32)]
        region = self._region([make_polygon(pts)])
        self.assertEqual(region['shape'], ipc.SHAPE_CIRCLE)
        self.assertAlmostEqual(region['size_nm'] / MM, 24.0, delta=0.05)

    def test_square_polygon_is_not_circle(self):
        s = 20 * MM
        region = self._region([make_polygon([(0, 0), (s, 0), (s, s), (0, s)])])
        self.assertEqual(region['shape'], ipc.SHAPE_SQUARE)

    def test_circle_from_two_edge_arcs(self):
        r = 10 * MM
        items = [
            make_arc(r, 0, 0, r, -r, 0),
            make_arc(-r, 0, 0, -r, r, 0),
        ]
        region = self._region(items)
        self.assertEqual(region['shape'], ipc.SHAPE_CIRCLE)
        self.assertEqual(region['size_nm'], 2 * r)
        self.assertEqual(region['bbox'], (-r, -r, r, r))

    def test_zone_rectangle(self):
        pts = [(0, 0), (50 * MM, 0), (50 * MM, 20 * MM), (0, 20 * MM)]
        region = self._region([make_zone(pts)])
        self.assertEqual(region['shape'], ipc.SHAPE_RECTANGLE)
        self.assertEqual(region['size_nm'], 50 * MM)
        self.assertEqual(region['height_nm'], 20 * MM)

    def test_session_selected_region(self):
        board = FakeSelectionBoard([make_circle(0, 0, 5 * MM)])
        sess = types.SimpleNamespace(
            board=board,
            call=lambda fn, *args, **kwargs: fn(*args, **kwargs),
        )
        region = ipc.KiCad11Session.selected_region(sess)
        self.assertEqual(region['shape'], ipc.SHAPE_CIRCLE)
        self.assertEqual(region['size_nm'], 10 * MM)
        self.assertEqual(board.requested_types, ipc.SELECTION_TYPES)

    def test_empty_selection_raises(self):
        with self.assertRaises(ValueError):
            self._region([])
        with self.assertRaises(ValueError):
            self._region([object()])

    def test_fitted_points_match_region(self):
        region = self._region([make_rect(10 * MM, 5 * MM, 50 * MM, 25 * MM)])
        pts = geom.SpaceFillingCurveMethods.generate_points(
            0, region['shape'], region['size_nm'], region['height_nm'], 3,
            fit_bbox_nm=region['bbox'])
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.assertEqual((min(xs), min(ys), max(xs), max(ys)), region['bbox'])

    def test_triangle_polygon_region(self):
        pts = [(0, 0), (40 * MM, 0), (0, 40 * MM)]
        region = self._region([make_polygon(pts)])
        self.assertEqual(region['shape'], ipc.SHAPE_POLYGON)
        self.assertEqual(region['label'], 'Polygon')
        self.assertEqual(region['bbox'], (0, 0, 40 * MM, 40 * MM))
        self.assertEqual(region['size_nm'], 40 * MM)
        self.assertEqual(region['height_nm'], 40 * MM)
        self.assertIn('polygons', region)
        self.assertEqual(len(region['polygons']), 1)
        self.assertEqual(len(region['polygons'][0]), 1)
        self.assertEqual(len(region['polygons'][0][0]), 3)

    def test_diamond_polygon_region(self):
        pts = [(20 * MM, 0), (40 * MM, 20 * MM),
               (20 * MM, 40 * MM), (0, 20 * MM)]
        region = self._region([make_polygon(pts)])
        self.assertEqual(region['shape'], ipc.SHAPE_POLYGON)
        self.assertIn('polygons', region)
        self.assertEqual(len(region['polygons'][0][0]), 4)

    def test_triangle_outline_from_segments_region(self):
        items = [make_segment(0, 0, 40 * MM, 0),
                 make_segment(40 * MM, 0, 0, 40 * MM),
                 make_segment(0, 40 * MM, 0, 0)]
        region = self._region(items)
        self.assertEqual(region['shape'], ipc.SHAPE_POLYGON)
        self.assertEqual(region['items'], 3)
        self.assertEqual(len(region['polygons'][0][0]), 3)

    def test_l_shape_zone_region(self):
        pts = [(0, 0), (40 * MM, 0), (40 * MM, 10 * MM),
               (10 * MM, 10 * MM), (10 * MM, 40 * MM), (0, 40 * MM)]
        region = self._region([make_zone(pts)])
        self.assertEqual(region['shape'], ipc.SHAPE_POLYGON)
        self.assertEqual(region['bbox'], (0, 0, 40 * MM, 40 * MM))
        self.assertEqual(len(region['polygons'][0][0]), 6)

    def test_polygon_with_hole_region(self):
        outer = [(0, 0), (40 * MM, 0), (40 * MM, 40 * MM), (0, 40 * MM)]
        hole = [(15 * MM, 15 * MM), (25 * MM, 15 * MM),
                (25 * MM, 25 * MM), (15 * MM, 25 * MM)]
        region = self._region([make_polygon_with_hole(outer, hole)])
        self.assertEqual(region['shape'], ipc.SHAPE_POLYGON)
        self.assertEqual(len(region['polygons'][0]), 2)
        self.assertEqual(len(region['polygons'][0][1]), 4)

    def test_polygon_region_points_stay_inside(self):
        pts = [(0, 0), (40 * MM, 0), (0, 40 * MM)]
        region = self._region([make_polygon(pts)])
        polylines = geom.SpaceFillingCurveMethods.generate_polylines(
            0, region['shape'], region['size_nm'], region['height_nm'], 4,
            fit_bbox_nm=region['bbox'],
            clip_polygons_nm=region.get('polygons'))
        self.assertEqual(len(polylines), 1)
        segments = 0
        for pl in polylines:
            segments += len(pl) - 1
            for x, y in pl:
                self.assertGreaterEqual(x, -2)
                self.assertGreaterEqual(y, -2)
                self.assertLessEqual(x + y, 40 * MM + 2)
        self.assertGreater(segments, 10)
        self.assertLess(segments, 256)

    def test_l_shape_region_points_avoid_notch(self):
        pts = [(0, 0), (40 * MM, 0), (40 * MM, 10 * MM),
               (10 * MM, 10 * MM), (10 * MM, 40 * MM), (0, 40 * MM)]
        region = self._region([make_zone(pts)])
        polylines = geom.SpaceFillingCurveMethods.generate_polylines(
            0, region['shape'], region['size_nm'], region['height_nm'], 4,
            fit_bbox_nm=region['bbox'],
            clip_polygons_nm=region.get('polygons'))
        self.assertEqual(len(polylines), 1)
        for pl in polylines:
            for a, b in zip(pl, pl[1:]):
                mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
                in_notch = mx > 10 * MM and my > 10 * MM
                self.assertFalse(in_notch, (a, b))


if __name__ == '__main__':
    unittest.main()
