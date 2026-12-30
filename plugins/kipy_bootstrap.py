"""Detect whether KiCad's bundled kipy is shadowed by the broken PyPI wheel."""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def ensure() -> str | None:
    vendor = os.path.join(HERE, 'kipy_vendor')
    if os.path.isdir(os.path.join(vendor, 'kipy')) and vendor not in sys.path:
        sys.path.insert(0, vendor)
    broken = False
    ct = sys.modules.get('kipy.common_types')
    if ct is not None and not hasattr(ct, 'PageSettings'):
        broken = True
    pb = sys.modules.get('kipy.proto.common.types.base_types_pb2')
    if pb is not None and not hasattr(pb, 'PageSettings'):
        broken = True
    if broken:
        return ('检测到已加载存在缺陷的 kicad-python 0.9.3（缺少 PageSettings）。'
                '请完全退出 KiCad 11 后重新启动，并确保 requirements.txt 中未声明 kicad-python。')
    return None
