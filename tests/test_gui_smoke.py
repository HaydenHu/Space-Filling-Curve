"""wxPython dialog smoke test (no KiCad instance required)."""
from __future__ import annotations

import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'plugins'))

import wx
from space_filling_curve_gui import SpaceFillingCurveDialog
from space_filling_curve_i18n import set_language
from space_filling_curve_ipc import PLUGIN_VERSION


def _is_flat_polyline(points) -> bool:
    return bool(points) and isinstance(points[0][0], (int, float))


def _flatten(points) -> list:
    if _is_flat_polyline(points):
        return list(points)
    return [p for pl in points for p in pl]


def _dist_to_triangle_edge(x, y) -> float:
    # Distance to the nearest edge of the triangle (0,0)-(40,0)-(0,40).
    d = min(y, x, (40_000_000 - x - y) / (2 ** 0.5))
    return d


def _segment_count(points) -> int:
    if _is_flat_polyline(points):
        return len(points) - 1
    return sum(max(0, len(pl) - 1) for pl in points)


class FakeSession:
    def layer_choices(self):
        return [(3, 'F.Cu'), (31, 'B.Cu'), (37, 'F.SilkS')]

    def draw_curve(self, points, width_mm, kind, layer, group_name='Space-Filling Curve'):
        return {'segments': _segment_count(points), 'group': group_name,
                'group_error': None}


class AutoFakeSession(FakeSession):
    def __init__(self):
        self.drawn = None

    def selected_region(self):
        return {
            'shape': 2,
            'size_nm': 40_000_000,
            'height_nm': 20_000_000,
            'bbox': (10_000_000, 5_000_000, 50_000_000, 25_000_000),
            'label': 'Rectangle',
        }

    def draw_curve(self, points, width_mm, kind, layer, group_name='Space-Filling Curve'):
        self.drawn = (points, width_mm, kind, layer)
        return {'segments': _segment_count(points), 'group': group_name,
                'group_error': None}


class TestGuiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = wx.App(False) if not wx.GetApp() else None

    def setUp(self):
        set_language('en')

    def tearDown(self):
        set_language('en')

    def test_dialog_construction_and_events(self):
        dlg = SpaceFillingCurveDialog(None, FakeSession())
        try:
            self.assertEqual(dlg.GetTitle(), f'Space-Filling Curve v{PLUGIN_VERSION}')
            self.assertEqual(dlg.version_text.GetLabel(), f'v{PLUGIN_VERSION}')
            self.assertEqual(dlg.layer_combo.GetCount(), 3)
            self.assertEqual(dlg.layer_combo.GetStringSelection(), 'F.Cu')
            self.assertFalse(dlg.height_spin.IsEnabled())
            self.assertFalse(dlg.inset_spin.IsEnabled())
            self.assertFalse(dlg.pad_spacing_spin.IsEnabled())
            self.assertAlmostEqual(dlg.inset_spin.GetValue(), 0.5)
            self.assertAlmostEqual(dlg.pad_spacing_spin.GetValue(), 2.5)
            self.assertEqual(dlg.corner_spin.GetValue(), 0.0)
            dlg.corner_spin.SetValue(0.5)
            self.assertAlmostEqual(dlg.corner_spin.GetValue(), 0.5)
            self.assertTrue(dlg.shape_bitmap.GetBitmap().IsOk())
            self.assertTrue(dlg.auto_button.IsEnabled())
            self.assertIn('Selection', dlg.auto_button.GetLabel())
            self.assertEqual(dlg.shape_combo.GetCount(), 4)
            self.assertEqual(dlg.shape_combo.GetString(3), 'Polygon')

            dlg.shape_combo.SetSelection(2)
            dlg.OnShapeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertTrue(dlg.height_spin.IsEnabled())

            dlg.shape_combo.SetSelection(3)
            dlg.OnShapeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertTrue(dlg.height_spin.IsEnabled())
            self.assertTrue(dlg.inset_spin.IsEnabled())
            self.assertTrue(dlg.pad_spacing_spin.IsEnabled())
            self.assertTrue(dlg.shape_bitmap.GetBitmap().IsOk())

            dlg.type_combo.SetSelection(1)
            dlg.OnTypeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertTrue(dlg.shape_bitmap.GetBitmap().IsOk())

            dlg.shape_combo.SetSelection(0)
            dlg.OnShapeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertFalse(dlg.height_spin.IsEnabled())
            self.assertFalse(dlg.inset_spin.IsEnabled())
            self.assertFalse(dlg.pad_spacing_spin.IsEnabled())
        finally:
            dlg.Destroy()

    def test_apply_selection_region(self):
        dlg = SpaceFillingCurveDialog(None, FakeSession())
        try:
            region = {
                'shape': 2,
                'size_nm': 40_000_000,
                'height_nm': 20_000_000,
                'bbox': (10_000_000, 5_000_000, 50_000_000, 25_000_000),
                'label': 'Rectangle',
            }
            dlg._apply_region(region)
            self.assertEqual(dlg.shape_combo.GetSelection(), 2)
            self.assertAlmostEqual(dlg.size_spin.GetValue(), 40.0, places=3)
            self.assertAlmostEqual(dlg.height_spin.GetValue(), 20.0, places=3)
            self.assertTrue(dlg.height_spin.IsEnabled())
            self.assertEqual(dlg._fit_bbox, region['bbox'])
            self.assertTrue(dlg._fit_matches())

            points = _flatten(dlg._region_points(region, {
                'curve_type': 0, 'order': 3, 'corner_radius_nm': 0}))
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            self.assertEqual((min(xs), min(ys), max(xs), max(ys)), region['bbox'])

            # Editing size manually drops the fitted region on OK.
            dlg.size_spin.SetValue(60.0)
            self.assertFalse(dlg._fit_matches())
        finally:
            dlg.Destroy()

    def test_apply_polygon_region_keeps_curve_inside(self):
        dlg = SpaceFillingCurveDialog(None, FakeSession())
        try:
            polygon = [[(0.0, 0.0), (40_000_000.0, 0.0),
                        (0.0, 40_000_000.0)]]
            region = {
                'shape': 3,
                'size_nm': 40_000_000,
                'height_nm': 40_000_000,
                'bbox': (0, 0, 40_000_000, 40_000_000),
                'label': 'Polygon',
                'polygons': [polygon],
            }
            dlg._apply_region(region)
            self.assertEqual(dlg.shape_combo.GetSelection(), 3)
            self.assertTrue(dlg.height_spin.IsEnabled())
            self.assertEqual(dlg.shape_combo.GetStringSelection(), 'Polygon')
            self.assertAlmostEqual(dlg.size_spin.GetValue(), 40.0, places=3)
            self.assertAlmostEqual(dlg.height_spin.GetValue(), 40.0, places=3)
            self.assertEqual(dlg._fit_polygons, [polygon])
            self.assertTrue(dlg._fit_matches())

            polylines = dlg._region_points(region, {
                'curve_type': 0, 'order': 4, 'corner_radius_nm': 0})
            self.assertEqual(len(polylines), 1)
            self.assertFalse(dlg.type_combo.IsEnabled())
            self.assertTrue(dlg.inset_spin.IsEnabled())
            self.assertTrue(dlg.pad_spacing_spin.IsEnabled())
            for x, y in polylines[0]:
                self.assertLessEqual(x + y, 40_000_000 + 2)

            polylines = dlg._region_points(region, {
                'curve_type': 0, 'order': 3, 'corner_radius_nm': 0,
                'inset_nm': 500_000, 'pad_spacing_nm': 2_500_000})
            self.assertEqual(len(polylines), 1)
            pl = polylines[0]
            import math
            self.assertAlmostEqual(
                math.dist(pl[0], pl[-1]), 2_500_000, delta=10_000)
            for x, y in pl:
                self.assertGreaterEqual(
                    _dist_to_triangle_edge(x, y), 499_000)
                self.assertLessEqual(x + y, 40_000_000)

            dlg.size_spin.SetValue(30.0)
            self.assertFalse(dlg._fit_matches())
        finally:
            dlg.Destroy()

    def test_chinese_language_dialog(self):
        set_language('zh')
        dlg = SpaceFillingCurveDialog(None, FakeSession())
        try:
            self.assertEqual(dlg.GetTitle(), f'空间填充曲线 v{PLUGIN_VERSION}')
            self.assertEqual(dlg.auto_button.GetLabel(), '从选区生成')
            self.assertEqual(dlg.shape_combo.GetString(0), '方形')
            self.assertEqual(dlg.shape_combo.GetString(1), '圆形')
            self.assertEqual(dlg.shape_combo.GetString(2), '矩形')
            self.assertEqual(dlg.shape_combo.GetString(3), '多边形')
            self.assertEqual(dlg.curve_combo.GetString(0), '走线')
            self.assertEqual(dlg.status_text.GetLabel(), '就绪')
        finally:
            dlg.Destroy()

    def test_auto_flow_generates_inside_selection(self):
        session = AutoFakeSession()
        dlg = SpaceFillingCurveDialog(None, session)
        try:
            captured = []
            original = wx.CallAfter
            wx.CallAfter = lambda fn, *a, **k: captured.append((fn, a, k))
            try:
                params = {'curve_type': 0, 'width_mm': 0.5, 'order': 3,
                          'corner_radius_nm': 0, 'kind': 0, 'layer': 3}
                dlg._run_auto(params)
            finally:
                wx.CallAfter = original
            self.assertEqual(len(captured), 1)
            fn, args, kwargs = captured[0]
            fn(*args, **kwargs)

            points, width_mm, kind, layer = session.drawn
            flat = _flatten(points)
            xs = [p[0] for p in flat]
            ys = [p[1] for p in flat]
            self.assertEqual((min(xs), min(ys), max(xs), max(ys)),
                             (10_000_000, 5_000_000, 50_000_000, 25_000_000))
            self.assertEqual(dlg.shape_combo.GetSelection(), 2)
            self.assertAlmostEqual(dlg.size_spin.GetValue(), 40.0, places=3)
            self.assertAlmostEqual(dlg.height_spin.GetValue(), 20.0, places=3)
            self.assertIn(str(_segment_count(points)),
                          dlg.status_text.GetLabel())
            self.assertTrue(dlg.auto_button.IsEnabled())
        finally:
            dlg.Destroy()


if __name__ == '__main__':
    unittest.main()
