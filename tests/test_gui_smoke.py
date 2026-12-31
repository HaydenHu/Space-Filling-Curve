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


class FakeSession:
    def layer_choices(self):
        return [(3, 'F.Cu'), (31, 'B.Cu'), (37, 'F.SilkS')]

    def draw_curve(self, points, width_mm, kind, layer, group_name='Space-Filling Curve'):
        return {'segments': len(points) - 1, 'group': group_name, 'group_error': None}


class TestGuiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = wx.App(False) if not wx.GetApp() else None

    def test_dialog_construction_and_events(self):
        dlg = SpaceFillingCurveDialog(None, FakeSession())
        try:
            self.assertEqual(dlg.GetTitle(), 'Space-Filling Curve')
            self.assertEqual(dlg.layer_combo.GetCount(), 3)
            self.assertEqual(dlg.layer_combo.GetStringSelection(), 'F.Cu')
            self.assertFalse(dlg.height_spin.IsEnabled())
            self.assertEqual(dlg.corner_spin.GetValue(), 0.0)
            dlg.corner_spin.SetValue(0.5)
            self.assertAlmostEqual(dlg.corner_spin.GetValue(), 0.5)
            self.assertTrue(dlg.shape_bitmap.GetBitmap().IsOk())

            dlg.shape_combo.SetSelection(2)
            dlg.OnShapeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertTrue(dlg.height_spin.IsEnabled())

            dlg.type_combo.SetSelection(1)
            dlg.OnTypeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertTrue(dlg.shape_bitmap.GetBitmap().IsOk())

            dlg.shape_combo.SetSelection(0)
            dlg.OnShapeChanged(wx.CommandEvent(wx.wxEVT_COMBOBOX))
            self.assertFalse(dlg.height_spin.IsEnabled())
        finally:
            dlg.Destroy()


if __name__ == '__main__':
    unittest.main()
