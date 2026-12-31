"""Pure geometry for Hilbert, Moore and Peano space-filling curves.

No KiCad / pcbnew dependency: all coordinates are in nanometres (integers),
so this module can be unit-tested headlessly and reused by the IPC layer.
"""
from __future__ import annotations

import bisect
import heapq
import math
from typing import Iterable, Sequence

Point = tuple[int, int]

SHAPE_SQUARE = 0
SHAPE_CIRCLE = 1
SHAPE_RECTANGLE = 2
SHAPE_POLYGON = 3


class SpaceFillingCurveMethods:
    """Curve generators and outer-contour mappings (square / circle / rectangle)."""

    # ------------------------------------------------------------------
    # Hilbert (recursive quadrant subdivision)
    # ------------------------------------------------------------------
    @staticmethod
    def hilbert_curve(x, y, xi, xj, yi, yj, n) -> list[tuple[float, float]]:
        if n <= 0:
            return [(x + (xi + yi) // 2, y + (xj + yj) // 2)]
        points = []
        points.extend(SpaceFillingCurveMethods.hilbert_curve(
            x, y, yi // 2, yj // 2, xi // 2, xj // 2, n - 1))
        points.extend(SpaceFillingCurveMethods.hilbert_curve(
            x + xi // 2, y + xj // 2, xi // 2, xj // 2, yi // 2, yj // 2, n - 1))
        points.extend(SpaceFillingCurveMethods.hilbert_curve(
            x + xi // 2 + yi // 2, y + xj // 2 + yj // 2,
            xi // 2, xj // 2, yi // 2, yj // 2, n - 1))
        points.extend(SpaceFillingCurveMethods.hilbert_curve(
            x + xi // 2 + yi, y + xj // 2 + yj,
            -yi // 2, -yj // 2, -xi // 2, -xj // 2, n - 1))
        return points

    # ------------------------------------------------------------------
    # Square -> disk mapping (Shirley-Chiu concentric-like mapping)
    # ------------------------------------------------------------------
    @staticmethod
    def lowd_square_to_disk(x: float, y: float) -> tuple[float, float]:
        a = 2 * x
        b = 2 * y
        if a == 0 and b == 0:
            r = theta = 0.0
        elif a * a > b * b:
            r = a
            theta = (math.pi / 4) * (b / a)
        else:
            r = b
            theta = (math.pi / 2) - ((math.pi / 4) * (a / b))
        return (r * math.cos(theta), r * math.sin(theta))

    @staticmethod
    def square_to_disk(points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
        if not points:
            return []
        xs, ys = zip(*points)
        x_center = (max(xs) + min(xs)) / 2
        y_center = (max(ys) + min(ys)) / 2
        mapped = []
        for xi, yi in zip(xs, ys):
            # Scale so the square side becomes the inscribed circle diameter.
            mapped.append(SpaceFillingCurveMethods.lowd_square_to_disk(
                (xi - x_center) / 2, (yi - y_center) / 2))
        return mapped

    # ------------------------------------------------------------------
    # Turing-style step generators for Hilbert / Moore
    # ------------------------------------------------------------------
    @staticmethod
    def _step(pts: list[list[float]], direction: int, scale: float) -> None:
        dx, dy = {0: (scale, 0), 1: (0, scale),
                  2: (-scale, 0), 3: (0, -scale)}[direction & 0x3]
        pts.append([pts[-1][0] + dx, pts[-1][1] + dy])

    @classmethod
    def _hilbert(cls, pts: list[list[float]], direction: int,
                 rotation: int, size: float, order: int) -> None:
        if order == 0:
            return
        direction += rotation
        cls._hilbert(pts, direction, -rotation, size, order - 1)
        cls._step(pts, direction, size)
        direction -= rotation
        cls._hilbert(pts, direction, rotation, size, order - 1)
        cls._step(pts, direction, size)
        cls._hilbert(pts, direction, rotation, size, order - 1)
        direction -= rotation
        cls._step(pts, direction, size)
        cls._hilbert(pts, direction, -rotation, size, order - 1)

    @classmethod
    def hilbert(cls, size: float, order: int) -> list[tuple[float, float]]:
        pts: list[list[float]] = [[0.0, 0.0]]
        cls._hilbert(pts, 0, 1, size, order)
        return [(p[0], p[1]) for p in pts]

    @classmethod
    def _moore(cls, pts: list[list[float]], direction: int,
               rotation: int, size: float, order: int) -> None:
        if order == 0:
            return
        direction -= rotation
        cls._hilbert(pts, direction, rotation, size, order - 1)
        cls._step(pts, direction, size)
        cls._hilbert(pts, direction, rotation, size, order - 1)
        direction -= rotation
        cls._step(pts, direction, size)
        direction -= rotation
        cls._hilbert(pts, direction, rotation, size, order - 1)
        cls._step(pts, direction, size)
        cls._hilbert(pts, direction, rotation, size, order - 1)

    @classmethod
    def moore(cls, size: float, order: int) -> list[tuple[float, float]]:
        scale_size = 1 / (2 ** order) * size
        pts: list[list[float]] = [[float(2 ** (order - 1) - 1), 0.0]]
        cls._moore(pts, 2, 1, scale_size, order)
        return [(p[0], p[1]) for p in pts]

    # ------------------------------------------------------------------
    # Peano (recursive 3x3 S-pattern)
    # ------------------------------------------------------------------
    @staticmethod
    def peano_curve(x: float, y: float, size: float, n: int,
                    pattern: int = 0) -> list[tuple[float, float]]:
        if n == 0:
            return [(x, y)]
        points: list[tuple[float, float]] = []
        size /= 3
        if pattern == 0:
            sequence = [
                ((0, 0), 0), ((1, 0), 1), ((2, 0), 0),
                ((2, 1), 1), ((1, 1), 0), ((0, 1), 1),
                ((0, 2), 0), ((1, 2), 1), ((2, 2), 0),
            ]
        elif pattern == 1:
            sequence = [
                ((2, 0), 1), ((1, 0), 0), ((0, 0), 1),
                ((0, 1), 0), ((1, 1), 1), ((2, 1), 0),
                ((2, 2), 1), ((1, 2), 0), ((0, 2), 1),
            ]
        elif pattern == 2:
            sequence = [
                ((0, 2), 2), ((1, 2), 3), ((2, 2), 2),
                ((2, 1), 3), ((1, 1), 2), ((0, 1), 3),
                ((0, 0), 2), ((1, 0), 3), ((2, 0), 2),
            ]
        else:
            sequence = [
                ((2, 2), 3), ((1, 2), 2), ((0, 2), 3),
                ((0, 1), 2), ((1, 1), 3), ((2, 1), 2),
                ((2, 0), 3), ((1, 0), 2), ((0, 0), 3),
            ]
        for index, ((dx, dy), next_pattern) in enumerate(sequence):
            sub = SpaceFillingCurveMethods.peano_curve(
                x + dx * size, y + dy * size, size, n - 1, next_pattern)
            if (index % 3) == 1:
                sub = sub[::-1]
            points.extend(sub)
        return points

    @classmethod
    def peano(cls, size: float, order: int) -> list[tuple[float, float]]:
        return cls.peano_curve(0.0, 0.0, size, order)

    # ------------------------------------------------------------------
    # Unified entry point
    # ------------------------------------------------------------------
    @staticmethod
    def sample_arc(start, mid, end,
                   max_step_deg: float = 15.0) -> list[tuple[float, float]]:
        """Sample the circular arc through ``start``, ``mid`` and ``end``."""
        ax, ay = float(start[0]), float(start[1])
        bx, by = float(mid[0]), float(mid[1])
        cx, cy = float(end[0]), float(end[1])
        d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        if abs(d) < 1e-9:
            return [(ax, ay), (bx, by), (cx, cy)]
        a2 = ax * ax + ay * ay
        b2 = bx * bx + by * by
        c2 = cx * cx + cy * cy
        ux = (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d
        uy = (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d
        r = math.hypot(ax - ux, ay - uy)
        if r < 1e-9:
            return [(ax, ay), (cx, cy)]
        a0 = math.atan2(ay - uy, ax - ux)
        am = math.atan2(by - uy, bx - ux)
        a1 = math.atan2(cy - uy, cx - ux)
        sweep = (a1 - a0) % (2.0 * math.pi)
        if (am - a0) % (2.0 * math.pi) > sweep:
            sweep -= 2.0 * math.pi
        steps = max(1, int(math.ceil(
            abs(sweep) / math.radians(max(1.0, max_step_deg)))))
        return [(ux + r * math.cos(a0 + sweep * i / steps),
                 uy + r * math.sin(a0 + sweep * i / steps))
                for i in range(steps + 1)]

    @staticmethod
    def _ring_state(x: float, y: float, ring, eps: float = 1e-3) -> int:
        """Even-odd ring test -> 0 outside, 1 strictly inside, 2 on edge."""
        n = len(ring)
        if n < 3:
            return 0
        inside = False
        for i in range(n):
            ax, ay = ring[i]
            bx, by = ring[(i + 1) % n]
            ex, ey = bx - ax, by - ay
            edge_len = math.hypot(ex, ey)
            if edge_len <= 0.0:
                continue
            cross = ex * (y - ay) - ey * (x - ax)
            if abs(cross) <= eps * edge_len:
                dot = (x - ax) * ex + (y - ay) * ey
                if -eps * edge_len <= dot <= edge_len * (edge_len + eps):
                    return 2
            if (ay > y) != (by > y):
                x_int = ax + (y - ay) * ex / ey
                if x_int > x:
                    inside = not inside
        return 1 if inside else 0

    @classmethod
    def _point_in_ring(cls, x: float, y: float, ring,
                       eps: float = 1e-3) -> bool:
        """Even-odd test; points on the boundary count as inside."""
        return cls._ring_state(x, y, ring, eps) != 0

    @classmethod
    def point_in_polygons(cls, x: float, y: float, polygons) -> bool:
        """Return True when (x, y) lies inside a polygon's valid region.

        Points on the outer boundary count as inside; points on a hole
        boundary also count as inside (the curve may touch the hole edge
        but must not cross into the hole itself).
        """
        for polygon in polygons:
            if not polygon:
                continue
            if cls._ring_state(x, y, polygon[0]) == 0:
                continue
            blocked = False
            for hole in polygon[1:]:
                if cls._ring_state(x, y, hole) == 1:
                    blocked = True
                    break
            if blocked:
                continue
            return True
        return False

    @classmethod
    def clip_polyline(cls, points: Sequence[Point], polygons) -> list[list[Point]]:
        """Clip a polyline to the union of polygons (outer rings and holes).

        ``polygons`` is a sequence of polygons; each polygon is a sequence of
        rings ``[outer, hole1, ...]`` where a ring is a closed list of (x, y)
        coordinates.  Segments are split at every polygon-boundary crossing
        and only the pieces inside the polygons are kept, returning one or
        more continuous polylines.
        """
        if not points:
            return []
        rings = [ring for polygon in polygons for ring in polygon
                 if len(ring) >= 3]
        if not rings:
            return [list(points)]
        polylines: list[list[Point]] = []
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            dx = float(x1 - x0)
            dy = float(y1 - y0)
            seg_len2 = dx * dx + dy * dy
            if seg_len2 <= 0.0:
                continue
            seg_len = math.sqrt(seg_len2)
            cuts = [0.0, 1.0]
            for ring in rings:
                n = len(ring)
                for i in range(n):
                    ax, ay = ring[i]
                    bx, by = ring[(i + 1) % n]
                    ex, ey = bx - ax, by - ay
                    denom = dx * ey - dy * ex
                    off_x = ax - x0
                    off_y = ay - y0
                    if abs(denom) > 1e-9:
                        t = (off_x * ey - off_y * ex) / denom
                        u = (off_x * dy - off_y * dx) / denom
                        if -1e-9 <= t <= 1.0 + 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:
                            cuts.append(min(1.0, max(0.0, t)))
                    else:
                        edge_len = math.hypot(ex, ey)
                        if edge_len <= 0.0:
                            continue
                        # Collinear overlap: split at the ring's vertices.
                        if abs(off_x * dy - off_y * dx) <= 1e-3 * seg_len:
                            for px, py in ((ax, ay), (bx, by)):
                                t = ((px - x0) * dx + (py - y0) * dy) / seg_len2
                                if 1e-9 < t < 1.0 - 1e-9:
                                    cuts.append(t)
            cuts.sort()
            unique: list[float] = []
            for t in cuts:
                if not unique or t - unique[-1] > 1e-9:
                    unique.append(t)
            for t0, t1 in zip(unique, unique[1:]):
                if t1 - t0 <= 1e-12:
                    continue
                tm = (t0 + t1) / 2.0
                if not cls.point_in_polygons(x0 + dx * tm, y0 + dy * tm, polygons):
                    continue
                p0 = (int(round(x0 + dx * t0)), int(round(y0 + dy * t0)))
                p1 = (int(round(x0 + dx * t1)), int(round(y0 + dy * t1)))
                if p0 == p1:
                    continue
                if polylines and polylines[-1][-1] == p0:
                    polylines[-1].append(p1)
                elif polylines and polylines[-1][-1] == p1:
                    polylines[-1].append(p0)
                else:
                    polylines.append([p0, p1])
        return polylines

    @classmethod
    def segment_inside(cls, p0, p1, polygons) -> bool:
        """Return True when the whole segment p0-p1 stays inside polygons.

        The segment is split at every polygon-boundary crossing and the
        midpoint of each sub-interval is tested exactly, so long segments
        that cut through a notch or hole are never accepted by sampling.
        """
        if not polygons:
            return True
        ax, ay = float(p0[0]), float(p0[1])
        bx, by = float(p1[0]), float(p1[1])
        dx, dy = bx - ax, by - ay
        seg_len2 = dx * dx + dy * dy
        if seg_len2 <= 0.0:
            return cls.point_in_polygons(ax, ay, polygons)
        seg_len = math.sqrt(seg_len2)
        rings = [ring for polygon in polygons for ring in polygon
                 if len(ring) >= 3]
        cuts = [0.0, 1.0]
        for ring in rings:
            n = len(ring)
            for i in range(n):
                cx, cy = ring[i]
                ex, ey = ring[(i + 1) % n]
                wx, wy = ex - cx, ey - cy
                denom = dx * wy - dy * wx
                ox, oy = cx - ax, cy - ay
                if abs(denom) > 1e-9:
                    t = (ox * wy - oy * wx) / denom
                    u = (ox * dy - oy * dx) / denom
                    if -1e-9 <= t <= 1.0 + 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:
                        cuts.append(min(1.0, max(0.0, t)))
                elif abs(ox * dy - oy * dx) <= 1e-3 * seg_len:
                    # Collinear overlap: split at the ring's vertices.
                    inv = 1.0 / seg_len2
                    for px, py in ((cx, cy), (ex, ey)):
                        t = ((px - ax) * dx + (py - ay) * dy) * inv
                        if 1e-9 < t < 1.0 - 1e-9:
                            cuts.append(t)
        cuts.sort()
        unique: list[float] = []
        for t in cuts:
            if not unique or t - unique[-1] > 1e-9:
                unique.append(t)
        for t0, t1 in zip(unique, unique[1:]):
            if t1 - t0 <= 1e-12:
                continue
            tm = (t0 + t1) / 2.0
            if not cls.point_in_polygons(ax + dx * tm, ay + dy * tm, polygons):
                return False
        return True

    @classmethod
    def _point_strictly_inside(cls, x: float, y: float, polygons) -> bool:
        """True when (x, y) is inside the region and on no boundary."""
        if not polygons:
            return True
        for polygon in polygons:
            if not polygon:
                continue
            if cls._ring_state(x, y, polygon[0]) != 1:
                continue
            blocked = False
            for hole in polygon[1:]:
                if cls._ring_state(x, y, hole) != 0:
                    blocked = True
                    break
            if not blocked:
                return True
        return False

    @classmethod
    def connect_polylines(cls, polylines, polygons, reference=None) -> list[Point]:
        """Join clipped curve pieces into ONE continuous polyline.

        Pieces stay in their original curve order; each gap (where the
        original curve left the polygon) is bridged by a path that stays
        inside the polygon, found on the curve's own grid.  This keeps the
        result usable as a single heating / current-carrying path instead
        of a set of disconnected strokes.
        """
        pieces = [list(pl) for pl in polylines if len(pl) >= 2]
        if not pieces:
            return []
        if len(pieces) == 1:
            return pieces[0]
        router = _PolygonGridRouter(polygons, reference or pieces[0])
        if not router.valid:
            xs = [p[0] for rings in polygons for ring in rings for p in ring]
            ys = [p[1] for rings in polygons for ring in rings for p in ring]
            if xs and ys:
                bbox = (min(xs), min(ys), max(xs), max(ys))
                step = max(max(bbox[2] - bbox[0],
                               bbox[3] - bbox[1]) / 32.0, 1.0)
                router = _PolygonGridRouter(polygons, bbox=bbox, step=step)
        out: list[Point] = pieces[0]
        for nxt in pieces[1:]:
            a = out[-1]
            d0 = math.hypot(a[0] - nxt[0][0], a[1] - nxt[0][1])
            d1 = math.hypot(a[0] - nxt[-1][0], a[1] - nxt[-1][1])
            if d1 < d0:
                nxt = nxt[::-1]
            bridge = router.connect(a, nxt[0])
            if bridge and bridge[-1] == nxt[0]:
                out.extend(bridge[:-1])
            else:
                out.extend(bridge)
            out.extend(nxt)
            out = cls.deduplicate(out)
        return out

    # ------------------------------------------------------------------
    # Unified entry points
    # ------------------------------------------------------------------
    @classmethod
    def _scanline_intervals(cls, y: float, polygons) -> list[tuple[float, float]]:
        """Horizontal intervals of the valid polygon region at height y."""
        spans: list[tuple[float, float]] = []
        for rings in polygons:
            xs: list[float] = []
            for ring in rings:
                n = len(ring)
                if n < 3:
                    continue
                for i in range(n):
                    x0, y0 = ring[i]
                    x1, y1 = ring[(i + 1) % n]
                    if (y0 > y) != (y1 > y):
                        t = (y - y0) / (y1 - y0)
                        xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for a, b in zip(xs[0::2], xs[1::2]):
                if b - a > 1e-6:
                    spans.append((a, b))
        if not spans:
            return []
        spans.sort()
        merged: list[tuple[float, float]] = [spans[0]]
        for a, b in spans[1:]:
            if a <= merged[-1][1] + 1e-6:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        return [(a, b) for a, b in merged
                if cls.point_in_polygons((a + b) / 2.0, y, polygons)]

    @classmethod
    def _inside_bridge(cls, start: Point, end: Point, polygons, router):
        """Points to append after ``start`` so the path reaches ``end``.

        Prefers a straight segment, then an orthogonal L path (routing
        around notches with one bend), then a grid route inside the region.
        Returns ``None`` when no inside connection exists.
        """
        if start == end:
            return []
        if cls.segment_inside(start, end, polygons):
            return [end]
        for corner in ((end[0], start[1]), (start[0], end[1])):
            if corner == start or corner == end:
                continue
            if (cls.point_in_polygons(corner[0], corner[1], polygons)
                    and cls.segment_inside(start, corner, polygons)
                    and cls.segment_inside(corner, end, polygons)):
                return [corner, end]
        if router is None or not router.valid:
            return None
        return router.connect_points(start, end)

    @classmethod
    def generate_meander(cls, bbox_nm, order: int, polygons,
                         corner_radius_nm: int = 0) -> list[list[Point]]:
        """Continuous raster (boustrophedon) heating path inside polygons.

        Horizontal scan lines of equal pitch fill the custom shape.  Rows
        are traversed strictly in serpentine order (left-to-right, then
        right-to-left, ...), the intervals of one row in scan direction,
        and consecutive strokes are joined only inside the outline: a
        straight segment when it stays inside, otherwise an orthogonal
        L path or a grid route around holes / notches.  Every interval is
        visited exactly once and the result is one continuous polyline
        whenever the region is connected.
        """
        min_x, min_y, max_x, max_y = bbox_nm
        width = float(max_x - min_x)
        height = float(max_y - min_y)
        if width <= 0 or height <= 0 or not polygons:
            return []
        rows = max(2, min(64, 2 ** max(1, int(order))))
        pitch = height / rows
        inset = max(1.0, pitch * 0.06)

        # One horizontal scan line per row band; pull interval ends slightly
        # inwards so the path never rides on the outline itself.
        row_strokes: list[tuple[float, list[tuple[float, float]]]] = []
        for k in range(rows):
            y = min_y + (k + 0.5) * pitch
            intervals: list[tuple[float, float]] = []
            for a, b in cls._scanline_intervals(y, polygons):
                a2, b2 = a + inset, b - inset
                if b2 - a2 <= inset:
                    continue
                if not (cls.point_in_polygons(a2, y, polygons)
                        and cls.point_in_polygons(b2, y, polygons)):
                    continue
                intervals.append((a2, b2))
            row_strokes.append((y, intervals))

        # Serpentine order: alternate the scan direction from row to row and
        # walk the intervals of a row in scan direction.
        strokes: list[tuple[float, float, float]] = []
        flip = False
        for y, intervals in row_strokes:
            if not intervals:
                continue
            if flip:
                for a, b in reversed(intervals):
                    strokes.append((y, b, a))
            else:
                for a, b in intervals:
                    strokes.append((y, a, b))
            flip = not flip
        if not strokes:
            return []

        # Route along endpoint columns and the gap lines between rows so
        # detours around holes stay orthogonal and do not overlap the
        # horizontal heating strokes.
        grid_x: set[int] = {int(round(min_x)), int(round(max_x))}
        grid_y: set[int] = {int(round(min_y)), int(round(max_y))}
        for k in range(rows + 1):
            grid_y.add(int(round(min_y + k * pitch)))
        for y, entry_x, exit_x in strokes:
            grid_x.add(int(round(entry_x)))
            grid_x.add(int(round(exit_x)))
            grid_y.add(int(round(y)))
        router = _PolygonGridRouter(polygons, bbox=bbox_nm, step=pitch,
                                    strict=True,
                                    x_coords=sorted(grid_x),
                                    y_coords=sorted(grid_y))

        def _pt(px, py):
            return (int(round(px)), int(round(py)))

        pieces: list[list[Point]] = []
        current: list[Point] = []
        cur: Point | None = None
        for y, entry_x, exit_x in strokes:
            entry = _pt(entry_x, y)
            exit_pt = _pt(exit_x, y)
            if entry == exit_pt:
                continue
            if cur is not None and cur != entry:
                bridge = cls._inside_bridge(cur, entry, polygons, router)
                if bridge is None:
                    if current:
                        pieces.append(current)
                    current = []
                else:
                    current.extend(bridge)
            if not current:
                current = [entry]
            elif current[-1] != entry:
                current.append(entry)
            current.append(exit_pt)
            cur = exit_pt
        if current:
            pieces.append(current)

        result: list[list[Point]] = []
        for pl in pieces:
            pl = cls.deduplicate(pl)
            if len(pl) < 2:
                continue
            if corner_radius_nm and corner_radius_nm > 0:
                pl = cls.round_corners(pl, corner_radius_nm,
                                       polygons=polygons)
                pl = cls.deduplicate(pl)
            if len(pl) >= 2:
                result.append(pl)
        return result

    @classmethod
    def generate_polylines(cls, curve_type: int, shape: int,
                           size_nm: int, height_nm: int,
                           order: int, corner_radius_nm: int = 0,
                           fit_bbox_nm: tuple[int, int, int, int] | None = None,
                           clip_polygons_nm=None) -> list[list[Point]]:
        """Return one or more polylines (rounded nm coordinates).

        curve_type:       0=Hilbert, 1=Moore, 2=Peano
        shape:            0=Square, 1=Circle, 2=Rectangle,
                          3=Polygon (bounding box + clipping)
        corner_radius_nm: desired fillet radius at every turn (0 = sharp)
        fit_bbox_nm:      optional (min_x, min_y, max_x, max_y) target region
        clip_polygons_nm: optional sequence of polygons ``[outer, holes...]``
                          that the curve is clipped to (used for Polygon)
        """
        if size_nm <= 0 or order < 1:
            return []
        if clip_polygons_nm:
            # Custom (Polygon) shape: raster/serpentine heating path, always
            # one continuous polyline that stays inside the outline.
            bbox = fit_bbox_nm
            if bbox is None:
                xs = [p[0] for rings in clip_polygons_nm
                      for ring in rings for p in ring]
                ys = [p[1] for rings in clip_polygons_nm
                      for ring in rings for p in ring]
                if not xs or not ys:
                    return []
                bbox = (min(xs), min(ys), max(xs), max(ys))
            return cls.generate_meander(bbox, order, clip_polygons_nm,
                                        corner_radius_nm)
        if curve_type == 0:
            raw = cls.hilbert_curve(0, 0, size_nm, 0, 0, size_nm, order)
        elif curve_type == 1:
            raw = cls.moore(size_nm, order)
        elif curve_type == 2:
            raw = cls.peano(size_nm, order - 1)
        else:
            return []

        if shape == SHAPE_CIRCLE:
            raw = cls.square_to_disk(raw)
        elif shape in (SHAPE_RECTANGLE, SHAPE_POLYGON):
            height = height_nm if height_nm > 0 else size_nm
            raw = [(xi, yi * height / size_nm) for xi, yi in raw]
        if fit_bbox_nm is not None:
            raw = cls.fit_to_bbox(raw, fit_bbox_nm)

        pts: list[Point] = [(int(round(x)), int(round(y))) for x, y in raw]
        pts = cls.deduplicate(pts)
        polylines = [pts] if len(pts) >= 2 else []
        if corner_radius_nm and corner_radius_nm > 0:
            polylines = [cls.round_corners(pl, corner_radius_nm)
                         for pl in polylines]
        result: list[list[Point]] = []
        for pl in polylines:
            pl = cls.deduplicate(pl)
            if len(pl) >= 2:
                result.append(pl)
        return result

    @classmethod
    def generate_points(cls, curve_type: int, shape: int,
                        size_nm: int, height_nm: int,
                        order: int, corner_radius_nm: int = 0,
                        fit_bbox_nm: tuple[int, int, int, int] | None = None) -> list[Point]:
        """Return a single rounded polyline (no polygon clipping)."""
        polylines = cls.generate_polylines(
            curve_type, shape, size_nm, height_nm, order,
            corner_radius_nm=corner_radius_nm, fit_bbox_nm=fit_bbox_nm)
        return polylines[0] if polylines else []

    @staticmethod
    def fit_to_bbox(points: Iterable[tuple[float, float]],
                    bbox_nm: tuple[int, int, int, int]) -> list[tuple[float, float]]:
        """Rescale and translate points so their bounding box equals bbox_nm."""
        pts = list(points)
        if not pts:
            return []
        xs, ys = zip(*pts)
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        min_x, min_y, max_x, max_y = bbox_nm
        span_x = x1 - x0
        span_y = y1 - y0
        if span_x <= 0 or span_y <= 0:
            return [(float(min_x), float(min_y))]
        sx = (max_x - min_x) / span_x
        sy = (max_y - min_y) / span_y
        return [(min_x + (x - x0) * sx, min_y + (y - y0) * sy) for x, y in pts]

    # ------------------------------------------------------------------
    # Optional corner rounding (fillet every sharp turn of the polyline)
    # ------------------------------------------------------------------
    @staticmethod
    def round_corners(points: Sequence[Point], radius_nm: int,
                      max_step_deg: float = 15.0,
                      polygons=None) -> list[Point]:
        """Replace every sharp turn of a polyline with a tangent arc.

        radius_nm: desired fillet radius in nanometres (<= 0 disables).
        polygons:  optional outline ``[outer, holes...]``; when given, a
                   fillet whose arc would leave the outline is retried with
                   half / quarter radius and finally left as a sharp corner.
        The tangent length at each corner is clamped to half of each
        adjacent segment so neighbouring fillets never overlap; arcs are
        sampled with at most ``max_step_deg`` between points.
        """
        if radius_nm <= 0 or len(points) < 3:
            return list(points)
        cls = SpaceFillingCurveMethods
        max_step = math.radians(max(1.0, max_step_deg))

        def _arc_ok(arc) -> bool:
            if polygons is None:
                return True
            last = None
            for p in arc:
                if not cls.point_in_polygons(p[0], p[1], polygons):
                    return False
                if last is not None:
                    mx = (last[0] + p[0]) / 2.0
                    my = (last[1] + p[1]) / 2.0
                    if not cls.point_in_polygons(mx, my, polygons):
                        return False
                last = p
            return True

        out: list[Point] = [points[0]]
        for i in range(1, len(points) - 1):
            ax, ay = points[i - 1]
            bx, by = points[i]
            cx, cy = points[i + 1]
            ux, uy = float(ax - bx), float(ay - by)
            vx, vy = float(cx - bx), float(cy - by)
            lu = math.hypot(ux, uy)
            lv = math.hypot(vx, vy)
            if lu == 0.0 or lv == 0.0:
                out.append((bx, by))
                continue
            ux /= lu
            uy /= lu
            vx /= lv
            vy /= lv
            cross = ux * vy - uy * vx
            dot = max(-1.0, min(1.0, ux * vx + uy * vy))
            phi = math.acos(dot)  # interior angle between the two rays
            # Straight continuations and hairpins have nothing to round.
            if abs(cross) < 1e-9 or phi < 1e-6 or phi > math.pi - 1e-6:
                out.append((bx, by))
                continue
            half = phi / 2.0
            tan_half = math.tan(half)
            wx, wy = ux + vx, uy + vy
            wl = math.hypot(wx, wy)
            if wl < 1e-12:
                out.append((bx, by))
                continue
            wx /= wl
            wy /= wl
            radii = [radius_nm]
            if polygons is not None:
                radii = [radius_nm, radius_nm * 0.5, radius_nm * 0.25]
            arc = None
            for r_req in radii:
                t = min(r_req / tan_half, 0.5 * lu, 0.5 * lv)
                if t <= 1e-6:
                    continue
                r = t * tan_half
                offset = r / math.sin(half)
                ox, oy = bx + wx * offset, by + wy * offset
                t1x, t1y = bx + ux * t, by + uy * t
                t2x, t2y = bx + vx * t, by + vy * t
                a1 = math.atan2(t1y - oy, t1x - ox)
                a2 = math.atan2(t2y - oy, t2x - ox)
                delta = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
                if abs(delta) < 1e-9:
                    continue
                steps = max(2, int(math.ceil(abs(delta) / max_step)))
                candidate = [(int(round(t1x)), int(round(t1y)))]
                for k in range(1, steps):
                    ang = a1 + delta * k / steps
                    candidate.append((int(round(ox + r * math.cos(ang))),
                                      int(round(oy + r * math.sin(ang)))))
                candidate.append((int(round(t2x)), int(round(t2y))))
                if _arc_ok(candidate):
                    arc = candidate
                    break
            if arc is None:
                out.append((bx, by))
            else:
                out.extend(arc)
        out.append(points[-1])
        return SpaceFillingCurveMethods.deduplicate(out)

    @staticmethod
    def deduplicate(points: Iterable[Point]) -> list[Point]:
        out: list[Point] = []
        for p in points:
            if not out or out[-1] != p:
                out.append(p)
        return out


class _PolygonGridRouter:
    """Bridges clipped curve pieces with paths that stay inside the polygon.

    The grid is inferred from the reference curve (spacing between adjacent
    vertices) so every curve vertex maps onto a grid node.  A grid edge is
    open when both its end nodes and its midpoint lie inside the polygon.
    Grid edges already taken by the curve carry a penalty so bridge paths
    prefer unused channels and avoid retracing existing strokes.
    """

    MAX_NODES = 60_000
    OCCUPIED_PENALTY = 6.0

    def __init__(self, polygons, reference=None, bbox=None, step=None,
                 strict: bool = False, x_coords=None, y_coords=None):
        self.polygons = polygons
        self.strict = bool(strict)
        self.valid = False
        self.xs = None
        self.ys = None
        if x_coords is not None and y_coords is not None:
            xs = sorted(set(float(v) for v in x_coords))
            ys = sorted(set(float(v) for v in y_coords))
            if len(xs) < 2 or len(ys) < 2 \
                    or len(xs) * len(ys) > self.MAX_NODES:
                return
            self.xs = xs
            self.ys = ys
            self.min_x, self.max_x = xs[0], xs[-1]
            self.min_y, self.max_y = ys[0], ys[-1]
            self.nx = len(xs) - 1
            self.ny = len(ys) - 1
            dxs = sorted(b - a for a, b in zip(xs, xs[1:]))
            dys = sorted(b - a for a, b in zip(ys, ys[1:]))
            self.step = max(dxs[len(dxs) // 2], dys[len(dys) // 2], 1.0)
            self.sx = self.sy = 1.0
            self._inside_cache: dict[tuple[int, int], bool] = {}
            self._edge_cache: dict[tuple, bool] = {}
            self.occupied: set[tuple] = set()
            self.valid = True
            return
        if bbox is not None and step and step > 0:
            self.min_x, self.min_y, self.max_x, self.max_y = (
                float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]))
            if self.max_x <= self.min_x or self.max_y <= self.min_y:
                return
            self.nx = max(1, int(round((self.max_x - self.min_x) / step)))
            self.ny = max(1, int(round((self.max_y - self.min_y) / step)))
            if (self.nx + 1) * (self.ny + 1) > self.MAX_NODES:
                return
            self.sx = (self.max_x - self.min_x) / self.nx
            self.sy = (self.max_y - self.min_y) / self.ny
            self.step = max(self.sx, self.sy)
            self._inside_cache: dict[tuple[int, int], bool] = {}
            self._edge_cache: dict[tuple, bool] = {}
            self.occupied: set[tuple] = set()
            self.valid = True
            return
        pts = list(reference or [])
        if len(pts) < 2:
            return
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self.min_x, self.max_x = min(xs), max(xs)
        self.min_y, self.max_y = min(ys), max(ys)
        dx = self._median_step(pts, 0)
        dy = self._median_step(pts, 1)
        if dx <= 0 or dy <= 0:
            return
        self.nx = max(1, int(round((self.max_x - self.min_x) / dx)))
        self.ny = max(1, int(round((self.max_y - self.min_y) / dy)))
        if (self.nx + 1) * (self.ny + 1) > self.MAX_NODES:
            return
        self.sx = (self.max_x - self.min_x) / self.nx
        self.sy = (self.max_y - self.min_y) / self.ny
        self.step = max(self.sx, self.sy)
        self._inside_cache: dict[tuple[int, int], bool] = {}
        self._edge_cache: dict[tuple, bool] = {}
        self.occupied: set[tuple] = set()
        self._mark_occupied(pts)
        self.valid = True

    @staticmethod
    def _median_step(pts, axis):
        diffs = sorted(abs(b[axis] - a[axis])
                       for a, b in zip(pts, pts[1:])
                       if b[axis] != a[axis])
        return float(diffs[len(diffs) // 2]) if diffs else 0.0

    def _node_xy(self, i, j):
        if self.xs is not None:
            return (int(round(self.xs[i])), int(round(self.ys[j])))
        return (int(round(self.min_x + self.sx * i)),
                int(round(self.min_y + self.sy * j)))

    def _nearest_node(self, p):
        if self.xs is not None:
            i = bisect.bisect_left(self.xs, p[0])
            if i >= len(self.xs):
                i = len(self.xs) - 1
            elif i > 0 and (p[0] - self.xs[i - 1]) <= (self.xs[i] - p[0]):
                i -= 1
            j = bisect.bisect_left(self.ys, p[1])
            if j >= len(self.ys):
                j = len(self.ys) - 1
            elif j > 0 and (p[1] - self.ys[j - 1]) <= (self.ys[j] - p[1]):
                j -= 1
            return (i, j)
        i = int(round((p[0] - self.min_x) / self.sx))
        j = int(round((p[1] - self.min_y) / self.sy))
        return (max(0, min(self.nx, i)), max(0, min(self.ny, j)))

    def _node_inside(self, i, j):
        key = (i, j)
        value = self._inside_cache.get(key)
        if value is None:
            x, y = self._node_xy(i, j)
            if self.strict:
                value = SpaceFillingCurveMethods._point_strictly_inside(
                    x, y, self.polygons)
            else:
                value = SpaceFillingCurveMethods.point_in_polygons(
                    x, y, self.polygons)
            self._inside_cache[key] = value
        return value

    @staticmethod
    def _edge_key(a, b):
        return (a, b) if a <= b else (b, a)

    def _edge_open(self, a, b):
        key = self._edge_key(a, b)
        value = self._edge_cache.get(key)
        if value is None:
            value = (self._node_inside(*a) and self._node_inside(*b)
                     and SpaceFillingCurveMethods.segment_inside(
                         self._node_xy(*a), self._node_xy(*b), self.polygons))
            self._edge_cache[key] = value
        return value

    def _mark_occupied(self, pts):
        for a, b in zip(pts, pts[1:]):
            na = self._nearest_node(a)
            nb = self._nearest_node(b)
            if abs(na[0] - nb[0]) + abs(na[1] - nb[1]) != 1:
                continue
            if SpaceFillingCurveMethods.segment_inside(a, b, self.polygons):
                self.occupied.add(self._edge_key(na, nb))

    def _nearby_nodes(self, p):
        ci, cj = self._nearest_node(p)
        nodes = []
        for i in range(max(0, ci - 2), min(self.nx, ci + 2) + 1):
            for j in range(max(0, cj - 2), min(self.ny, cj + 2) + 1):
                if not self._node_inside(i, j):
                    continue
                node = (i, j)
                xy = self._node_xy(i, j)
                dist = math.hypot(xy[0] - p[0], xy[1] - p[1])
                if dist <= 2.5 * self.step and \
                        SpaceFillingCurveMethods.segment_inside(
                            p, xy, self.polygons):
                    nodes.append((node, dist))
        return nodes

    def _find_path(self, a, b):
        starts = self._nearby_nodes(a)
        targets = dict(self._nearby_nodes(b))
        if not starts or not targets:
            return None
        penalty = self.step * self.OCCUPIED_PENALTY
        dist = {}
        prev = {}
        heap = []
        for node, d in starts:
            if d < dist.get(node, float('inf')):
                dist[node] = d
                prev[node] = None
                heapq.heappush(heap, (d, node))
        goal = None
        while heap:
            d, node = heapq.heappop(heap)
            if d > dist.get(node, float('inf')) + 1e-9:
                continue
            if node in targets:
                goal = node
                break
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (node[0] + di, node[1] + dj)
                if not (0 <= nb[0] <= self.nx and 0 <= nb[1] <= self.ny):
                    continue
                if not self._edge_open(node, nb):
                    continue
                weight = math.hypot(
                    self._node_xy(*nb)[0] - self._node_xy(*node)[0],
                    self._node_xy(*nb)[1] - self._node_xy(*node)[1])
                if self._edge_key(node, nb) in self.occupied:
                    weight += penalty
                nd = d + weight
                if nd < dist.get(nb, float('inf')) - 1e-9:
                    dist[nb] = nd
                    prev[nb] = node
                    heapq.heappush(heap, (nd, nb))
        if goal is None:
            return None
        path = []
        cur = goal
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        for u, v in zip(path, path[1:]):
            self.occupied.add(self._edge_key(u, v))
        return path

    @staticmethod
    def _simplify_collinear(points):
        out = list(points)
        if len(out) < 3:
            return out
        keep = [out[0]]
        for i in range(1, len(out) - 1):
            ax, ay = keep[-1]
            bx, by = out[i]
            cx, cy = out[i + 1]
            if (bx - ax) * (cy - by) == (by - ay) * (cx - bx):
                continue
            keep.append((bx, by))
        keep.append(out[-1])
        return keep

    def connect_points(self, a, b):
        """Points after ``a`` up to ``b`` staying inside the region.

        Returns None when no inside path could be found; callers must not
        fall back to a straight segment through the outside.
        """
        if not self.valid:
            return None
        if a == b:
            return []
        if SpaceFillingCurveMethods.segment_inside(a, b, self.polygons):
            return [b]
        path = self._find_path(a, b)
        if not path:
            return None
        out: list[tuple[int, int]] = []
        last = a
        for node in path:
            p = self._node_xy(*node)
            if p != last:
                out.append(p)
                last = p
        if b != last:
            out.append(b)
        if not out or out[-1] != b:
            return None
        # Verify every hop stays inside before accepting the route.
        prev = a
        for p in out:
            if not SpaceFillingCurveMethods.segment_inside(prev, p, self.polygons):
                return None
            prev = p
        return self._simplify_collinear([a] + out)[1:]

    def connect(self, a, b):
        """Points to append after ``a`` so a continuous path reaches ``b``."""
        path = self.connect_points(a, b)
        if path is None:
            return [b]
        return path
