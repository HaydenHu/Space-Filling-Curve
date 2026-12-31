"""Minimal i18n helper for the Space-Filling Curve plugin.

The active language follows the system language automatically (Simplified
Chinese when the system is Chinese, English otherwise).  Tests or callers
may override it with :func:`set_language`.
"""
from __future__ import annotations

import locale
import os

DEFAULT_LANGUAGE = 'en'
LANGUAGES = ('en', 'zh')

_STRINGS: dict[str, dict[str, str]] = {
    'en': {
        'app.title': 'Space-Filling Curve',
        'label.order': 'Order:',
        'label.width': 'Width (mm):',
        'label.corner': 'Corner radius (mm):',
        'label.spacing': 'Line gap (edge, mm):',
        'label.inset': 'Inset (mm):',
        'label.pad_spacing': 'Pad spacing (mm):',
        'label.size': 'Size (mm):',
        'label.height': 'Height (mm):',
        'label.shape': 'Shape:',
        'label.type': 'Type:',
        'label.curve': 'Curve:',
        'label.layer': 'Layer:',
        'tooltip.corner': 'Fillet radius for every turn of the curve (0 = sharp corners).',
        'tooltip.spacing': ('Edge-to-edge distance between adjacent traces of the '
                            'custom shape (mm); centre pitch = gap + line width.'),
        'tooltip.inset': ('Clearance between the serpentine path and the outline / '
                          'cutouts (0 = none).'),
        'tooltip.pad_spacing': ('Distance between the start and end pads of the '
                                'serpentine path (0 = no paired terminals).'),
        'tab.standard': 'Standard Curve',
        'tab.custom': 'Custom Shape',
        'info.custom_hint': ('Select a board outline / polygon /\n'
                             'zone on the PCB, then click\n'
                             '"From Selection" below to generate\n'
                             'the serpentine path inside it.'),
        'tooltip.auto': ('Generate a curve fitted to the selected board outline or '
                         'shape on the PCB (Edge.Cuts lines, rectangle, circle, '
                         'polygon or zone).'),
        'button.from_selection': 'From Selection',
        'button.ok': 'OK',
        'button.cancel': 'Cancel',
        'shape.square': 'Square',
        'shape.circle': 'Circle',
        'shape.rectangle': 'Rectangle',
        'shape.polygon': 'Polygon',
        'curve.hilbert': 'Hilbert',
        'curve.moore': 'Moore',
        'curve.peano': 'Peano',
        'kind.track': 'Track',
        'kind.line': 'Line',
        'status.ready': 'Ready',
        'status.generating': 'Generating curve...',
        'status.reading_selection': 'Reading selection...',
        'status.failed': 'Failed',
        'status.selection_failed': 'Selection failed',
        'status.created': 'Created {segments} segments on the PCB.',
        'status.created_in': 'Created {segments} segments inside the selected {shape}.',
        'status.group_skipped': '(Grouping skipped: {error})',
        'warn.size_width': 'Size and Width must be greater than 0.',
        'warn.width': 'Width must be greater than 0.',
        'warn.layer': 'Please select a PCB layer.',
        'warn.spacing': 'Row spacing must be greater than 0.',
        'warn.inset_too_large': 'Inset must be smaller than half of the shape size.',
        'warn.pad_spacing': 'Pad spacing cannot be negative.',
        'warn.polygon': ('Polygon shape requires a selected polygon. Select the '
                         'polygon and click From Selection, or choose Square/'
                         'Circle/Rectangle.'),
        'error.no_selection': ('No board outline or shape is selected. Select the '
                               'board outline (Edge.Cuts) or a graphic shape/zone '
                               'on the PCB, then click From Selection.'),
        'error.invalid_size': 'The selected object has an invalid size and cannot be filled with a curve.',
        'error.too_few_points': 'Not enough curve points to create any segments.',
    },
    'zh': {
        'app.title': '空间填充曲线',
        'label.order': '阶数：',
        'label.width': '线宽 (mm)：',
        'label.corner': '圆角半径 (mm)：',
        'label.spacing': '线间距（临边 mm）：',
        'label.inset': '内缩距离 (mm)：',
        'label.pad_spacing': '端子间距 (mm)：',
        'label.size': '尺寸 (mm)：',
        'label.height': '高度 (mm)：',
        'label.shape': '外形：',
        'label.type': '曲线类型：',
        'label.curve': '输出：',
        'label.layer': '图层：',
        'tooltip.corner': '每个转角的圆角半径（0 表示直角）。',
        'tooltip.spacing': '自定义形状中相邻两条走线铜边到铜边的距离（线中心距 = 该间距 + 线宽）。',
        'tooltip.inset': '蛇形走线与轮廓／开孔之间的内缩距离（0 表示不内缩）。',
        'tooltip.pad_spacing': '蛇形走线起点与终点焊盘的间距（0 表示不强制成对端子）。',
        'tab.standard': '标准曲线',
        'tab.custom': '自定义形状',
        'info.custom_hint': ('请先在 PCB 中选中板框／\n'
                             '多边形／铺铜区，再点击下方\n'
                             '“从选区生成”，即可在其中\n'
                             '生成蛇形加热走线。'),
        'tooltip.auto': ('根据 PCB 中选中的板框或形状自动拟合生成曲线'
                         '（板框线、矩形、圆、多边形或铺铜区）。'),
        'button.from_selection': '从选区生成',
        'button.ok': '确定',
        'button.cancel': '取消',
        'shape.square': '方形',
        'shape.circle': '圆形',
        'shape.rectangle': '矩形',
        'shape.polygon': '多边形',
        'curve.hilbert': 'Hilbert',
        'curve.moore': 'Moore',
        'curve.peano': 'Peano',
        'kind.track': '走线',
        'kind.line': '图形线',
        'status.ready': '就绪',
        'status.generating': '正在生成曲线...',
        'status.reading_selection': '正在读取选区...',
        'status.failed': '生成失败',
        'status.selection_failed': '读取选区失败',
        'status.created': '已在 PCB 上创建 {segments} 段。',
        'status.created_in': '已在选中的{shape}内创建 {segments} 段。',
        'status.group_skipped': '（跳过分组：{error}）',
        'warn.size_width': '尺寸和线宽必须大于 0。',
        'warn.width': '线宽必须大于 0。',
        'warn.layer': '请选择一个 PCB 图层。',
        'warn.spacing': '走线间距必须大于 0。',
        'warn.inset_too_large': '内缩距离必须小于外形尺寸的一半。',
        'warn.pad_spacing': '端子间距不能为负数。',
        'warn.polygon': ('多边形外形需要先选中多边形。请选中多边形后点击“从选区生成”，'
                         '或改选方形／圆形／矩形。'),
        'error.no_selection': ('没有选中的板框或形状。请先在 PCB 编辑器中选中板框线'
                               '（Edge.Cuts）或一个图形（矩形、圆、多边形、线条）／'
                               '铺铜区域，再点击“从选区生成”。'),
        'error.invalid_size': '选中对象的尺寸无效，无法生成曲线。',
        'error.too_few_points': '曲线点数不足，无法生成线段。',
    },
}

_state = {'lang': DEFAULT_LANGUAGE, 'detected': False}


def _normalize(lang: str | None) -> str:
    lang = (lang or '').lower().replace('-', '_')
    if lang.startswith('zh'):
        return 'zh'
    if lang in LANGUAGES:
        return lang
    return DEFAULT_LANGUAGE


def detect_language() -> str:
    """Return 'zh' or 'en' based on the operating system language."""
    try:
        import wx
        wx_lang = wx.Locale.GetSystemLanguage()
        zh_ids = {
            getattr(wx, name) for name in (
                'LANGUAGE_CHINESE', 'LANGUAGE_CHINESE_SIMPLIFIED',
                'LANGUAGE_CHINESE_TRADITIONAL', 'LANGUAGE_CHINESE_HONGKONG',
                'LANGUAGE_CHINESE_MACAU', 'LANGUAGE_CHINESE_SINGAPORE',
                'LANGUAGE_CHINESE_TAIWAN') if hasattr(wx, name)
        }
        if wx_lang in zh_ids:
            return 'zh'
        if wx_lang != getattr(wx, 'LANGUAGE_UNKNOWN', None):
            return 'en'
    except Exception:
        pass
    env = ' '.join(filter(None, (
        os.environ.get('LC_ALL'), os.environ.get('LC_MESSAGES'),
        os.environ.get('LANG'), os.environ.get('LANGUAGE')))).lower()
    if env.startswith('zh') or 'zh_' in env:
        return 'zh'
    try:
        loc = locale.getlocale()[0] or ''
        if loc.lower().startswith('zh'):
            return 'zh'
    except Exception:
        pass
    return DEFAULT_LANGUAGE


def get_language() -> str:
    if not _state['detected']:
        set_language(detect_language())
    return _state['lang']


def set_language(lang: str | None) -> str:
    _state['lang'] = _normalize(lang)
    _state['detected'] = True
    return _state['lang']


def t(key: str, **kwargs) -> str:
    lang = _state['lang'] if _state['detected'] else get_language()
    text = _STRINGS.get(lang, {}).get(key)
    if text is None:
        text = _STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
