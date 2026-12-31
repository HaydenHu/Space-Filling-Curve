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

import space_filling_curve_geom as geom
from space_filling_curve_i18n import t as _t

NM_PER_MM = 1_000_000.0
BATCH_SIZE = 500
PLUGIN_VERSION = '1.8.2'
DEFAULT_IDENTIFIER = 'com.github.haydenhu.space-filling-curve'
SELECTION_TYPES = (KiCadObjectType.KOT_PCB_SHAPE, KiCadObjectType.KOT_PCB_ZONE)

SHAPE_SQUARE = 0
SHAPE_CIRCLE = 1
SHAPE_RECTANGLE = 2
SHAPE_POLYGON = 3
SHAPE_NAMES = ('Square', 'Circle', 'Rectangle', 'Polygon')

_ASPECT_TOLERANCE = 0.015   # 1.5 % width/height difference still counts as square
_ROUND_TOLERANCE = 0.04     # sample radius deviation allowed for a circle
_AREA_TOLERANCE = 0.002     # polygon area deficit treated as bbox-filling shape
_POINT_TOL_NM = 2000.0      # endpoint tolerance when chaining outline segments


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


def _close_points(a, b, tol: float = _POINT_TOL_NM) -> bool:
    return abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) <= tol


def _ring_area(ring) -> float:
    """Signed shoelace area of a closed ring (implicit closing edge)."""
    if len(ring) < 3:
        return 0.0
    total = 0.0
    for (x0, y0), (x1, y1) in zip(ring, list(ring[1:]) + [ring[0]]):
        total += x0 * y1 - x1 * y0
    return total * 0.5


def _polygon_area(polygon) -> float:
    """Area of ``[outer_ring, *hole_rings]`` in square nanometres."""
    outer = abs(_ring_area(polygon[0]))
    holes = sum(abs(_ring_area(hole)) for hole in polygon[1:])
    return max(0.0, outer - holes)


def _ring_from_polyline(polyline) -> list[tuple[float, float]]:
    """Convert a PolyLine (points and arc nodes) into a closed point ring."""
    pts: list[tuple[float, float]] = []
    for node in polyline.nodes:
        if node.has_point:
            p = (float(node.point.x), float(node.point.y))
            if not pts or not _close_points(pts[-1], p, 1e-6):
                pts.append(p)
        elif node.has_arc:
            arc = node.arc
            samples = geom.SpaceFillingCurveMethods.sample_arc(
                (arc.start.x, arc.start.y),
                (arc.mid.x, arc.mid.y),
                (arc.end.x, arc.end.y))
            for sample in samples:
                p = (float(sample[0]), float(sample[1]))
                if not pts or not _close_points(pts[-1], p, 1e-6):
                    pts.append(p)
    if len(pts) >= 2 and _close_points(pts[0], pts[-1], 1e-6):
        pts.pop()
    return pts if len(pts) >= 3 else []


def _polygon_geometry(poly):
    """Return (samples, bbox, polygon) for a PolygonWithHoles wrapper.

    ``polygon`` is ``[outer_ring, *hole_rings]`` or None.
    """
    box = poly.bounding_box()
    bbox = (box.pos.x, box.pos.y, box.pos.x + box.size.x, box.pos.y + box.size.y)
    outer = _ring_from_polyline(poly.outline)
    holes: list[list[tuple[float, float]]] = []
    if outer:
        try:
            for hole in poly.holes:
                ring = _ring_from_polyline(hole)
                if ring:
                    holes.append(ring)
        except Exception:
            holes = []
    rings = ([outer] + holes) if outer else []
    samples: list[tuple[float, float]] = []
    for ring in rings:
        samples.extend(ring)
        if len(ring) >= 3:
            # Include edge midpoints so a regular polygon is not mistaken
            # for a circle just because its vertices lie on the rim.
            for a, b in zip(ring, list(ring[1:]) + [ring[0]]):
                samples.append(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
    return samples, bbox, (rings if rings else None)


def _chain_closed_loops(edges: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """Chain connected segment/arc polylines into closed polygon rings."""
    remaining = [list(edge) for edge in edges if len(edge) >= 2]
    loops: list[list[tuple[float, float]]] = []
    while remaining:
        chain = remaining.pop(0)
        extended = True
        while extended:
            extended = False
            for idx, edge in enumerate(remaining):
                if _close_points(chain[-1], edge[0]):
                    chain = chain + edge[1:]
                elif _close_points(chain[-1], edge[-1]):
                    chain = chain + edge[-2::-1]
                elif _close_points(chain[0], edge[-1]):
                    chain = edge[:-1] + chain
                elif _close_points(chain[0], edge[0]):
                    chain = edge[:0:-1] + chain
                else:
                    continue
                remaining.pop(idx)
                extended = True
                break
        if len(chain) >= 4 and _close_points(chain[0], chain[-1]):
            ring = chain[:-1]
            if len(ring) >= 3 and abs(_ring_area(ring)) > 1.0:
                loops.append(ring)
    return loops


def _item_geometry(item, board=None):
    """Return (samples, bbox, is_circle, polygons, edge) for a selected item.

    ``polygons`` is a list of ``[outer_ring, *hole_rings]`` polygons for
    polygon/zone items; ``edge`` is the sampled polyline of a segment/arc
    so connected outline pieces can be chained into closed rings.
    Bounding boxes are computed from the item geometry (not the stroke
    width) so the generated curve fills the outline itself.
    """
    if isinstance(item, BoardRectangle):
        x0, x1 = sorted((item.top_left.x, item.bottom_right.x))
        y0, y1 = sorted((item.top_left.y, item.bottom_right.y))
        samples = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return samples, (x0, y0, x1, y1), False, None, None

    if isinstance(item, BoardCircle):
        c = item.center
        r = int(round((item.radius_point - c).length()))
        bbox = (c.x - r, c.y - r, c.x + r, c.y + r)
        samples = [(c.x + r, c.y), (c.x - r, c.y),
                   (c.x, c.y + r), (c.x, c.y - r)]
        return samples, bbox, True, None, None

    if isinstance(item, BoardSegment):
        s, e = item.start, item.end
        edge = [(float(s.x), float(s.y)), (float(e.x), float(e.y))]
        samples = [(s.x, s.y), (e.x, e.y)]
        bbox = (min(s.x, e.x), min(s.y, e.y), max(s.x, e.x), max(s.y, e.y))
        return samples, bbox, False, None, edge

    if isinstance(item, BoardArc):
        edge = geom.SpaceFillingCurveMethods.sample_arc(
            (item.start.x, item.start.y),
            (item.mid.x, item.mid.y),
            (item.end.x, item.end.y))
        samples = [(item.start.x, item.start.y), (item.mid.x, item.mid.y),
                   (item.end.x, item.end.y)]
        try:
            box = item.bounding_box()
            bbox = (box.pos.x, box.pos.y,
                    box.pos.x + box.size.x, box.pos.y + box.size.y)
        except Exception:
            xs = [p[0] for p in edge]
            ys = [p[1] for p in edge]
            bbox = (min(xs), min(ys), max(xs), max(ys))
        return samples, bbox, False, None, edge

    if isinstance(item, BoardPolygon):
        samples: list[tuple[float, float]] = []
        boxes = []
        polygons = []
        for poly in item.polygons:
            s, b, p = _polygon_geometry(poly)
            samples.extend(s)
            boxes.append(b)
            if p:
                polygons.append(p)
        if not boxes:
            return None
        return samples, _merge_boxes(boxes), False, (polygons or None), None

    if isinstance(item, Zone):
        samples = []
        boxes = []
        polygons = []
        try:
            for poly_proto in item.proto.outline.polygons:
                s, b, p = _polygon_geometry(PolygonWithHoles(proto_ref=poly_proto))
                samples.extend(s)
                boxes.append(b)
                if p:
                    polygons.append(p)
        except Exception:
            boxes = []
        if boxes:
            return samples, _merge_boxes(boxes), False, (polygons or None), None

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
                return [], bbox, False, None, None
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


def _classify_region(samples, bbox, circle_hint: bool = False,
                     polygons=None) -> dict:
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
    if polygons and shape in (SHAPE_SQUARE, SHAPE_RECTANGLE):
        bbox_area = w * h
        area = sum(_polygon_area(p) for p in polygons)
        if bbox_area > 0 and area < bbox_area * (1.0 - _AREA_TOLERANCE):
            shape = SHAPE_POLYGON
            size = int(round(w))
            height = int(round(h))
    region = {
        'shape': shape,
        'size_nm': max(1, size),
        'height_nm': max(1, height),
        'bbox': (int(round(min_x)), int(round(min_y)),
                 int(round(max_x)), int(round(max_y))),
        'label': SHAPE_NAMES[shape],
    }
    if shape == SHAPE_POLYGON and polygons:
        region['polygons'] = polygons
    return region


def region_from_selection(items, board=None) -> dict:
    """Fit a curve contour to the selected items.

    The contour is Square, Circle, Rectangle, or Polygon when the selected
    outline has a non-rectangular / non-circular shape (triangle, L-shape,
    polygon with holes, ...); for Polygon the returned region carries the
    ``polygons`` rings used to clip the generated curve.
    """
    samples: list[tuple[float, float]] = []
    boxes = []
    polygons: list = []
    edges: list = []
    supported = 0
    all_circles = True
    for item in items:
        geo = _item_geometry(item, board)
        if geo is None:
            all_circles = False
            continue
        item_samples, bbox, is_circle, item_polygons, edge = geo
        supported += 1
        samples.extend(item_samples)
        boxes.append(bbox)
        if item_polygons:
            polygons.extend(item_polygons)
        if edge:
            edges.append(edge)
        if not is_circle:
            all_circles = False
    if not boxes:
        raise ValueError(_t('error.no_selection'))
    for loop in _chain_closed_loops(edges):
        polygons.append([loop])
    region = _classify_region(samples, _merge_boxes(boxes),
                              circle_hint=all_circles and supported > 0,
                              polygons=polygons or None)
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

    @staticmethod
    def _normalize_polylines(points) -> list[list[tuple[int, int]]]:
        """Accept either a single point list or a list of polylines."""
        if not points:
            return []
        first = points[0]
        if first and isinstance(first[0], (int, float)):
            return [list(points)]
        return [list(pl) for pl in points if len(pl) >= 2]

    def draw_curve(self, points: Sequence,
                   width_mm: float, kind: int, layer: int,
                   group_name: str = 'Space-Filling Curve') -> dict:
        """Create all curve segments in a single undo commit, grouped together.

        kind: 0=Track, 1=Graphic line
        points: a flat point list or a list of polylines (nanometre
                coordinates from space_filling_curve_geom.generate_polylines)
        """
        polylines = self._normalize_polylines(points)
        pairs = [(pl[i], pl[i + 1])
                 for pl in polylines for i in range(len(pl) - 1)]
        if not pairs:
            raise ValueError(_t('error.too_few_points'))
        width_nm = max(1, int(round(width_mm * NM_PER_MM)))

        def _do():
            created_ids: list[str] = []
            commit = self.board.begin_commit()
            try:
                for offset in range(0, len(pairs), BATCH_SIZE):
                    batch = pairs[offset:offset + BATCH_SIZE]
                    items = [
                        self._make_item(p0, p1, width_nm, layer, kind)
                        for p0, p1 in batch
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
