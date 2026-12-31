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
# Built-in demo outline (L shape, 40 x 40 mm) used for the custom-tab
# preview before a real selection is available.
_DEMO_MM = 1_000_000
_DEMO_POLYGONS = [[[
    (0, 0), (40 * _DEMO_MM, 0), (40 * _DEMO_MM, 15 * _DEMO_MM),
    (15 * _DEMO_MM, 15 * _DEMO_MM), (15 * _DEMO_MM, 40 * _DEMO_MM),
    (0, 40 * _DEMO_MM),
]]]
_PREVIEW_PX = 200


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
        self._custom_preview_key = None
        icon = _find_icon()
        if icon:
            self.SetIcon(wx.Icon(icon, wx.BITMAP_TYPE_PNG))

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        content = wx.BoxSizer(wx.HORIZONTAL)

        self.notebook = wx.Notebook(self)
        self.standard_page = wx.Panel(self.notebook)
        self.custom_page = wx.Panel(self.notebook)
        self.notebook.AddPage(self.standard_page, t('tab.standard'))
        self.notebook.AddPage(self.custom_page, t('tab.custom'))

        def _grid(rows):
            gs = wx.FlexGridSizer(rows=rows, cols=2, hgap=10, vgap=6)
            gs.AddGrowableCol(1)
            for i in range(rows):
                gs.AddGrowableRow(i)
            return gs

        def _add_row(parent, gs, label, ctrl):
            gs.Add(wx.StaticText(parent, label=label), 0,
                   wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, 6)
            gs.Add(ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, 6)

        # ---- Standard curves tab: square / circle / rectangle ----
        std_sizer = wx.BoxSizer(wx.VERTICAL)
        gs_std = _grid(6)

        self.order_spin = wx.SpinCtrl(self.standard_page, value='3',
                                      min=1, max=10)
        _add_row(self.standard_page, gs_std, t('label.order'), self.order_spin)

        self.corner_spin = wx.SpinCtrlDouble(
            self.standard_page, value='', min=0, max=100, initial=0.0,
            inc=0.1)
        self.corner_spin.SetToolTip(t('tooltip.corner'))
        _add_row(self.standard_page, gs_std, t('label.corner'),
                 self.corner_spin)

        self.size_spin = wx.SpinCtrlDouble(
            self.standard_page, value='', min=0, max=1000, initial=100.0,
            inc=1.0)
        _add_row(self.standard_page, gs_std, t('label.size'), self.size_spin)

        self.height_spin = wx.SpinCtrlDouble(
            self.standard_page, value='', min=0, max=1000, initial=100.0,
            inc=1.0)
        self.height_spin.Enable(False)
        _add_row(self.standard_page, gs_std, t('label.height'),
                 self.height_spin)

        self.shape_combo = wx.ComboBox(
            self.standard_page,
            choices=[t('shape.square'), t('shape.circle'),
                     t('shape.rectangle')],
            style=wx.CB_READONLY)
        self.shape_combo.SetSelection(0)
        _add_row(self.standard_page, gs_std, t('label.shape'),
                 self.shape_combo)

        self.type_combo = wx.ComboBox(
            self.standard_page,
            choices=[t('curve.hilbert'), t('curve.moore'),
                     t('curve.peano')],
            style=wx.CB_READONLY)
        self.type_combo.SetSelection(0)
        _add_row(self.standard_page, gs_std, t('label.type'),
                 self.type_combo)

        std_sizer.Add(gs_std, 1, wx.ALL | wx.EXPAND, 5)
        self.standard_page.SetSizer(std_sizer)

        # ---- Custom shape tab: continuous serpentine with row spacing ----
        cus_sizer = wx.BoxSizer(wx.VERTICAL)
        gs_cus = _grid(4)

        self.spacing_spin = wx.SpinCtrlDouble(
            self.custom_page, value='', min=0.1, max=100, initial=2.0,
            inc=0.1)
        self.spacing_spin.SetToolTip(t('tooltip.spacing'))
        _add_row(self.custom_page, gs_cus, t('label.spacing'),
                 self.spacing_spin)

        self.inset_spin = wx.SpinCtrlDouble(
            self.custom_page, value='', min=0, max=100, initial=0.5, inc=0.1)
        self.inset_spin.SetToolTip(t('tooltip.inset'))
        _add_row(self.custom_page, gs_cus, t('label.inset'),
                 self.inset_spin)

        self.pad_spacing_spin = wx.SpinCtrlDouble(
            self.custom_page, value='', min=0, max=200, initial=2.5,
            inc=0.1)
        self.pad_spacing_spin.SetToolTip(t('tooltip.pad_spacing'))
        _add_row(self.custom_page, gs_cus, t('label.pad_spacing'),
                 self.pad_spacing_spin)

        self.custom_corner_spin = wx.SpinCtrlDouble(
            self.custom_page, value='', min=0, max=100, initial=0.0,
            inc=0.1)
        self.custom_corner_spin.SetToolTip(t('tooltip.corner'))
        _add_row(self.custom_page, gs_cus, t('label.corner'),
                 self.custom_corner_spin)

        cus_sizer.Add(gs_cus, 0, wx.ALL | wx.EXPAND, 5)
        self.custom_hint = wx.StaticText(self.custom_page,
                                         label=t('info.custom_hint'))
        cus_sizer.Add(self.custom_hint, 0, wx.ALL | wx.EXPAND, 8)
        cus_sizer.AddStretchSpacer(1)
        self.custom_page.SetSizer(cus_sizer)

        content.Add(self.notebook, 1, wx.ALL | wx.EXPAND, 5)
        self.shape_bitmap = wx.StaticBitmap(
            self, bitmap=self._preview_bitmap(0, 0))
        content.Add(self.shape_bitmap, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        main_sizer.Add(content, 1, wx.ALL | wx.EXPAND, 5)

        # ---- Common output options (compact two-column grid) ----
        common = wx.FlexGridSizer(rows=3, cols=2, hgap=8, vgap=4)
        common.AddGrowableCol(1)

        def _add_common(label, ctrl):
            common.Add(wx.StaticText(self, label=label), 0,
                       wx.ALIGN_CENTER_VERTICAL)
            common.Add(ctrl, 1, wx.EXPAND)

        self.width_spin = wx.SpinCtrlDouble(
            self, value='', min=0, max=100, initial=1.0, inc=0.1)
        _add_common(t('label.width'), self.width_spin)

        self.curve_combo = wx.ComboBox(
            self, choices=[t('kind.track'), t('kind.line')],
            style=wx.CB_READONLY)
        self.curve_combo.SetSelection(0)
        _add_common(t('label.curve'), self.curve_combo)

        self.layer_combo = wx.ComboBox(self, choices=[], style=wx.CB_READONLY)
        for _, name in session.layer_choices():
            self.layer_combo.Append(name)
        if self.layer_combo.GetCount() > 0:
            self.layer_combo.SetSelection(0)
        _add_common(t('label.layer'), self.layer_combo)
        main_sizer.Add(common, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        status_row = wx.BoxSizer(wx.HORIZONTAL)
        self.status_text = wx.StaticText(self, label=t('status.ready'))
        status_row.Add(self.status_text, 1, wx.ALIGN_CENTER_VERTICAL)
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
        self.SetMinSize(wx.Size(400, 520))
        width, height = self.GetSize()
        if width > 500:
            self.SetSize(wx.Size(500, max(height, 520)))
        self.Layout()

        self.order_spin.Bind(wx.EVT_TEXT, self.OnOrderChanged)
        self.width_spin.Bind(wx.EVT_TEXT, self.OnWidthChanged)
        self.size_spin.Bind(wx.EVT_TEXT, self.OnSizeChanged)
        self.height_spin.Bind(wx.EVT_TEXT, self.OnHeightChanged)
        self.spacing_spin.Bind(wx.EVT_TEXT, self.OnCustomChanged)
        self.inset_spin.Bind(wx.EVT_TEXT, self.OnCustomChanged)
        self.pad_spacing_spin.Bind(wx.EVT_TEXT, self.OnCustomChanged)
        self.custom_corner_spin.Bind(wx.EVT_TEXT, self.OnCustomChanged)
        self.shape_combo.Bind(wx.EVT_COMBOBOX, self.OnShapeChanged)
        self.type_combo.Bind(wx.EVT_COMBOBOX, self.OnTypeChanged)
        self.curve_combo.Bind(wx.EVT_COMBOBOX, self.OnCurveChanged)
        self.notebook.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED,
                           self.OnPageChanged)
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
            img = wx.Image(path, wx.BITMAP_TYPE_ANY)
            img = img.Scale(_PREVIEW_PX, _PREVIEW_PX,
                            wx.IMAGE_QUALITY_HIGH)
            return img.ConvertToBitmap()
        return wx.Bitmap(_PREVIEW_PX, _PREVIEW_PX)

    def set_curve_image(self, shape: int, curve_type: int) -> None:
        bmp = self._preview_bitmap(shape, curve_type)
        if hasattr(self, 'shape_bitmap'):
            self.shape_bitmap.SetBitmap(bmp)
            self.Layout()

    def OnOrderChanged(self, event):
        pass  # read at click time

    def OnWidthChanged(self, event):
        if (hasattr(self, 'notebook')
                and self.notebook.GetSelection() == 1):
            self.update_custom_preview()

    def OnSizeChanged(self, event):
        pass

    def OnHeightChanged(self, event):
        pass

    def OnShapeChanged(self, event):
        selection = self.shape_combo.GetSelection()
        self.set_curve_image(selection, self.type_combo.GetSelection())
        self.height_spin.Enable(selection == 2)

    def OnTypeChanged(self, event):
        self.set_curve_image(self.shape_combo.GetSelection(),
                             self.type_combo.GetSelection())

    def OnCurveChanged(self, event):
        pass

    def OnPageChanged(self, event):
        if self.notebook.GetSelection() == 1:
            self.update_custom_preview(force=True)
        else:
            self.set_curve_image(self.shape_combo.GetSelection(),
                                 self.type_combo.GetSelection())
        self.Layout()

    def OnCustomChanged(self, event):
        if self.notebook.GetSelection() == 1:
            self.update_custom_preview()

    def _custom_polygons(self):
        if self._fit_polygons and self._fit_bbox is not None:
            return self._fit_polygons, tuple(self._fit_bbox), False
        xs = [p[0] for rings in _DEMO_POLYGONS for ring in rings for p in ring]
        ys = [p[1] for rings in _DEMO_POLYGONS for ring in rings for p in ring]
        return _DEMO_POLYGONS, (min(xs), min(ys), max(xs), max(ys)), True

    def _render_custom_bitmap(self, polygons, bbox, params) -> wx.Bitmap:
        min_x, min_y, max_x, max_y = bbox
        width = max(1, max_x - min_x)
        height = max(1, max_y - min_y)
        size = _PREVIEW_PX
        bmp = wx.Bitmap(size, size)
        dc = wx.MemoryDC(bmp)
        dc.SetBackground(wx.Brush(wx.Colour(255, 255, 255)))
        dc.Clear()
        pad = 10
        scale = min((size - 2 * pad) / width, (size - 2 * pad) / height)

        def tf(p):
            return (int(round(pad + (p[0] - min_x) * scale)),
                    int(round(size - pad - (p[1] - min_y) * scale)))

        track_w = params.get('track_width_nm', 0) / NM_PER_MM
        pen_w = max(1, int(round(track_w * scale)))
        outline_pen = wx.Pen(wx.Colour(220, 60, 60), 2)
        path_pen = wx.Pen(wx.Colour(30, 70, 200), pen_w)
        for polygon in polygons:
            for ring in polygon:
                if len(ring) < 2:
                    continue
                pts = [tf(p) for p in ring]
                pts.append(pts[0])
                dc.SetPen(outline_pen)
                dc.DrawLines(pts)
        try:
            polylines = geom.SpaceFillingCurveMethods.generate_polylines(
                0, 3, width, height, 1,
                corner_radius_nm=params.get('custom_corner_nm', 0),
                fit_bbox_nm=bbox, clip_polygons_nm=polygons,
                inset_nm=params.get('inset_nm', 0),
                pad_spacing_nm=params.get('pad_spacing_nm', 0),
                line_gap_nm=params.get('spacing_nm', 0),
                track_width_nm=params.get('track_width_nm', 0))
        except Exception:
            polylines = []
        dc.SetPen(path_pen)
        for pl in polylines:
            if len(pl) >= 2:
                dc.DrawLines([tf(p) for p in pl])
            if pl:
                for pt, colour in ((pl[0], wx.Colour(0, 160, 0)),
                                   (pl[-1], wx.Colour(210, 130, 0))):
                    x, y = tf(pt)
                    dc.SetBrush(wx.Brush(colour))
                    dc.SetPen(wx.Pen(colour, 1))
                    dc.DrawCircle(x, y, max(3, (pen_w + 1) // 2 + 1))
                dc.SetPen(path_pen)
        dc.SelectObject(wx.NullBitmap)
        return bmp

    def _current_custom_params(self) -> dict:
        return dict(
            custom_corner_nm=max(
                0, int(round(
                    self.custom_corner_spin.GetValue() * NM_PER_MM))),
            spacing_nm=max(
                0, int(round(self.spacing_spin.GetValue() * NM_PER_MM))),
            inset_nm=max(
                0, int(round(self.inset_spin.GetValue() * NM_PER_MM))),
            pad_spacing_nm=max(
                0, int(round(
                    self.pad_spacing_spin.GetValue() * NM_PER_MM))),
            track_width_nm=max(
                0, int(round(self.width_spin.GetValue() * NM_PER_MM))),
        )

    def update_custom_preview(self, force: bool = False) -> None:
        if not hasattr(self, 'shape_bitmap'):
            return
        polygons, bbox, is_demo = self._custom_polygons()
        params = self._current_custom_params()
        key = (id(polygons), bbox, tuple(sorted(params.items())))
        if not force and key == self._custom_preview_key:
            return
        self._custom_preview_key = key
        try:
            bmp = self._render_custom_bitmap(polygons, bbox, params)
            self.shape_bitmap.SetBitmap(bmp)
            self.Layout()
        except Exception:
            self.set_curve_image(3, 0)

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
        if shape == 3:
            return (self.notebook.GetSelection() == 1
                    and self._fit_polygons is not None)
        if self.notebook.GetSelection() != 0:
            return False
        if self.shape_combo.GetSelection() != shape:
            return False
        return (abs(self.size_spin.GetValue() - size_mm) < 1e-6
                and abs(self.height_spin.GetValue() - height_mm) < 1e-6)

    def _apply_region(self, region: dict) -> None:
        shape = region['shape']
        min_x, min_y, max_x, max_y = region['bbox']
        width_mm = (max_x - min_x) / NM_PER_MM
        height_mm = (max_y - min_y) / NM_PER_MM
        self._fit_bbox = tuple(region['bbox'])
        if shape == 3:
            self._fit_polygons = region.get('polygons')
            self._fit_state = (3, None, None)
            self.notebook.SetSelection(1)
            self._custom_preview_key = None
            self.update_custom_preview(force=True)
        else:
            if shape == 2:
                size_mm, height_value = width_mm, height_mm
            else:
                size_mm = height_value = (width_mm + height_mm) / 2.0
            self.shape_combo.SetSelection(shape)
            self.size_spin.SetValue(min(size_mm, self.size_spin.GetMax()))
            self.height_spin.SetValue(
                min(height_value, self.height_spin.GetMax()))
            self.height_spin.Enable(shape == 2)
            self.notebook.SetSelection(0)
            self.set_curve_image(shape, self.type_combo.GetSelection())
            self._fit_polygons = None
            self._fit_state = (shape, self.size_spin.GetValue(),
                               self.height_spin.GetValue())
        self.Layout()

    @staticmethod
    def _region_points(region: dict, params: dict) -> list:
        shape = region['shape']
        if shape == 3:
            corner = params.get('custom_corner_nm',
                                params.get('corner_radius_nm', 0))
            return geom.SpaceFillingCurveMethods.generate_polylines(
                0, 3, region['size_nm'], region['height_nm'], 1,
                corner_radius_nm=corner,
                fit_bbox_nm=region.get('bbox'),
                clip_polygons_nm=region.get('polygons'),
                inset_nm=params.get('inset_nm', 0),
                pad_spacing_nm=params.get('pad_spacing_nm', 0),
                line_gap_nm=params.get('spacing_nm', 0),
                track_width_nm=params.get('track_width_nm', 0))
        return geom.SpaceFillingCurveMethods.generate_polylines(
            params.get('curve_type', 0), shape, region['size_nm'],
            region['height_nm'], params.get('order', 3),
            corner_radius_nm=params.get('corner_radius_nm', 0),
            fit_bbox_nm=region.get('bbox'))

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
            custom_corner_nm=max(
                0, int(round(
                    self.custom_corner_spin.GetValue() * NM_PER_MM))),
            spacing_nm=max(
                0, int(round(self.spacing_spin.GetValue() * NM_PER_MM))),
            inset_nm=max(
                0, int(round(self.inset_spin.GetValue() * NM_PER_MM))),
            pad_spacing_nm=max(
                0, int(round(
                    self.pad_spacing_spin.GetValue() * NM_PER_MM))),
            track_width_nm=max(
                0, int(round(width_mm * NM_PER_MM))),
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
        layer = layers[layer_index][0]
        kind = self.curve_combo.GetSelection()

        if self.notebook.GetSelection() == 1:
            spacing_mm = self.spacing_spin.GetValue()
            inset_mm = self.inset_spin.GetValue()
            pad_spacing_mm = self.pad_spacing_spin.GetValue()
            corner_mm = self.custom_corner_spin.GetValue()
            if spacing_mm <= 0:
                wx.MessageBox(t('warn.spacing'),
                              t('app.title'), wx.OK | wx.ICON_WARNING)
                return
            if pad_spacing_mm < 0:
                wx.MessageBox(t('warn.pad_spacing'),
                              t('app.title'), wx.OK | wx.ICON_WARNING)
                return
            if not (self._fit_matches()
                    and self._fit_polygons is not None
                    and self._fit_bbox is not None):
                wx.MessageBox(t('warn.polygon'),
                              t('app.title'), wx.OK | wx.ICON_WARNING)
                return
            min_x, min_y, max_x, max_y = self._fit_bbox
            size_x = max_x - min_x
            size_y = max_y - min_y
            if inset_mm * 2 >= min(size_x, size_y) / NM_PER_MM:
                wx.MessageBox(t('warn.inset_too_large'),
                              t('app.title'), wx.OK | wx.ICON_WARNING)
                return
            region = {
                'shape': 3,
                'size_nm': int(round(size_x)),
                'height_nm': int(round(size_y)),
                'bbox': tuple(self._fit_bbox),
                'polygons': self._fit_polygons,
            }
            params = dict(
                curve_type=0,
                order=1,
                custom_corner_nm=max(
                    0, int(round(corner_mm * NM_PER_MM))),
                spacing_nm=max(0, int(round(spacing_mm * NM_PER_MM))),
                inset_nm=max(0, int(round(inset_mm * NM_PER_MM))),
                pad_spacing_nm=max(
                    0, int(round(pad_spacing_mm * NM_PER_MM))),
                track_width_nm=max(
                    0, int(round(width_mm * NM_PER_MM))),
                width_mm=width_mm,
                kind=kind,
                layer=layer,
                region=region,
            )
        else:
            order = self.order_spin.GetValue()
            corner_mm = self.corner_spin.GetValue()
            size_mm = self.size_spin.GetValue()
            height_mm = self.height_spin.GetValue()
            if size_mm <= 0 or height_mm <= 0:
                wx.MessageBox(t('warn.size_width'),
                              t('app.title'), wx.OK | wx.ICON_WARNING)
                return
            shape = self.shape_combo.GetSelection()
            fit = self._fit_matches()
            fit_bbox = self._fit_bbox if fit else None
            if not fit:
                self._fit_bbox = None
                self._fit_state = None
                self._fit_polygons = None
            region = {
                'shape': shape,
                'size_nm': int(round(size_mm * NM_PER_MM)),
                'height_nm': int(round(height_mm * NM_PER_MM)),
                'bbox': tuple(fit_bbox) if fit_bbox is not None else None,
            }
            params = dict(
                curve_type=self.type_combo.GetSelection(),
                order=order,
                corner_radius_nm=max(0, int(round(corner_mm * NM_PER_MM))),
                width_mm=width_mm,
                kind=kind,
                layer=layer,
                region=region,
            )
        self._set_busy(True)
        self.status_text.SetLabel(t('status.generating'))
        worker = threading.Thread(target=self._run, args=(params,), daemon=True)
        worker.start()

    def _run(self, params: dict) -> None:
        try:
            points = self._region_points(params['region'], params)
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
