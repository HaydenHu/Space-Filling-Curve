"""Unit tests for pure curve geometry (no KiCad dependency)."""
from __future__ import annotations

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


if __name__ == '__main__':
    unittest.main()
