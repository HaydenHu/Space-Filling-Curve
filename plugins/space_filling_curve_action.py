"""KiCad 11 IPC action plugin entry point: Space-Filling Curve."""
from __future__ import annotations

import importlib
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

TITLE = 'Space-Filling Curve'


def _ensure_kipy_path() -> None:
    """Make KiCad 11's bundled kipy importable from any Python environment."""
    try:
        import kipy  # noqa: F401
        return
    except ImportError:
        pass
    base = getattr(sys, 'base_prefix', None) or sys.prefix
    ver = 'python%d.%d' % (sys.version_info.major, sys.version_info.minor)
    candidates = [
        base,
        os.path.join(base, 'Lib', 'site-packages'),
        os.path.join(base, 'lib', ver, 'site-packages'),
        os.path.join(base, 'lib', ver, 'dist-packages'),
        os.path.join(base, 'lib', 'site-packages'),
    ]
    parent = os.path.dirname(base)
    if parent and parent != base:
        candidates += [
            os.path.join(parent, 'bin'),
            os.path.join(parent, 'bin', 'Lib', 'site-packages'),
        ]
    for d in candidates:
        if d and d not in sys.path and os.path.isdir(os.path.join(d, 'kipy')):
            sys.path.insert(0, d)
            return


def _kipy_available() -> bool:
    try:
        import kipy  # noqa: F401
        return True
    except ImportError:
        return False


from kipy_bootstrap import ensure as _ensure_kipy11

_PLUGIN_MODULES = ('space_filling_curve_i18n', 'space_filling_curve_geom',
                   'space_filling_curve_ipc', 'space_filling_curve_gui')


def _reload_plugin_modules() -> None:
    """KiCad caches imported modules; hot-reload lowest-level first."""
    for name in _PLUGIN_MODULES:
        if name in sys.modules:
            try:
                importlib.reload(sys.modules[name])
            except Exception:
                pass


def _missing_dependencies() -> list[str]:
    checks = (('wx', 'wxPython'), ('google.protobuf', 'protobuf'),
              ('pynng', 'pynng'), ('zstandard', 'zstandard'))
    missing = []
    for module, package in checks:
        try:
            __import__(module)
        except ImportError:
            missing.append(package)
    return missing


def _dependency_help(missing: list[str]) -> str:
    pip = os.path.join(sys.prefix, 'Scripts', 'python.exe')
    if not os.path.isfile(pip):
        pip = 'python'
    return (
        '缺少运行依赖：' + '、'.join(missing) + '\n\n'
        'KiCad 首次启动插件时会自动安装依赖，网络异常时请手动安装一次：\n\n'
        f'  "{pip}" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt\n\n'
        'requirements.txt 位于本插件目录；装好后重新打开插件即可。'
    )


def _show_message(msg: str, style: int) -> None:
    try:
        import wx
        if not wx.GetApp():
            wx.App(False)
        wx.MessageBox(msg, TITLE, style)
    except Exception:
        print(msg, file=sys.stderr)


def main() -> int:
    _ensure_kipy_path()
    if not _kipy_available():
        msg = (
            '找不到 KiCad 自带的 kipy 模块。\n\n'
            '本插件依赖 KiCad 11 自带的 kipy（请勿用 PyPI 的 kicad-python 替代）。\n'
            '请确认正在运行 KiCad 11，且安装目录下 bin\\kipy 存在，然后完全退出 KiCad 重启。\n\n'
            f'当前 Python：{sys.executable}\n'
            f'KiCad 目录：{getattr(sys, "base_prefix", sys.prefix)}'
        )
        print(msg, file=sys.stderr)
        _show_message(msg, 0x00000010)  # wx.OK
        return 1

    _reload_plugin_modules()
    missing = _missing_dependencies()
    if missing:
        msg = _dependency_help(missing)
        print(msg, file=sys.stderr)
        style = 0x00000010  # wx.OK
        if 'wx' not in missing:
            import wx
            style = wx.OK | wx.ICON_ERROR
        _show_message(msg, style)
        return 1

    try:
        import wx
        kipy_msg = _ensure_kipy11()
        if kipy_msg:
            _show_message(kipy_msg, wx.OK | wx.ICON_WARNING)
            return 1

        import space_filling_curve_ipc as sfc_ipc
        from space_filling_curve_gui import SpaceFillingCurveDialog
        try:
            session = sfc_ipc.KiCad11Session()
        except Exception as exc:
            msg = ('无法连接 KiCad 11 IPC API。\n\n请确认：\n'
                   '  1. 已打开 PCB 编辑器；\n'
                   '  2. 偏好设置 → 插件 → 已勾选“启用 KiCad API”；\n'
                   '  3. 只运行一个 KiCad 实例，且已完全重启使设置生效。\n\n'
                   f'详细错误: {exc}')
            print(msg, file=sys.stderr)
            _show_message(msg, wx.OK | wx.ICON_ERROR)
            return 1

        app = wx.App(False) if not wx.GetApp() else None
        dialog = SpaceFillingCurveDialog(None, session)
        dialog.Show()
        if app is not None:
            app.MainLoop()
        return 0
    except Exception:
        err = '插件启动失败:\n\n' + traceback.format_exc()
        print(err, file=sys.stderr)
        _show_message(err, 0x00000010 | 0x00000020)  # wx.OK | wx.ICON_ERROR
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
