"""wxPython dialog for the KiCad 11 IPC Space-Filling Curve plugin."""
from __future__ import annotations

import os
import threading
import traceback

import wx

import space_filling_curve_geom as geom
from space_filling_curve_i18n import t
from space_filling_curve_ipc import NM_PER_MM, PLUGIN_VERSION

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(HERE, 'images')
SHAPE_KEYS = ('shape.square', 'shape.circle', 'shape.rectangle',
              'shape.polygon')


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
        super().__init__(parent, title=f"{t('app.title')} v{PLUGIN_VERSION}",
                         style=wx.CAPTION | wx.CLOSE_BOX | wx.DEFAULT_DIALOG_STYLE
                               | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX)
        self.session = session
        self._busy = False
        self._fit_bbox = None
        self._fit_state = None
        self._fit_polygons = None
        icon = _find_icon()
        if icon:
            self.SetIcon(wx.Icon(icon, wx.BITMAP_TYPE_PNG))

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        content = wx.BoxSizer(wx.HORIZONTAL)

        gs = wx.FlexGridSizer(rows=11, cols=2, hgap=10, vgap=6)
        gs.AddGrowableCol(1)
        for i in range(11):
            gs.AddGrowableRow(i)

        def _add_row(label, ctrl):
            gs.Add(wx.StaticText(self, label=label), 0,
                   wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, 6)
            gs.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, 6)

        self.order_spin = wx.SpinCtrl(self, value='3', min=1, max=10)
        _add_row(t('label.order'), self.order_spin)

        self.width_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=100, initial=1.0, inc=0.1)
        _add_row(t('label.width'), self.width_spin)

        self.corner_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=100, initial=0.0, inc=0.1)
        self.corner_spin.SetToolTip(t('tooltip.corner'))
        _add_row(t('label.corner'), self.corner_spin)

        self.inset_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=100, initial=0.5, inc=0.1)
        self.inset_spin.SetToolTip(t('tooltip.inset'))
        self.inset_spin.Enable(False)
        _add_row(t('label.inset'), self.inset_spin)

        self.pad_spacing_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=200, initial=2.5, inc=0.1)
        self.pad_spacing_spin.SetToolTip(t('tooltip.pad_spacing'))
        self.pad_spacing_spin.Enable(False)
        _add_row(t('label.pad_spacing'), self.pad_spacing_spin)

        self.size_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=1000, initial=100.0, inc=1.0)
        _add_row(t('label.size'), self.size_spin)

        self.height_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=1000, initial=100.0, inc=1.0)
        self.height_spin.Enable(False)
        _add_row(t('label.height'), self.height_spin)

        self.shape_combo = wx.ComboBox(
            self, choices=[t('shape.square'), t('shape.circle'),
                           t('shape.rectangle'), t('shape.polygon')],
            style=wx.CB_READONLY)
        self.shape_combo.SetSelection(0)
        _add_row(t('label.shape'), self.shape_combo)

        self.type_combo = wx.ComboBox(
            self, choices=[t('curve.hilbert'), t('curve.moore'),
                           t('curve.peano')],
            style=wx.CB_READONLY)
        self.type_combo.SetSelection(0)
        _add_row(t('label.type'), self.type_combo)

        self.curve_combo = wx.ComboBox(
            self, choices=[t('kind.track'), t('kind.line')],
            style=wx.CB_READONLY)
        self.curve_combo.SetSelection(0)
        _add_row(t('label.curve'), self.curve_combo)

        self.layer_combo = wx.ComboBox(self, choices=[], style=wx.CB_READONLY)
        for _, name in session.layer_choices():
            self.layer_combo.Append(name)
        if self.layer_combo.GetCount() > 0:
            self.layer_combo.SetSelection(0)
        _add_row(t('label.layer'), self.layer_combo)

        content.Add(gs, 1, wx.ALL | wx.EXPAND, 5)
        self.shape_bitmap = wx.StaticBitmap(self, bitmap=self._preview_bitmap(0, 0))
        content.Add(self.shape_bitmap, 1, wx.ALL | wx.EXPAND, 5)
        main_sizer.Add(content, 1, wx.ALL | wx.EXPAND, 5)

        status_row = wx.BoxSizer(wx.HORIZONTAL)
        self.status_text = wx.StaticText(self, label=t('status.ready'))
        self.version_text = wx.StaticText(self, label=f'v{PLUGIN_VERSION}')
        status_row.Add(self.status_text, 1, wx.ALIGN_CENTER_VERTICAL)
        status_row.Add(self.version_text, 0,
                       wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 12)
        main_sizer.Add(status_row, 0,
                       wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.auto_button = wx.Button(self, label=t('button.from_selection'))
        self.auto_button.SetToolTip(t('tooltip.auto'))
        main_sizer.Add(self.auto_button, 0,
                       wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        button_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.cancel_button = wx.Button(self, wx.ID_CANCEL, t('button.cancel'))
        self.ok_button = wx.Button(self, wx.ID_OK, t('button.ok'))
        button_sizer.Add(self.cancel_button, 1, wx.ALL | wx.EXPAND, 5)
        button_sizer.Add(self.ok_button, 1, wx.ALL | wx.EXPAND, 5)
        main_sizer.Add(button_sizer, 0, wx.ALL | wx.EXPAND, 5)

        self.SetSizer(main_sizer)
        self.Fit()
        self.SetMinSize(wx.Size(460, 600))
        self.Layout()

        self.order_spin.Bind(wx.EVT_TEXT, self.OnOrderChanged)
        self.width_spin.Bind(wx.EVT_TEXT, self.OnWidthChanged)
        self.size_spin.Bind(wx.EVT_TEXT, self.OnSizeChanged)
        self.height_spin.Bind(wx.EVT_TEXT, self.OnHeightChanged)
        self.shape_combo.Bind(wx.EVT_COMBOBOX, self.OnShapeChanged)
        self.type_combo.Bind(wx.EVT_COMBOBOX, self.OnTypeChanged)
        self.curve_combo.Bind(wx.EVT_COMBOBOX, self.OnCurveChanged)
        self.ok_button.Bind(wx.EVT_BUTTON, self.OnOK)
        self.auto_button.Bind(wx.EVT_BUTTON, self.OnAutoSelection)
        self.cancel_button.Bind(wx.EVT_BUTTON, self.OnCancel)

    @staticmethod
    def _preview_bitmap(shape: int, curve_type: int) -> wx.Bitmap:
        if shape in (2, 3):  # Rectangle / Polygon use the square preview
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
        selection = self.shape_combo.GetSelection()
        self.set_curve_image(selection, self.type_combo.GetSelection())
        self.height_spin.Enable(selection in (2, 3))
        self.inset_spin.Enable(selection == 3)
        self.pad_spacing_spin.Enable(selection == 3)
        # Custom (Polygon) outlines use the continuous meander generator,
        # so the Hilbert / Moore / Peano choice does not apply there.
        self.type_combo.Enable(selection != 3)

    def OnTypeChanged(self, event):
        self.set_curve_image(self.shape_combo.GetSelection(),
                             self.type_combo.GetSelection())

    def OnCurveChanged(self, event):
        pass

    def OnCancel(self, event):
        self.EndModal(wx.ID_CANCEL)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.ok_button.Enable(not busy)
        self.auto_button.Enable(not busy)

    def _fit_matches(self) -> bool:
        if self._fit_bbox is None or self._fit_state is None:
            return False
        shape, size_mm, height_mm = self._fit_state
        if self.shape_combo.GetSelection() != shape:
            return False
        if shape == 3 and self._fit_polygons is None:
            return False
        return (abs(self.size_spin.GetValue() - size_mm) < 1e-6
                and abs(self.height_spin.GetValue() - height_mm) < 1e-6)

    def _apply_region(self, region: dict) -> None:
        shape = region['shape']
        min_x, min_y, max_x, max_y = region['bbox']
        width_mm = (max_x - min_x) / NM_PER_MM
        height_mm = (max_y - min_y) / NM_PER_MM
        if shape in (2, 3):
            size_mm, height_value = width_mm, height_mm
        else:
            size_mm = height_value = (width_mm + height_mm) / 2.0
        self.shape_combo.SetSelection(shape)
        self.size_spin.SetValue(min(size_mm, self.size_spin.GetMax()))
        self.height_spin.SetValue(min(height_value, self.height_spin.GetMax()))
        self.height_spin.Enable(shape in (2, 3))
        self.inset_spin.Enable(shape == 3)
        self.pad_spacing_spin.Enable(shape == 3)
        self.type_combo.Enable(shape != 3)
        self.set_curve_image(shape, self.type_combo.GetSelection())
        self._fit_bbox = tuple(region['bbox'])
        self._fit_polygons = region.get('polygons') if shape == 3 else None
        self._fit_state = (shape, self.size_spin.GetValue(),
                           self.height_spin.GetValue())
        self.Layout()

    @staticmethod
    def _region_points(region: dict, params: dict) -> list:
        return geom.SpaceFillingCurveMethods.generate_polylines(
            params['curve_type'], region['shape'], region['size_nm'],
            region['height_nm'], params['order'],
            corner_radius_nm=params['corner_radius_nm'],
            fit_bbox_nm=region['bbox'],
            clip_polygons_nm=region.get('polygons'),
            inset_nm=params.get('inset_nm', 0),
            pad_spacing_nm=params.get('pad_spacing_nm', 0))

    def OnAutoSelection(self, event):
        if self._busy:
            return
        width_mm = self.width_spin.GetValue()
        if width_mm <= 0:
            wx.MessageBox(t('warn.width'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        layer_index = self.layer_combo.GetSelection()
        layers = self.session.layer_choices()
        if layer_index < 0 or layer_index >= len(layers):
            wx.MessageBox(t('warn.layer'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        params = dict(
            curve_type=self.type_combo.GetSelection(),
            width_mm=width_mm,
            order=self.order_spin.GetValue(),
            corner_radius_nm=max(
                0, int(round(self.corner_spin.GetValue() * NM_PER_MM))),
            inset_nm=max(0, int(round(
                self.inset_spin.GetValue() * NM_PER_MM))),
            pad_spacing_nm=max(0, int(round(
                self.pad_spacing_spin.GetValue() * NM_PER_MM))),
            kind=self.curve_combo.GetSelection(),
            layer=layers[layer_index][0],
        )
        self._set_busy(True)
        self.status_text.SetLabel(t('status.reading_selection'))
        worker = threading.Thread(target=self._run_auto, args=(params,),
                                  daemon=True)
        worker.start()

    def _run_auto(self, params: dict) -> None:
        try:
            region = self.session.selected_region()
            points = self._region_points(region, params)
            result = self.session.draw_curve(
                points, params['width_mm'], params['kind'], params['layer'])
            wx.CallAfter(self._auto_done, region, result, None)
        except ValueError as exc:
            wx.CallAfter(self._auto_done, None, None, str(exc))
        except Exception:
            wx.CallAfter(self._auto_done, None, None, traceback.format_exc())

    def _auto_done(self, region, result, error) -> None:
        self._set_busy(False)
        if error:
            self.status_text.SetLabel(t('status.selection_failed'))
            is_traceback = '\n' in error
            wx.MessageBox(error, t('app.title'),
                          wx.OK | (wx.ICON_ERROR if is_traceback
                                   else wx.ICON_WARNING))
            return
        self._apply_region(region)
        shape_name = t(SHAPE_KEYS[region['shape']])
        msg = t('status.created_in', segments=result['segments'],
                shape=shape_name)
        if result.get('group_error'):
            msg += '\n' + t('status.group_skipped', error=result['group_error'])
        self.status_text.SetLabel(msg)

    def OnOK(self, event):
        if self._busy:
            return
        order = self.order_spin.GetValue()
        width_mm = self.width_spin.GetValue()
        corner_mm = self.corner_spin.GetValue()
        size_mm = self.size_spin.GetValue()
        height_mm = self.height_spin.GetValue()
        inset_mm = self.inset_spin.GetValue()
        pad_spacing_mm = self.pad_spacing_spin.GetValue()
        if size_mm <= 0 or width_mm <= 0:
            wx.MessageBox(t('warn.size_width'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        shape = self.shape_combo.GetSelection()
        if pad_spacing_mm < 0:
            wx.MessageBox(t('warn.pad_spacing'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        if shape == 3 and inset_mm * 2 >= min(
                size_mm, height_mm if height_mm > 0 else size_mm):
            wx.MessageBox(t('warn.inset_too_large'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        if shape == 3 and not (self._fit_matches()
                               and self._fit_polygons is not None):
            wx.MessageBox(t('warn.polygon'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        layer_index = self.layer_combo.GetSelection()
        layers = self.session.layer_choices()
        if layer_index < 0 or layer_index >= len(layers):
            wx.MessageBox(t('warn.layer'),
                          t('app.title'), wx.OK | wx.ICON_WARNING)
            return
        layer = layers[layer_index][0]
        fit = self._fit_matches()
        fit_bbox = self._fit_bbox if fit else None
        clip_polygons = self._fit_polygons if (fit and shape == 3) else None
        if not fit:
            self._fit_bbox = None
            self._fit_state = None
            self._fit_polygons = None
        params = dict(
            curve_type=self.type_combo.GetSelection(),
            shape=shape,
            width_mm=width_mm,
            size_nm=int(round(size_mm * NM_PER_MM)),
            height_nm=int(round(height_mm * NM_PER_MM)),
            order=order,
            corner_radius_nm=max(0, int(round(corner_mm * NM_PER_MM))),
            inset_nm=max(0, int(round(inset_mm * NM_PER_MM))),
            pad_spacing_nm=max(0, int(round(pad_spacing_mm * NM_PER_MM))),
            kind=self.curve_combo.GetSelection(),
            layer=layer,
            fit_bbox_nm=fit_bbox,
            clip_polygons_nm=clip_polygons,
        )
        self._set_busy(True)
        self.status_text.SetLabel(t('status.generating'))
        worker = threading.Thread(target=self._run, args=(params,), daemon=True)
        worker.start()

    def _run(self, params: dict) -> None:
        try:
            points = geom.SpaceFillingCurveMethods.generate_polylines(
                params['curve_type'], params['shape'],
                params['size_nm'], params['height_nm'], params['order'],
                corner_radius_nm=params['corner_radius_nm'],
                fit_bbox_nm=params.get('fit_bbox_nm'),
                clip_polygons_nm=params.get('clip_polygons_nm'),
                inset_nm=params.get('inset_nm', 0),
                pad_spacing_nm=params.get('pad_spacing_nm', 0))
            result = self.session.draw_curve(
                points, params['width_mm'], params['kind'], params['layer'])
            wx.CallAfter(self._done, result, None)
        except Exception:
            wx.CallAfter(self._done, None, traceback.format_exc())

    def _done(self, result, error) -> None:
        self._set_busy(False)
        if error:
            self.status_text.SetLabel(t('status.failed'))
            wx.MessageBox(error, t('app.title'), wx.OK | wx.ICON_ERROR)
            return
        msg = t('status.created', segments=result['segments'])
        if result.get('group_error'):
            msg += '\n' + t('status.group_skipped', error=result['group_error'])
        self.status_text.SetLabel(msg)
