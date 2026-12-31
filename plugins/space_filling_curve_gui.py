"""wxPython dialog for the KiCad 11 IPC Space-Filling Curve plugin."""
from __future__ import annotations

import os
import threading
import traceback

import wx

import space_filling_curve_geom as geom
from space_filling_curve_ipc import NM_PER_MM

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(HERE, 'images')


def _find_icon() -> str | None:
    for rel in (os.path.join('icons', 'icon_light_48.png'),
                os.path.join('icons', 'icon_dark_48.png'),
                os.path.join('images', 'curve.png'),
                'icon.png'):
        path = os.path.join(HERE, rel)
        if os.path.isfile(path):
            return path
    return None


class SpaceFillingCurveDialog(wx.Dialog):
    def __init__(self, parent, session):
        super().__init__(parent, title='Space-Filling Curve',
                         style=wx.CAPTION | wx.CLOSE_BOX | wx.DEFAULT_DIALOG_STYLE
                               | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
        self.session = session
        self._busy = False
        icon = _find_icon()
        if icon:
            self.SetIcon(wx.Icon(icon, wx.BITMAP_TYPE_PNG))

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        content = wx.BoxSizer(wx.HORIZONTAL)

        gs = wx.FlexGridSizer(rows=9, cols=2, hgap=10, vgap=6)
        gs.AddGrowableCol(1)
        for i in range(9):
            gs.AddGrowableRow(i)

        def _add_row(label, ctrl):
            gs.Add(wx.StaticText(self, label=label), 0,
                   wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, 6)
            gs.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, 6)

        self.order_spin = wx.SpinCtrl(self, value='3', min=1, max=10)
        _add_row('Order:', self.order_spin)

        self.width_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=100, initial=1.0, inc=0.1)
        _add_row('Width (mm):', self.width_spin)

        self.corner_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=100, initial=0.0, inc=0.1)
        self.corner_spin.SetToolTip(
            'Fillet radius for every turn of the curve (0 = sharp corners).')
        _add_row('Corner radius (mm):', self.corner_spin)

        self.size_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=1000, initial=100.0, inc=1.0)
        _add_row('Size (mm):', self.size_spin)

        self.height_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=1000, initial=100.0, inc=1.0)
        self.height_spin.Enable(False)
        _add_row('Height (mm):', self.height_spin)

        self.shape_combo = wx.ComboBox(
            self, choices=['Square', 'Circle', 'Rectangle'], style=wx.CB_READONLY)
        self.shape_combo.SetSelection(0)
        _add_row('Shape:', self.shape_combo)

        self.type_combo = wx.ComboBox(
            self, choices=['Hilbert', 'Moore', 'Peano'], style=wx.CB_READONLY)
        self.type_combo.SetSelection(0)
        _add_row('Type:', self.type_combo)

        self.curve_combo = wx.ComboBox(
            self, choices=['Track', 'Line'], style=wx.CB_READONLY)
        self.curve_combo.SetSelection(0)
        _add_row('Curve:', self.curve_combo)

        self.layer_combo = wx.ComboBox(self, choices=[], style=wx.CB_READONLY)
        for _, name in session.layer_choices():
            self.layer_combo.Append(name)
        if self.layer_combo.GetCount() > 0:
            self.layer_combo.SetSelection(0)
        _add_row('Layer:', self.layer_combo)

        content.Add(gs, 1, wx.ALL | wx.EXPAND, 5)
        self.shape_bitmap = wx.StaticBitmap(self, bitmap=self._preview_bitmap(0, 0))
        content.Add(self.shape_bitmap, 1, wx.ALL | wx.EXPAND, 5)
        main_sizer.Add(content, 1, wx.ALL | wx.EXPAND, 5)

        self.status_text = wx.StaticText(self, label='Ready')
        main_sizer.Add(self.status_text, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        button_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.cancel_button = wx.Button(self, wx.ID_CANCEL, 'Cancel')
        self.ok_button = wx.Button(self, wx.ID_OK, 'OK')
        button_sizer.Add(self.cancel_button, 1, wx.ALL | wx.EXPAND, 5)
        button_sizer.Add(self.ok_button, 1, wx.ALL | wx.EXPAND, 5)
        main_sizer.Add(button_sizer, 0, wx.ALL | wx.EXPAND, 5)

        self.SetSizer(main_sizer)
        self.Fit()
        self.SetMinSize(wx.Size(460, 500))
        self.Layout()

        self.order_spin.Bind(wx.EVT_TEXT, self.OnOrderChanged)
        self.width_spin.Bind(wx.EVT_TEXT, self.OnWidthChanged)
        self.size_spin.Bind(wx.EVT_TEXT, self.OnSizeChanged)
        self.height_spin.Bind(wx.EVT_TEXT, self.OnHeightChanged)
        self.shape_combo.Bind(wx.EVT_COMBOBOX, self.OnShapeChanged)
        self.type_combo.Bind(wx.EVT_COMBOBOX, self.OnTypeChanged)
        self.curve_combo.Bind(wx.EVT_COMBOBOX, self.OnCurveChanged)
        self.ok_button.Bind(wx.EVT_BUTTON, self.OnOK)
        self.cancel_button.Bind(wx.EVT_BUTTON, self.OnCancel)

    @staticmethod
    def _preview_bitmap(shape: int, curve_type: int) -> wx.Bitmap:
        if shape == 2:  # Rectangle uses the square preview
            shape = 0
        path = os.path.join(IMAGES_DIR, f'curve_{shape}_{curve_type}.png')
        if not os.path.isfile(path):
            path = os.path.join(IMAGES_DIR, 'curve_0_0.png')
        if os.path.isfile(path):
            return wx.Image(path, wx.BITMAP_TYPE_ANY).ConvertToBitmap()
        return wx.Bitmap(200, 200)

    def set_curve_image(self, shape: int, curve_type: int) -> None:
        bmp = self._preview_bitmap(shape, curve_type)
        if hasattr(self, 'shape_bitmap'):
            self.shape_bitmap.SetBitmap(bmp)
            self.Layout()

    def OnOrderChanged(self, event):
        pass  # read at click time

    def OnWidthChanged(self, event):
        pass

    def OnSizeChanged(self, event):
        pass

    def OnHeightChanged(self, event):
        pass

    def OnShapeChanged(self, event):
        self.set_curve_image(self.shape_combo.GetSelection(),
                             self.type_combo.GetSelection())
        self.height_spin.Enable(self.shape_combo.GetSelection() == 2)

    def OnTypeChanged(self, event):
        self.set_curve_image(self.shape_combo.GetSelection(),
                             self.type_combo.GetSelection())

    def OnCurveChanged(self, event):
        pass

    def OnCancel(self, event):
        self.EndModal(wx.ID_CANCEL)

    def OnOK(self, event):
        if self._busy:
            return
        order = self.order_spin.GetValue()
        width_mm = self.width_spin.GetValue()
        corner_mm = self.corner_spin.GetValue()
        size_mm = self.size_spin.GetValue()
        height_mm = self.height_spin.GetValue()
        if size_mm <= 0 or width_mm <= 0:
            wx.MessageBox('Size and Width must be greater than 0.',
                          'Space-Filling Curve', wx.OK | wx.ICON_WARNING)
            return
        layer_index = self.layer_combo.GetSelection()
        layers = self.session.layer_choices()
        if layer_index < 0 or layer_index >= len(layers):
            wx.MessageBox('Please select a PCB layer.',
                          'Space-Filling Curve', wx.OK | wx.ICON_WARNING)
            return
        layer = layers[layer_index][0]
        params = dict(
            curve_type=self.type_combo.GetSelection(),
            shape=self.shape_combo.GetSelection(),
            width_mm=width_mm,
            size_nm=int(round(size_mm * NM_PER_MM)),
            height_nm=int(round(height_mm * NM_PER_MM)),
            order=order,
            corner_radius_nm=max(0, int(round(corner_mm * NM_PER_MM))),
            kind=self.curve_combo.GetSelection(),
            layer=layer,
        )
        self._busy = True
        self.ok_button.Enable(False)
        self.status_text.SetLabel('Generating curve...')
        worker = threading.Thread(target=self._run, args=(params,), daemon=True)
        worker.start()

    def _run(self, params: dict) -> None:
        try:
            points = geom.SpaceFillingCurveMethods.generate_points(
                params['curve_type'], params['shape'],
                params['size_nm'], params['height_nm'], params['order'],
                corner_radius_nm=params['corner_radius_nm'])
            result = self.session.draw_curve(
                points, params['width_mm'], params['kind'], params['layer'])
            wx.CallAfter(self._done, result, None)
        except Exception:
            wx.CallAfter(self._done, None, traceback.format_exc())

    def _done(self, result, error) -> None:
        self._busy = False
        self.ok_button.Enable(True)
        if error:
            self.status_text.SetLabel('Failed')
            wx.MessageBox(error, 'Space-Filling Curve', wx.OK | wx.ICON_ERROR)
            return
        msg = f"Created {result['segments']} segments on the PCB."
        if result.get('group_error'):
            msg += f"\n(Grouping skipped: {result['group_error']})"
        self.status_text.SetLabel(msg)
