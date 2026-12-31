"""KiCad 11 IPC (kipy) adapter for creating space-filling curves on a PCB."""
from __future__ import annotations

import math
import threading
import uuid
from typing import Sequence

from kipy import KiCad
from kipy.board_types import (BoardArc, BoardCircle, BoardPolygon,
                              BoardRectangle, BoardSegment, Group, Track, Zone)
from kipy.geometry import PolygonWithHoles, Vector2
from kipy.proto.board import board_types_pb2
from kipy.proto.common.types import (DocumentType, KiCadObjectType,
                                     base_types_pb2)

from space_filling_curve_i18n import t as _t

NM_PER_MM = 1_000_000.0
BATCH_SIZE = 500
PLUGIN_VERSION = '1.3.0'
DEFAULT_IDENTIFIER = 'com.github.haydenhu.space-filling-curve'
SELECTION_TYPES = (KiCadObjectType.KOT_PCB_SHAPE, KiCadObjectType.KOT_PCB_ZONE)

SHAPE_SQUARE = 0
SHAPE_CIRCLE = 1
SHAPE_RECTANGLE = 2
SHAPE_NAMES = ('Square', 'Circle', 'Rectangle')

_ASPECT_TOLERANCE = 0.015   # 1.5 % width/height difference still counts as square
_ROUND_TOLERANCE = 0.04     # sample radius deviation allowed for a circle


def _vec_nm(x_nm: int, y_nm: int) -> base_types_pb2.Vector2:
    return Vector2.from_xy(x_nm, y_nm).proto


def _distance_nm(nm: int) -> base_types_pb2.Distance:
    return base_types_pb2.Distance(value_nm=nm)


# ----------------------------------------------------------------------
# Selection -> curve region fitting (pure geometry helpers)
# ----------------------------------------------------------------------
def _merge_boxes(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _polygon_geometry(poly) -> tuple[list[tuple[float, float]], tuple[int, int, int, int]]:
    """Return sample points and bounding box of a PolygonWithHoles wrapper."""
    box = poly.bounding_box()
    bbox = (box.pos.x, box.pos.y, box.pos.x + box.size.x, box.pos.y + box.size.y)
    samples: list[tuple[float, float]] = []
    rings = [poly.outline]
    try:
        rings.extend(poly.holes)
    except Exception:
        pass
    for ring in rings:
        ring_pts: list[tuple[float, float]] = []
        for node in ring.nodes:
            if node.has_point:
                ring_pts.append((node.point.x, node.point.y))
            elif node.has_arc:
                arc = node.arc
                samples.extend([(arc.start.x, arc.start.y),
                                (arc.mid.x, arc.mid.y),
                                (arc.end.x, arc.end.y)])
        samples.extend(ring_pts)
        if len(ring_pts) >= 3:
            # Include edge midpoints so a regular polygon is not mistaken
            # for a circle just because its vertices lie on the rim.
            for a, b in zip(ring_pts, ring_pts[1:] + ring_pts[:1]):
                samples.append(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
    return samples, bbox


def _item_geometry(item, board=None):
    """Return (samples, bbox, is_circle) for a selected item, or None.

    Bounding boxes are computed from the item geometry (not the stroke
    width) so the generated curve fills the outline itself.
    """
    if isinstance(item, BoardRectangle):
        x0, x1 = sorted((item.top_left.x, item.bottom_right.x))
        y0, y1 = sorted((item.top_left.y, item.bottom_right.y))
        samples = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return samples, (x0, y0, x1, y1), False

    if isinstance(item, BoardCircle):
        c = item.center
        r = int(round((item.radius_point - c).length()))
        bbox = (c.x - r, c.y - r, c.x + r, c.y + r)
        samples = [(c.x + r, c.y), (c.x - r, c.y),
                   (c.x, c.y + r), (c.x, c.y - r)]
        return samples, bbox, True

    if isinstance(item, BoardSegment):
        s, e = item.start, item.end
        samples = [(s.x, s.y), (e.x, e.y)]
        bbox = (min(s.x, e.x), min(s.y, e.y), max(s.x, e.x), max(s.y, e.y))
        return samples, bbox, False

    if isinstance(item, BoardArc):
        samples = [(item.start.x, item.start.y), (item.mid.x, item.mid.y),
                   (item.end.x, item.end.y)]
        try:
            box = item.bounding_box()
            bbox = (box.pos.x, box.pos.y,
                    box.pos.x + box.size.x, box.pos.y + box.size.y)
        except Exception:
            xs = [p[0] for p in samples]
            ys = [p[1] for p in samples]
            bbox = (min(xs), min(ys), max(xs), max(ys))
        return samples, bbox, False

    if isinstance(item, BoardPolygon):
        samples: list[tuple[float, float]] = []
        boxes = []
        for poly in item.polygons:
            s, b = _polygon_geometry(poly)
            samples.extend(s)
            boxes.append(b)
        if not boxes:
            return None
        return samples, _merge_boxes(boxes), False

    if isinstance(item, Zone):
        samples = []
        boxes = []
        try:
            for poly_proto in item.proto.outline.polygons:
                s, b = _polygon_geometry(PolygonWithHoles(proto_ref=poly_proto))
                samples.extend(s)
                boxes.append(b)
        except Exception:
            boxes = []
        if boxes:
            return samples, _merge_boxes(boxes), False

    # Fallback for other graphic shapes (e.g. beziers): KiCad's own bbox.
    if board is not None:
        try:
            box = board.get_item_bounding_box(item)
        except Exception:
            box = None
        if box is not None:
            bbox = (box.pos.x, box.pos.y,
                    box.pos.x + box.size.x, box.pos.y + box.size.y)
            if bbox[2] > bbox[0] and bbox[3] > bbox[1]:
                return [], bbox, False
    return None


def _is_round_outline(samples, min_x, min_y, max_x, max_y) -> bool:
    if len(samples) < 6:
        return False
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    r = max(max_x - min_x, max_y - min_y) / 2.0
    if r <= 0:
        return False
    return all(abs(math.hypot(x - cx, y - cy) - r) <= r * _ROUND_TOLERANCE
               for x, y in samples)


def _classify_region(samples, bbox, circle_hint: bool = False) -> dict:
    min_x, min_y, max_x, max_y = bbox
    w = max_x - min_x
    h = max_y - min_y
    if w <= 0 or h <= 0:
        raise ValueError(_t('error.invalid_size'))
    max_dim = max(w, h)
    if abs(w - h) <= max_dim * _ASPECT_TOLERANCE:
        if circle_hint or _is_round_outline(samples, min_x, min_y, max_x, max_y):
            shape = SHAPE_CIRCLE
        else:
            shape = SHAPE_SQUARE
        size = int(round((w + h) / 2.0))
        height = size
    else:
        shape = SHAPE_RECTANGLE
        size = int(round(w))
        height = int(round(h))
    return {
        'shape': shape,
        'size_nm': max(1, size),
        'height_nm': max(1, height),
        'bbox': (int(round(min_x)), int(round(min_y)),
                 int(round(max_x)), int(round(max_y))),
        'label': SHAPE_NAMES[shape],
    }


def region_from_selection(items, board=None) -> dict:
    """Fit a curve contour (Square / Circle / Rectangle) to selected items."""
    samples: list[tuple[float, float]] = []
    boxes = []
    supported = 0
    all_circles = True
    for item in items:
        geo = _item_geometry(item, board)
        if geo is None:
            all_circles = False
            continue
        item_samples, bbox, is_circle = geo
        supported += 1
        samples.extend(item_samples)
        boxes.append(bbox)
        if not is_circle:
            all_circles = False
    if not boxes:
        raise ValueError(_t('error.no_selection'))
    region = _classify_region(samples, _merge_boxes(boxes),
                              circle_hint=all_circles and supported > 0)
    region['items'] = supported
    return region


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

    def selected_region(self) -> dict:
        """Fit a curve contour to the currently selected board outline/shape."""
        def _do():
            selected = self.board.get_selection(SELECTION_TYPES)
            return region_from_selection(selected, self.board)

        return self.call(_do)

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
            raise ValueError(_t('error.too_few_points'))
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
