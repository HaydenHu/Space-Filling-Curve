"""Unit tests for pure curve geometry (no KiCad dependency)."""
from __future__ import annotations

import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'plugins'))

from space_filling_curve_geom import SpaceFillingCurveMethods as G


class TestGeometry(unittest.TestCase):
    def test_all_combinations_have_no_zero_length_segments(self):
        for kind in range(3):
            for shape in range(3):
                pts = G.generate_points(kind, shape, 100_000_000, 60_000_000, 3)
                self.assertGreater(len(pts), 2, (kind, shape))
                self.assertEqual(pts, G.deduplicate(pts))
                for a, b in zip(pts, pts[1:]):
                    self.assertNotEqual(a, b, (kind, shape))

    def test_hilbert_order3_point_count(self):
        pts = G.generate_points(0, 0, 100_000_000, 100_000_000, 3)
        self.assertEqual(len(pts), 64)  # 4^3

    def test_circle_maps_to_disk(self):
        pts = G.generate_points(0, 1, 100_000_000, 100_000_000, 3)
        max_r = max((x * x + y * y) ** 0.5 for x, y in pts)
        self.assertLessEqual(max_r, 50_000_000 * 1.01)
        self.assertGreater(max_r, 40_000_000)

    def test_rectangle_respects_height(self):
        pts = G.generate_points(0, 2, 100_000_000, 40_000_000, 3)
        ys = [y for _, y in pts]
        self.assertLessEqual(max(ys), 40_000_000 * 1.01)
        self.assertGreater(max(ys), 30_000_000)

    def test_invalid_inputs(self):
        self.assertEqual(G.generate_points(0, 0, 0, 0, 3), [])
        self.assertEqual(G.generate_points(0, 0, 10_000, 10_000, 0), [])
        self.assertEqual(G.generate_points(9, 0, 10_000, 10_000, 3), [])

    def test_round_corners_fillets_right_angle(self):
        pts = [(0, 0), (10_000_000, 0), (10_000_000, 10_000_000)]
        out = G.round_corners(pts, 2_000_000)
        self.assertEqual(out[0], (0, 0))
        self.assertEqual(out[-1], (10_000_000, 10_000_000))
        # Tangency points sit one radius away from the corner on each leg.
        self.assertIn((8_000_000, 0), out)
        self.assertIn((10_000_000, 2_000_000), out)
        centre = (8_000_000, 2_000_000)
        arc = out[2:-2]
        self.assertGreaterEqual(len(arc), 2)
        for x, y in arc:
            self.assertAlmostEqual(math.hypot(x - centre[0], y - centre[1]),
                                   2_000_000, delta=2)
            self.assertLessEqual(x, 10_000_000)
            self.assertLessEqual(y, 2_000_000)

    def test_round_corners_clamps_radius_to_segment(self):
        pts = [(0, 0), (1_000_000, 0), (1_000_000, 10_000_000)]
        out = G.round_corners(pts, 5_000_000)
        # Tangent length is limited to half of the short (1 mm) segment.
        self.assertIn((500_000, 0), out)
        self.assertIn((1_000_000, 500_000), out)
        self.assertEqual(out[0], (0, 0))
        self.assertEqual(out[-1], (1_000_000, 10_000_000))
        self.assertEqual(out, G.deduplicate(out))

    def test_round_corners_keeps_straight_and_disabled(self):
        straight = [(0, 0), (5_000_000, 0), (10_000_000, 0)]
        self.assertEqual(G.round_corners(straight, 1_000_000), straight)
        corner = [(0, 0), (10_000_000, 0), (10_000_000, 10_000_000)]
        self.assertEqual(G.round_corners(corner, 0), corner)

    def test_rounded_all_combinations(self):
        for kind in range(3):
            for shape in range(3):
                base = G.generate_points(kind, shape, 100_000_000, 60_000_000, 3)
                rounded = G.generate_points(
                    kind, shape, 100_000_000, 60_000_000, 3,
                    corner_radius_nm=2_000_000)
                self.assertGreater(len(rounded), len(base), (kind, shape))
                self.assertEqual(rounded, G.deduplicate(rounded))
                self.assertEqual(rounded[0], base[0])
                self.assertEqual(rounded[-1], base[-1])
                xs = [p[0] for p in base]
                ys = [p[1] for p in base]
                for x, y in rounded:
                    self.assertGreaterEqual(x, min(xs) - 2)
                    self.assertLessEqual(x, max(xs) + 2)
                    self.assertGreaterEqual(y, min(ys) - 2)
                    self.assertLessEqual(y, max(ys) + 2)

    def test_fit_bbox_exact_extents(self):
        bbox = (10_000_000, 20_000_000, 50_000_000, 40_000_000)
        for kind in range(3):
            for shape in range(3):
                pts = G.generate_points(kind, shape, 20_000_000, 20_000_000, 3,
                                        fit_bbox_nm=bbox)
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                self.assertEqual((min(xs), min(ys), max(xs), max(ys)), bbox,
                                 (kind, shape))
                for a, b in zip(pts, pts[1:]):
                    self.assertNotEqual(a, b)

    def test_fit_bbox_with_rounded_corners_stays_inside(self):
        bbox = (0, 0, 40_000_000, 25_000_000)
        for kind in range(3):
            for shape in range(3):
                pts = G.generate_points(kind, shape, 20_000_000, 20_000_000, 3,
                                        corner_radius_nm=1_000_000,
                                        fit_bbox_nm=bbox)
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                self.assertGreaterEqual(min(xs), bbox[0])
                self.assertLessEqual(max(xs), bbox[2])
                self.assertGreaterEqual(min(ys), bbox[1])
                self.assertLessEqual(max(ys), bbox[3])
                self.assertGreater(max(xs) - min(xs), 0.9 * (bbox[2] - bbox[0]))
                self.assertGreater(max(ys) - min(ys), 0.9 * (bbox[3] - bbox[1]))
                self.assertEqual(pts, G.deduplicate(pts))

    def test_fit_to_bbox_handles_degenerate_input(self):
        self.assertEqual(G.fit_to_bbox([], (0, 0, 10, 10)), [])
        self.assertEqual(G.fit_to_bbox([(5, 5)], (1, 2, 3, 4)), [(1.0, 2.0)])

    def test_sample_arc_circle(self):
        pts = G.sample_arc((10_000_000, 0), (0, 10_000_000),
                           (-10_000_000, 0))
        self.assertGreater(len(pts), 5)
        self.assertAlmostEqual(pts[0][0], 10_000_000, delta=1)
        self.assertAlmostEqual(pts[-1][0], -10_000_000, delta=1)
        for x, y in pts:
            self.assertAlmostEqual(math.hypot(x, y), 10_000_000, delta=10)

    def test_sample_arc_collinear(self):
        pts = G.sample_arc((0, 0), (5_000_000, 0), (10_000_000, 0))
        self.assertEqual(pts, [(0.0, 0.0), (5_000_000.0, 0.0),
                               (10_000_000.0, 0.0)])

    def test_generate_polylines_matches_generate_points(self):
        pts = G.generate_points(0, 0, 20_000_000, 20_000_000, 3)
        polylines = G.generate_polylines(0, 0, 20_000_000, 20_000_000, 3)
        self.assertEqual(len(polylines), 1)
        self.assertEqual(polylines[0], pts)

    def test_clip_polyline_to_triangle(self):
        mm = 1_000_000
        triangle = [[(0.0, 0.0), (40.0 * mm, 0.0), (0.0, 40.0 * mm)]]
        polylines = G.generate_polylines(
            0, 3, 40 * mm, 40 * mm, 4,
            fit_bbox_nm=(0, 0, 40 * mm, 40 * mm),
            clip_polygons_nm=[triangle])
        self.assertEqual(len(polylines), 1)
        pl = polylines[0]
        total = len(pl) - 1
        self.assertLess(total, 16 ** 2)
        self.assertGreater(total, 10)
        self.assertEqual(pl, G.deduplicate(pl))
        for a, b in zip(pl, pl[1:]):
            self.assertNotEqual(a, b)
            self.assertTrue(G.segment_inside(a, b, [triangle]), (a, b))
        for x, y in pl:
            self.assertGreaterEqual(x, -2)
            self.assertGreaterEqual(y, -2)
            self.assertLessEqual(x + y, 40 * mm + 2)

    def test_meander_continuous_for_all_shapes(self):
        mm = 1_000_000
        cases = {
            'triangle': [[(0.0, 0.0), (40.0 * mm, 0.0), (0.0, 40.0 * mm)]],
            'L-shape': [[(0.0, 0.0), (40.0 * mm, 0.0), (40.0 * mm, 15.0 * mm),
                         (15.0 * mm, 15.0 * mm), (15.0 * mm, 40.0 * mm),
                         (0.0, 40.0 * mm)]],
            'hole': [
                [(0.0, 0.0), (40.0 * mm, 0.0),
                 (40.0 * mm, 40.0 * mm), (0.0, 40.0 * mm)],
                [(15.0 * mm, 15.0 * mm), (25.0 * mm, 15.0 * mm),
                 (25.0 * mm, 25.0 * mm), (15.0 * mm, 25.0 * mm)],
            ],
        }
        for name, rings in cases.items():
            with self.subTest(shape=name):
                polylines = G.generate_polylines(
                    0, 3, 40 * mm, 40 * mm, 4,
                    fit_bbox_nm=(0, 0, 40 * mm, 40 * mm),
                    clip_polygons_nm=[rings])
                # A heating path must be ONE continuous polyline...
                self.assertEqual(len(polylines), 1)
                pl = polylines[0]
                self.assertEqual(pl, G.deduplicate(pl))
                self.assertGreater(len(pl), 20)
                # ...and every single segment must stay inside the outline.
                for a, b in zip(pl, pl[1:]):
                    self.assertTrue(G.segment_inside(a, b, [rings]), (name, a, b))

    def test_meander_rounded_corners_stay_inside(self):
        mm = 1_000_000
        triangle = [[(0.0, 0.0), (40.0 * mm, 0.0), (0.0, 40.0 * mm)]]
        polylines = G.generate_polylines(
            0, 3, 40 * mm, 40 * mm, 4, corner_radius_nm=300_000,
            fit_bbox_nm=(0, 0, 40 * mm, 40 * mm),
            clip_polygons_nm=[triangle])
        self.assertEqual(len(polylines), 1)
        pl = polylines[0]
        self.assertEqual(pl, G.deduplicate(pl))
        for a, b in zip(pl, pl[1:]):
            self.assertNotEqual(a, b)
            self.assertTrue(G.segment_inside(a, b, [triangle]), (a, b))
        for x, y in pl:
            self.assertLessEqual(x + y, 40 * mm + 2)

    def test_connect_polylines_bridges_hole(self):
        mm = 1_000_000
        outer = [(0.0, 0.0), (40.0 * mm, 0.0),
                 (40.0 * mm, 40.0 * mm), (0.0, 40.0 * mm)]
        hole = [(15.0 * mm, 15.0 * mm), (25.0 * mm, 15.0 * mm),
                (25.0 * mm, 25.0 * mm), (15.0 * mm, 25.0 * mm)]
        rings = [outer, hole]
        left = [(5.0 * mm, 20.0 * mm), (15.0 * mm, 20.0 * mm)]
        right = [(25.0 * mm, 20.0 * mm), (35.0 * mm, 20.0 * mm)]
        pl = G.connect_polylines([left, right], [rings])
        self.assertGreater(len(pl), 4)
        for a, b in zip(pl, pl[1:]):
            self.assertTrue(G.segment_inside(a, b, [rings]), (a, b))

    def test_clip_polyline_with_hole(self):
        mm = 1_000_000
        outer = [(0.0, 0.0), (40.0 * mm, 0.0),
                 (40.0 * mm, 40.0 * mm), (0.0, 40.0 * mm)]
        hole = [(15.0 * mm, 15.0 * mm), (25.0 * mm, 15.0 * mm),
                (25.0 * mm, 25.0 * mm), (15.0 * mm, 25.0 * mm)]
        polylines = G.generate_polylines(
            0, 3, 40 * mm, 40 * mm, 4,
            fit_bbox_nm=(0, 0, 40 * mm, 40 * mm),
            clip_polygons_nm=[[outer, hole]])
        self.assertEqual(len(polylines), 1)
        for pl in polylines:
            for a, b in zip(pl, pl[1:]):
                mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
                inside_hole = (15 * mm < mx < 25 * mm
                               and 15 * mm < my < 25 * mm)
                self.assertFalse(inside_hole, (a, b))

    def test_clip_polyline_with_rounded_corners(self):
        mm = 1_000_000
        triangle = [[(0.0, 0.0), (40.0 * mm, 0.0), (0.0, 40.0 * mm)]]
        polylines = G.generate_polylines(
            0, 3, 40 * mm, 40 * mm, 3, corner_radius_nm=500_000,
            fit_bbox_nm=(0, 0, 40 * mm, 40 * mm),
            clip_polygons_nm=[triangle])
        self.assertEqual(len(polylines), 1)
        for pl in polylines:
            self.assertEqual(pl, G.deduplicate(pl))
            for x, y in pl:
                self.assertLessEqual(x + y, 40 * mm + 2)

    def test_segment_inside_rejects_notch_crossing(self):
        mm = 1_000_000
        ring = [(0, 0), (24 * mm, 0), (24 * mm, 25 * mm),
                (40 * mm, 25 * mm), (40 * mm, 42 * mm), (0, 42 * mm)]
        # Diagonal jumping across the bottom-right notch must be rejected.
        self.assertFalse(G.segment_inside(
            (24 * mm - 300_000, 23 * mm), (40 * mm - 300_000, 29 * mm),
            [[ring]]))
        # Orthogonal detour along the notch corner stays inside.
        self.assertTrue(G.segment_inside(
            (24 * mm - 300_000, 23 * mm), (24 * mm - 300_000, 29 * mm),
            [[ring]]))
        self.assertTrue(G.segment_inside(
            (24 * mm - 300_000, 29 * mm), (40 * mm - 300_000, 29 * mm),
            [[ring]]))

    def test_meander_notch_l_shape_never_crosses_notch(self):
        mm = 1_000_000
        width, height = 40 * mm, 42 * mm
        nx, ny = 24 * mm, 25 * mm
        rings = [[(0, 0), (nx, 0), (nx, ny), (width, ny),
                  (width, height), (0, height)]]
        for order in (3, 4):
            with self.subTest(order=order):
                polylines = G.generate_polylines(
                    0, 3, width, height, order,
                    fit_bbox_nm=(0, 0, width, height),
                    clip_polygons_nm=[rings])
                self.assertEqual(len(polylines), 1)
                pl = polylines[0]
                self.assertEqual(pl, G.deduplicate(pl))
                self.assertGreater(len(pl), 10)
                for a, b in zip(pl, pl[1:]):
                    self.assertTrue(G.segment_inside(a, b, [rings]),
                                    (order, a, b))
                for x, y in pl:
                    self.assertFalse(x > nx and y < ny, (order, x, y))

    def test_meander_notch_rounded_corners_stay_inside(self):
        mm = 1_000_000
        width, height = 40 * mm, 42 * mm
        nx, ny = 24 * mm, 25 * mm
        rings = [[(0, 0), (nx, 0), (nx, ny), (width, ny),
                  (width, height), (0, height)]]
        polylines = G.generate_polylines(
            0, 3, width, height, 4, corner_radius_nm=1_500_000,
            fit_bbox_nm=(0, 0, width, height),
            clip_polygons_nm=[rings])
        self.assertEqual(len(polylines), 1)
        pl = polylines[0]
        for a, b in zip(pl, pl[1:]):
            self.assertTrue(G.segment_inside(a, b, [rings]), (a, b))
        for x, y in pl:
            self.assertFalse(x > nx and y < ny, (x, y))

    def _assert_meander_clean(self, rings, width, height, order,
                              inset_nm, spacing_nm, corner_nm=0):
        mm = 1_000_000
        polylines = G.generate_polylines(
            0, 3, width, height, order,
            corner_radius_nm=corner_nm,
            fit_bbox_nm=(0, 0, width, height),
            clip_polygons_nm=[rings],
            inset_nm=inset_nm, pad_spacing_nm=spacing_nm)
        self.assertEqual(len(polylines), 1)
        pl = polylines[0]
        edges = G._outline_edges([rings])
        for p in pl:
            self.assertTrue(G.point_in_polygons(p[0], p[1], [rings]), p)
            self.assertGreaterEqual(
                G._dist_to_edges(p[0], p[1], edges), inset_nm - 5_000, p)
        for a, b in zip(pl, pl[1:]):
            self.assertTrue(G.segment_inside(a, b, [rings]), (a, b))
        segs = list(zip(pl, pl[1:]))
        for i in range(len(segs)):
            for j in range(i + 2, len(segs)):
                self.assertFalse(
                    G._segments_conflict(segs[i][0], segs[i][1],
                                         segs[j][0], segs[j][1]),
                    (order, i, j, segs[i], segs[j]))
        if spacing_nm > 0:
            dx = pl[0][0] - pl[-1][0]
            dy = pl[0][1] - pl[-1][1]
            self.assertAlmostEqual(dx * dx + dy * dy,
                                   spacing_nm * spacing_nm,
                                   delta=spacing_nm * spacing_nm * 0.001)
        self.assertGreater(len(pl), 6)
        self.assertEqual(pl, G.deduplicate(pl))
        return pl

    def test_meander_inset_and_pad_spacing_notch_l(self):
        mm = 1_000_000
        width, height = 40 * mm, 42 * mm
        nx, ny = 24 * mm, 25 * mm
        rings = [[(0, 0), (nx, 0), (nx, ny), (width, ny),
                  (width, height), (0, height)]]
        for order in (2, 3, 4, 5):
            with self.subTest(order=order):
                pl = self._assert_meander_clean(
                    rings, width, height, order,
                    inset_nm=500_000, spacing_nm=2_500_000)
                for x, y in pl:
                    self.assertFalse(x > nx and y < ny, (order, x, y))

    def test_meander_custom_inset_and_rounded_corners(self):
        mm = 1_000_000
        rings = [[(0, 0), (40 * mm, 0), (40 * mm, 15 * mm),
                  (15 * mm, 15 * mm), (15 * mm, 40 * mm), (0, 40 * mm)]]
        self._assert_meander_clean(rings, 40 * mm, 40 * mm, 4,
                                   inset_nm=1_000_000,
                                   spacing_nm=2_500_000,
                                   corner_nm=800_000)

    def test_meander_inset_stays_clear_across_shapes(self):
        mm = 1_000_000
        shapes = {
            'triangle': [[(0, 0), (40 * mm, 0), (0, 40 * mm)]],
            'stairs': [[(0, 0), (40 * mm, 0), (40 * mm, 10 * mm),
                        (30 * mm, 10 * mm), (30 * mm, 20 * mm),
                        (20 * mm, 20 * mm), (20 * mm, 30 * mm),
                        (10 * mm, 30 * mm), (10 * mm, 40 * mm),
                        (0, 40 * mm)]],
            'frame+hole': [
                [(0, 0), (40 * mm, 0), (40 * mm, 40 * mm),
                 (0, 40 * mm)],
                [(15 * mm, 15 * mm), (25 * mm, 15 * mm),
                 (25 * mm, 25 * mm), (15 * mm, 25 * mm)]],
        }
        for name, rings in shapes.items():
            for order in (2, 3, 4):
                with self.subTest(shape=name, order=order):
                    self._assert_meander_clean(
                        rings, 40 * mm, 40 * mm, order,
                        inset_nm=500_000, spacing_nm=2_500_000)

    def test_meander_without_pads_is_continuous(self):
        mm = 1_000_000
        rings = [[(0, 0), (24 * mm, 0), (24 * mm, 25 * mm),
                  (40 * mm, 25 * mm), (40 * mm, 42 * mm), (0, 42 * mm)]]
        pl = self._assert_meander_clean(
            rings, 40 * mm, 42 * mm, 3, inset_nm=300_000, spacing_nm=0)
        self.assertGreater(len(pl), 10)


    def test_meander_row_spacing_parameter(self):
        mm = 1_000_000
        size = 40 * mm
        rings = [[(0, 0), (size, 0), (size, size), (0, size)]]
        for spacing_mm, expected_rows in ((3.0, 12), (2.0, 18)):
            with self.subTest(spacing_mm=spacing_mm):
                pl = self._assert_meander_clean(
                    rings, size, size, 1, inset_nm=500_000,
                    spacing_nm=2_500_000)
                polylines = G.generate_polylines(
                    0, 3, size, size, 1,
                    fit_bbox_nm=(0, 0, size, size),
                    clip_polygons_nm=[rings],
                    inset_nm=500_000, pad_spacing_nm=2_500_000,
                    pitch_nm=int(spacing_mm * mm))
                self.assertEqual(len(polylines), 1)
                pl = polylines[0]
                row_ys = sorted({
                    y for a, b in zip(pl, pl[1:])
                    if a[1] == b[1] and abs(a[0] - b[0]) > 5 * mm
                    for y in (a[1],)
                    if mm < y < size - mm})
                self.assertEqual(len(row_ys), expected_rows)
                pitch_nm = int(spacing_mm * mm)
                for y0, y1 in zip(row_ys, row_ys[1:]):
                    self.assertAlmostEqual(y1 - y0, pitch_nm, delta=1_000)
                for a, b in zip(pl, pl[1:]):
                    self.assertTrue(G.segment_inside(a, b, [rings]))
                dx = pl[0][0] - pl[-1][0]
                dy = pl[0][1] - pl[-1][1]
                self.assertAlmostEqual(
                    dx * dx + dy * dy, 2_500_000 ** 2, delta=2_500_000 ** 2 * 0.001)


    def test_meander_lead_matches_inset_and_follows_spacing(self):
        mm = 1_000_000
        size = 40 * mm
        rings = [[(0, 0), (size, 0), (size, size), (0, size)]]
        edges = G._outline_edges([rings])
        leads = {}
        row_starts = {}
        pls_pts = {}
        for spacing_mm in (2.0, 4.0):
            pls = G.generate_polylines(
                0, 3, size, size, 1,
                fit_bbox_nm=(0, 0, size, size),
                clip_polygons_nm=[rings],
                inset_nm=500_000, pad_spacing_nm=2_500_000,
                pitch_nm=int(spacing_mm * mm))
            self.assertEqual(len(pls), 1)
            pl = pls[0]
            pls_pts[spacing_mm] = pl
            segs = list(zip(pl, pl[1:]))

            def seg_clear(a, b):
                return min(
                    G._dist_to_edges(a[0] + (b[0] - a[0]) * k / 12,
                                     a[1] + (b[1] - a[1]) * k / 12, edges)
                    for k in range(13))

            lead_seg = next(s for s in segs
                            if s[0][0] == s[1][0] and abs(s[1][1] - s[0][1]) > 10 * mm)
            row_segs = [s for s in segs
                        if s[0][1] == s[1][1] and abs(s[1][0] - s[0][0]) > 5 * mm]
            row_clear = min(seg_clear(*s) for s in row_segs)
            # The lead-in line now keeps the same inset clearance as the
            # serpentine rows instead of hugging the outline closer.
            self.assertAlmostEqual(seg_clear(*lead_seg), row_clear,
                                   delta=20_000)
            self.assertGreaterEqual(seg_clear(*lead_seg), 500_000)
            leads[spacing_mm] = seg_clear(*lead_seg)
            row_starts[spacing_mm] = min(
                min(s[0][0], s[1][0]) for s in row_segs
                if s[0][1] > 4 * mm)
        # The lead channel is driven by the line spacing as well:
        # field_start - lead_x equals the centre pitch (gap + width).
        for spacing_mm in (2.0, 4.0):
            lead_x = min(x for x, y in pls_pts[spacing_mm]
                         if any(x2 == x and abs(y2 - y) > 10 * mm
                                for x2, y2 in pls_pts[spacing_mm]))
            self.assertAlmostEqual(
                row_starts[spacing_mm] - lead_x,
                int(spacing_mm * mm), delta=2_000)


    def test_meander_line_gap_is_edge_to_edge(self):
        mm = 1_000_000
        size = 40 * mm
        rings = [[(0, 0), (size, 0), (size, size), (0, size)]]
        for gap_mm, width_mm in ((2.0, 0.5), (1.5, 1.0), (2.5, 1.0)):
            with self.subTest(gap=gap_mm, width=width_mm):
                pls = G.generate_polylines(
                    0, 3, size, size, 1,
                    fit_bbox_nm=(0, 0, size, size),
                    clip_polygons_nm=[rings],
                    inset_nm=500_000, pad_spacing_nm=2_500_000,
                    line_gap_nm=int(gap_mm * mm),
                    track_width_nm=int(width_mm * mm))
                self.assertEqual(len(pls), 1)
                pl = pls[0]
                segs = list(zip(pl, pl[1:]))
                row_ys = sorted({
                    a[1] for a, b in segs
                    if a[1] == b[1] and abs(a[0] - b[0]) > 5 * mm})
                self.assertGreaterEqual(len(row_ys), 4)
                for y0, y1 in zip(row_ys, row_ys[1:]):
                    centre = (y1 - y0) / mm
                    self.assertAlmostEqual(centre, gap_mm + width_mm,
                                           delta=0.02)
                    self.assertAlmostEqual(centre - width_mm, gap_mm,
                                           delta=0.02)
                # The lead channel edge gap also equals the line gap.
                lead_x = min(a[0] for a, b in segs
                             if a[0] == b[0]
                             and abs(a[1] - b[1]) > 10 * mm)
                row_left = min(min(a[0], b[0]) for a, b in segs
                               if a[1] == b[1] and abs(a[0] - b[0]) > 5 * mm)
                lead_edge_gap = (row_left - lead_x) / mm - width_mm
                self.assertAlmostEqual(lead_edge_gap, gap_mm, delta=0.02)
                # Every segment remains clear of the outline and the
                # terminal pad centres keep the requested spacing.
                for a, b in segs:
                    self.assertTrue(G.segment_inside(a, b, [rings]))
                dx = pl[0][0] - pl[-1][0]
                dy = pl[0][1] - pl[-1][1]
                self.assertAlmostEqual(
                    dx * dx + dy * dy, 2_500_000 ** 2,
                    delta=2_500_000 ** 2 * 0.001)



if __name__ == '__main__':
    unittest.main()
