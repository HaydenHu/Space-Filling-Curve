"""KiCad 11 IPC (kipy) adapter for creating space-filling curves on a PCB."""
from __future__ import annotations

import threading
import uuid
from typing import Sequence

from kipy import KiCad
from kipy.board_types import BoardSegment, Group, Track
from kipy.geometry import Vector2
from kipy.proto.board import board_types_pb2
from kipy.proto.common.types import DocumentType, base_types_pb2

NM_PER_MM = 1_000_000.0
BATCH_SIZE = 500
DEFAULT_IDENTIFIER = 'com.github.haydenhu.space-filling-curve'


def _vec_nm(x_nm: int, y_nm: int) -> base_types_pb2.Vector2:
    return Vector2.from_xy(x_nm, y_nm).proto


def _distance_nm(nm: int) -> base_types_pb2.Distance:
    return base_types_pb2.Distance(value_nm=nm)


class KiCad11Session:
    """Thread-safe kipy session bound to the currently open PCB editor."""

    def __init__(self, timeout_ms: int = 15000,
                 identifier: str = DEFAULT_IDENTIFIER):
        self._lock = threading.RLock()
        self.identifier = identifier
        self.kicad = KiCad(timeout_ms=timeout_ms)
        raw_send = self.kicad._client.send

        def _locked_send(command, response_type):
            with self._lock:
                return raw_send(command, response_type)

        self.kicad._client.send = _locked_send
        self.plugin_settings_path = None
        try:
            self.plugin_settings_path = self.kicad.get_plugin_settings_path(identifier)
        except Exception:
            self.plugin_settings_path = None

        docs = self.kicad.get_open_documents(DocumentType.DOCTYPE_PCB)
        if not docs:
            raise RuntimeError('没有打开的 PCB 编辑器文档')
        self.board_doc = docs[0]
        self.board = self.kicad.get_board()
        self.version = str(self.kicad.get_version())

    def call(self, fn, *args, **kwargs):
        with self._lock:
            return fn(*args, **kwargs)

    def layer_choices(self) -> list[tuple[int, str]]:
        """Return available (layer enum, display name) pairs, F.Cu first."""
        layers: list[int] = []
        try:
            layers = list(self.call(self.board.get_enabled_layers))
        except Exception:
            pass
        if not layers:
            layers = [
                board_types_pb2.BoardLayer.Value(name)
                for name in ('BL_F_Cu', 'BL_B_Cu', 'BL_F_SilkS', 'BL_B_SilkS',
                             'BL_Edge_Cuts', 'BL_F_Mask', 'BL_B_Mask')
            ]
        default_order = ('BL_F_Cu', 'BL_B_Cu', 'BL_F_SilkS', 'BL_B_SilkS',
                         'BL_Edge_Cuts')
        ordered = [board_types_pb2.BoardLayer.Value(n) for n in default_order
                   if board_types_pb2.BoardLayer.Value(n) in layers]
        ordered += [layer for layer in layers if layer not in ordered]
        choices = []
        for layer in ordered:
            name = None
            try:
                name = self.call(self.board.get_layer_name, layer)
            except Exception:
                pass
            if not name:
                name = board_types_pb2.BoardLayer.Name(layer)
                if name.startswith('BL_'):
                    name = name[3:]
            choices.append((layer, name))
        return choices

    @staticmethod
    def _make_item(p0: tuple[int, int], p1: tuple[int, int],
                   width_nm: int, layer: int, kind: int):
        item_id = str(uuid.uuid4())
        if kind == 0:  # Track (copper trace)
            proto = board_types_pb2.Track()
            proto.id.value = item_id
            proto.start.CopyFrom(_vec_nm(*p0))
            proto.end.CopyFrom(_vec_nm(*p1))
            proto.width.CopyFrom(_distance_nm(width_nm))
            proto.layer = layer
            return Track(proto=proto)
        # Graphic line (pcbnew.PCB_SHAPE equivalent)
        proto = board_types_pb2.BoardGraphicShape()
        proto.id.value = item_id
        proto.layer = layer
        proto.shape.attributes.stroke.width.CopyFrom(_distance_nm(width_nm))
        proto.shape.segment.start.CopyFrom(_vec_nm(*p0))
        proto.shape.segment.end.CopyFrom(_vec_nm(*p1))
        return BoardSegment(proto=proto)

    def draw_curve(self, points: Sequence[tuple[int, int]],
                   width_mm: float, kind: int, layer: int,
                   group_name: str = 'Space-Filling Curve') -> dict:
        """Create all curve segments in a single undo commit, grouped together.

        kind: 0=Track, 1=Graphic line
        points: nanometre coordinates from space_filling_curve_geom.generate_points
        """
        if len(points) < 2:
            raise ValueError('曲线点数不足，无法生成线段')
        width_nm = max(1, int(round(width_mm * NM_PER_MM)))

        def _do():
            created_ids: list[str] = []
            commit = self.board.begin_commit()
            try:
                for offset in range(0, len(points) - 1, BATCH_SIZE):
                    batch_end = min(offset + BATCH_SIZE, len(points) - 1)
                    items = [
                        self._make_item(points[i], points[i + 1],
                                        width_nm, layer, kind)
                        for i in range(offset, batch_end)
                    ]
                    created = self.board.create_items(items)
                    created_ids.extend(item.id.value for item in created)

                group_error = None
                if created_ids:
                    group_proto = board_types_pb2.Group()
                    group_proto.id.value = str(uuid.uuid4())
                    group_proto.name = group_name
                    for item_id in created_ids:
                        group_proto.items.add().value = item_id
                    try:
                        self.board.create_items([Group(proto=group_proto)])
                    except Exception as exc:
                        # Grouping is cosmetic; never discard the created segments.
                        group_error = str(exc)

                self.board.push_commit(commit, f'{group_name} ({len(created_ids)} segments)')
                return {'segments': len(created_ids),
                        'group': group_name if group_error is None else None,
                        'group_error': group_error}
            except Exception:
                try:
                    self.board.drop_commit(commit)
                except Exception:
                    pass
                raise

        return self.call(_do)
