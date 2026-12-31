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

    # ------------------------------------------------------------------
    # Helpers for the inset, self-avoiding heating meander
    # ------------------------------------------------------------------
    @staticmethod
    def _outline_edges(polygons) -> list[tuple[float, float, float, float]]:
        edges = []
        for polygon in polygons:
            for ring in polygon:
                n = len(ring)
                if n < 2:
                    continue
                for i in range(n):
                    x0, y0 = ring[i]
                    x1, y1 = ring[(i + 1) % n]
                    edges.append((float(x0), float(y0), float(x1), float(y1)))
        return edges

    @staticmethod
    def _dist_to_edges(x: float, y: float, edges) -> float:
        best = float('inf')
        for x0, y0, x1, y1 in edges:
            ex, ey = x1 - x0, y1 - y0
            l2 = ex * ex + ey * ey
            if l2 <= 0.0:
                continue
            t = ((x - x0) * ex + (y - y0) * ey) / l2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            dx = x - (x0 + ex * t)
            dy = y - (y0 + ey * t)
            d2 = dx * dx + dy * dy
            if d2 < best:
                best = d2
        return math.sqrt(best)

    @classmethod
    def _point_clear(cls, x: float, y: float, polygons, edges,
                     inset: float) -> bool:
        if not cls.point_in_polygons(x, y, polygons):
            return False
        if inset <= 0:
            return True
        return cls._dist_to_edges(x, y, edges) >= inset - 5_000.0

    @classmethod
    def _segment_clear(cls, p0, p1, polygons, edges, inset: float) -> bool:
        """True when the segment is inside and >= inset from the outline."""
        if not cls.segment_inside(p0, p1, polygons):
            return False
        if inset <= 0:
            return True
        ax, ay = float(p0[0]), float(p0[1])
        bx, by = float(p1[0]), float(p1[1])
        length = math.hypot(bx - ax, by - ay)
        steps = max(1, min(48, int(math.ceil(
            length / max(inset * 0.5, 1_000.0)))))
        for k in range(1, steps + 1):
            t = k / steps
            if cls._dist_to_edges(ax + (bx - ax) * t,
                                  ay + (by - ay) * t, edges) < inset - 5_000.0:
                return False
        return True

    @classmethod
    def _clear_subintervals(cls, a: float, b: float, y: float, polygons,
                            edges, inset: float,
                            step: float) -> list[tuple[float, float]]:
        """Sub-intervals of [a, b] at height y that are >= inset inside."""
        if b <= a:
            return []
        if inset <= 0:
            return [(a, b)] if b - a > 1.0 else []

        def ok(x):
            return cls._point_clear(x, y, polygons, edges, inset)

        n = int(math.ceil((b - a) / max(step, 1.0)))
        n = max(2, min(320, n))
        xs = [a + (b - a) * i / n for i in range(n + 1)]
        flags = [ok(x) for x in xs]
        runs: list[tuple[float, float]] = []
        i = 0
        while i <= n:
            if not flags[i]:
                i += 1
                continue
            j = i
            while j < n and flags[j + 1]:
                j += 1
            if i == 0:
                left = a
            else:
                lo, hi = xs[i - 1], xs[i]
                for _ in range(18):
                    mid = (lo + hi) * 0.5
                    if ok(mid):
                        hi = mid
                    else:
                        lo = mid
                left = hi
            if j == n:
                right = b
            else:
                lo, hi = xs[j], xs[j + 1]
                for _ in range(18):
                    mid = (lo + hi) * 0.5
                    if ok(mid):
                        lo = mid
                    else:
                        hi = mid
                right = lo
            if right - left > 1.0:
                runs.append((left, right))
            i = j + 1
        return runs

    @classmethod
    def _column_bottom(cls, x, polygons, edges, inset, bottom, top):
        """Lowest y (largest value) on column x that is inside and clear."""
        y = float(bottom)
        span = float(bottom) - float(top)
        if span <= 0:
            return None
        stepy = max(1_000.0, span / 400.0)
        while y >= top - 1e-6:
            if cls._point_clear(x, y, polygons, edges, inset):
                return int(round(y))
            y -= stepy
        return None

    @classmethod
    def _column_clear(cls, x, y0, y1, polygons, edges, inset) -> bool:
        lo, hi = (float(y0), float(y1)) if y0 <= y1 else (float(y1), float(y0))
        span = hi - lo
        n = int(math.ceil(span / max(inset * 0.5, 2_000.0)))
        n = max(2, min(400, n))
        for k in range(n + 1):
            y = lo + span * k / n
            if not cls._point_clear(x, y, polygons, edges, inset):
                return False
        return True

    @staticmethod
    def _segments_conflict(a, b, c, d) -> bool:
        """True when segments ab and cd cross, touch or overlap.

        Two segments sharing an endpoint are only in conflict when they
        overlap (same direction, collinear); a perpendicular joint or a
        straight continuation (opposite directions) is fine.
        """
        if a == b or c == d:
            return False

        def cross(o, p, q):
            return ((p[0] - o[0]) * (q[1] - o[1])
                    - (p[1] - o[1]) * (q[0] - o[0]))

        def on_seg(o, p, q):
            return (min(o[0], p[0]) <= q[0] <= max(o[0], p[0])
                    and min(o[1], p[1]) <= q[1] <= max(o[1], p[1]))

        shared = {a, b} & {c, d}
        if shared:
            if len(shared) == 2:
                return True
            s = next(iter(shared))
            o1 = b if a == s else a
            o2 = d if c == s else c
            v1 = (o1[0] - s[0], o1[1] - s[1])
            v2 = (o2[0] - s[0], o2[1] - s[1])
            if v1[0] * v2[1] - v1[1] * v2[0] != 0:
                return False
            return (v1[0] * v2[0] + v1[1] * v2[1]) > 0
        o1 = cross(a, b, c)
        o2 = cross(a, b, d)
        o3 = cross(c, d, a)
        o4 = cross(c, d, b)
        if o1 == 0 and on_seg(a, b, c):
            return True
        if o2 == 0 and on_seg(a, b, d):
            return True
        if o3 == 0 and on_seg(c, d, a):
            return True
        if o4 == 0 and on_seg(c, d, b):
            return True
        return ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0))

    @classmethod
    def generate_meander(cls, bbox_nm, order: int, polygons,
                         corner_radius_nm: int = 0,
                         inset_nm: int = 0,
                         pad_spacing_nm: int = 0,
                         pitch_nm: int = 0,
                         line_gap_nm: int = 0,
                         track_width_nm: int = 0) -> list[list[Point]]:
        """Serpentine (boustrophedon) heating path inside polygons.

        inset_nm:       clearance between the path and the outline / holes.
        pad_spacing_nm: when > 0 the path starts and ends at two terminals on
                        the bottom edge whose centres are this far apart.
                        Two parallel lead-in / lead-out tracks on the left
                        connect the terminals to the serpentine field.
        pitch_nm:       desired centre-to-centre row pitch; when > 0 it
                        overrides ``order`` (no power-of-two row count).
        line_gap_nm:    desired edge-to-edge gap between adjacent traces;
                        when > 0 the centre pitch becomes
                        ``line_gap_nm + track_width_nm``.
        track_width_nm: trace width used with ``line_gap_nm`` and to keep
                        parallel leads from overlapping.
        Rows are reserved up front and every connection is routed on an
        orthogonal grid where used nodes/edges cannot be reused, so the
        path never crosses, touches or overlaps itself.
        """
        min_x, min_y, max_x, max_y = (int(round(v)) for v in bbox_nm)
        width = float(max_x - min_x)
        height = float(max_y - min_y)
        if width <= 0 or height <= 0 or not polygons:
            return []
        inset = int(max(0, inset_nm))
        track_width = int(max(0, track_width_nm))
        if line_gap_nm > 0:
            # Edge-to-edge gap between adjacent traces -> centre pitch.
            spacing = int(line_gap_nm) + track_width
        else:
            spacing = int(max(0, pitch_nm))
        spacing_pitch = spacing
        if spacing > 0:
            # Keep the requested spacing exact: fit as many rows as possible
            # and centre the row block, instead of stretching the pitch.
            base_margin = inset
            if base_margin <= 0:
                base_margin = max(1, int(round(spacing * 0.06)))
            usable = max(1.0, height - 2 * base_margin)
            rows_n = int(math.floor(usable / spacing + 1e-9))
            rows_n = max(2, min(128, rows_n))
            if pad_spacing_nm > 0 and rows_n % 2 and rows_n > 2:
                # Paired terminals start and end on the left (even rows).
                rows_n -= 1
            if rows_n * spacing <= usable + 1.0:
                pitch = float(spacing)
                extra = max(0.0, usable - rows_n * pitch)
                margin = base_margin
                top = min_y + margin + extra / 2.0
                bottom = max_y - margin - extra / 2.0
            else:
                pitch = usable / rows_n
                margin = base_margin
                top = min_y + margin
                bottom = max_y - margin
        else:
            rows_n = max(2, min(64, 2 ** max(1, int(order))))
            pitch = (height - 2 * inset) / rows_n
            margin = inset
            if margin <= 0:
                margin = max(1, int(round(pitch * 0.06)))
            pitch = (height - 2 * margin) / rows_n
            if pitch <= 0:
                return []
            top = min_y + margin
            bottom = max_y - margin
        edges = cls._outline_edges(polygons)
        # Row strokes are pulled slightly further in than the requested
        # inset so connectors between rows keep room near corners.
        row_inset = margin + max(100_000, margin // 2)
        sample = max(2_000.0, min(margin * 0.5, pitch * 0.25, 400_000.0))

        # Row strokes: clearance-aware sub-intervals of each scan line.
        raw_all: list[tuple[int, list[tuple[int, int]]]] = []
        for k in range(rows_n):
            y = top + (k + 0.5) * pitch
            segs: list[tuple[int, int]] = []
            for a, b in cls._scanline_intervals(y, polygons):
                for la, rb in cls._clear_subintervals(
                        a, b, y, polygons, edges, row_inset, sample):
                    xa, xb = int(round(la)), int(round(rb))
                    if xb - xa > 1:
                        segs.append((xa, xb))
            raw_all.append((int(round(y)), segs))

        min_len = max(int(round(pitch * 0.2)), margin, 1_000)
        limit_x = max_x - margin
        left_x = min_x + margin

        def filter_raw(raw, mode):
            """Keep every interval ('all'), or one interval per row."""
            if mode == 'all':
                return raw
            out = []
            for y, segs in raw:
                if len(segs) <= 1:
                    out.append((y, segs))
                    continue
                pick = segs[0] if mode == 'left' else segs[-1]
                if pick[1] - pick[0] > 1:
                    out.append((y, [pick]))
            return out

        def build_rows(raw, x_start, min_len_override=None):
            ml = min_len if min_len_override is None else min_len_override
            out = []
            for y, segs in raw:
                clipped = []
                for a, b in segs:
                    la = max(a, x_start)
                    rb = min(b, limit_x)
                    if rb - la >= ml:
                        clipped.append((la, rb))
                if clipped:
                    out.append((y, clipped))
            return out

        def run_attempt(raw_rows):
            # Try to place two parallel terminals (pad spacing) on the
            # bottom edge, left of the serpentine field.  The leads use the
            # same clearance from the outline as the serpentine rows and
            # the lead channel width is driven by the row spacing.
            spacing = int(max(0, pad_spacing_nm))
            terminals = None
            chosen_rows = None
            if spacing > 0 and rows_n % 2 == 0:
                term_inset = row_inset
                min_field = max(pitch, 2 * term_inset, 1.0)
                step_x = max(spacing * 0.5, term_inset, 1.0)
                cand = float(min_x + term_inset)
                tries = 0
                while tries < 80:
                    x1 = int(round(cand))
                    x2 = int(round(cand + spacing))
                    # The lead channel between the lead-in column and
                    # the field rows is driven by the line spacing too:
                    # centre distance = line gap + trace width, so the
                    # copper edge gap matches adjacent serpentine rows.
                    min_edge_gap = max(100_000, margin // 2)
                    if spacing_pitch > 0:
                        gap = max(spacing_pitch,
                                  track_width + min_edge_gap, 1.0)
                    else:
                        gap = max(term_inset,
                                  track_width + min_edge_gap, 1.0)
                    x_start = int(round(cand + gap))
                    if x_start + min_field > limit_x:
                        break
                    # Keep even the short rows near narrow ends so the
                    # serpentine can still end on the left next to pads;
                    # trim one end row only if the surviving count is odd.
                    rows_try = build_rows(raw_rows, x_start,
                                          min_len_override=100_000)
                    if len(rows_try) % 2 and len(rows_try) > 2:
                        first_len = sum(b - a for a, b in rows_try[0][1])
                        last_len = sum(b - a for a, b in rows_try[-1][1])
                        if first_len < last_len:
                            rows_try = rows_try[1:]
                        else:
                            rows_try = rows_try[:-1]
                    if len(rows_try) >= 2 and len(rows_try) % 2 == 0:
                        y_top = rows_try[0][0]
                        y_bot = rows_try[-1][0]
                        entry_top = rows_try[0][1][0][0]
                        exit_last = rows_try[-1][1][0][0]
                        y_end1 = cls._column_bottom(x1, polygons, edges,
                                                    term_inset, bottom, top)
                        y_end2 = cls._column_bottom(x2, polygons, edges,
                                                    term_inset, bottom, top)
                        if y_end1 is not None and y_end2 is not None:
                            # Both pads must sit on one horizontal line so
                            # their centre distance equals the spacing.
                            y_end = min(y_end1, y_end2)
                            if (y_end > y_bot
                                    and cls._point_clear(
                                        x1, y_end, polygons, edges,
                                        term_inset)
                                    and cls._point_clear(
                                        x2, y_end, polygons, edges,
                                        term_inset)
                                    and cls._column_clear(
                                        x1, y_top, y_end, polygons, edges,
                                        term_inset)
                                    and cls._segment_clear(
                                        (x1, y_top), (entry_top, y_top),
                                        polygons, edges, term_inset)
                                    and cls._segment_clear(
                                        (exit_last, y_bot), (x2, y_end),
                                        polygons, edges, term_inset)):
                                terminals = (x1, x2, x_start, y_end, y_end)
                                chosen_rows = rows_try
                                break
                    cand += step_x
                    tries += 1

            if terminals is None:
                chosen_rows = build_rows(raw_rows, left_x)
            if not chosen_rows:
                return None

            def assemble(terms, rows_data):
                grid_x: set[int] = {left_x, limit_x}
                grid_y: set[int] = {int(round(top)), int(round(bottom))}
                for k in range(rows_n + 1):
                    grid_y.add(int(round(top + k * pitch)))
                # A uniform half-pitch column grid guarantees stair-case
                # channels along slanted boundaries and free columns in
                # the lead band between the two terminals.
                gx_step = max(1.0, pitch / 2.0)
                ncol = int(math.ceil((limit_x - left_x) / gx_step))
                for i in range(ncol + 1):
                    grid_x.add(int(round(left_x + i * gx_step)))
                for y, segs in rows_data:
                    grid_y.add(y)
                    for a, b in segs:
                        grid_x.add(a)
                        grid_x.add(b)
                for polygon in polygons:
                    for ring in polygon:
                        for vx, vy in ring:
                            grid_x.add(int(round(vx - margin)))
                            grid_x.add(int(round(vx + margin)))
                            grid_y.add(int(round(vy - margin)))
                            grid_y.add(int(round(vy + margin)))
                if terms is not None:
                    grid_x.update((terms[0], terms[1], terms[2]))
                    grid_y.update((terms[3], terms[4]))
                grid = _MeanderGrid(polygons, sorted(grid_x), sorted(grid_y),
                                    margin)
                if not grid.valid:
                    return None
                # Reserve every row stroke before routing any connection.
                for y, segs in rows_data:
                    for a, b in segs:
                        if (grid.has_point((a, y))
                                and grid.has_point((b, y))):
                            grid.occupy_segment((a, y), (b, y))

                path: list[Point] = []
                cur: Point | None = None
                placed: list[tuple[Point, Point]] = []
                for y, segs in rows_data:
                    for a, b in segs:
                        placed.append(((a, y), (b, y)))

                def commit(p, q):
                    if p == q:
                        return
                    if (p, q) in placed or (q, p) in placed:
                        return
                    placed.append((p, q))

                def add(p):
                    if not path:
                        path.append(p)
                        return
                    prev = path[-1]
                    if prev != p:
                        commit(prev, p)
                        path.append(p)

                def try_straight(chain):
                    """Use a straight (possibly slanted) connector when it
                    stays clear of the outline and never touches the path."""
                    pieces = []
                    for k in range(len(chain) - 1):
                        p, q = chain[k], chain[k + 1]
                        if p == q:
                            continue
                        if not cls._segment_clear(p, q, polygons, edges,
                                                  margin):
                            return False
                        pieces.append((p, q))
                    for i, (p, q) in enumerate(pieces):
                        for a, b in placed:
                            if cls._segments_conflict(a, b, p, q):
                                return False
                        for j in range(i):
                            pa, pb = pieces[j]
                            if cls._segments_conflict(pa, pb, p, q):
                                return False
                    for p, q in pieces:
                        placed.append((p, q))
                    return True

                def route_checked(p0, p1, blocked=None):
                    route = grid.route(p0, p1, blocked)
                    if route is None:
                        return None
                    for k in range(len(route) - 1):
                        p, q = route[k], route[k + 1]
                        for a, b in placed:
                            if cls._segments_conflict(a, b, p, q):
                                return None
                    return route

                y_top = rows_data[0][0]
                y_bot = rows_data[-1][0]
                start_dir = 1
                if terms is not None:
                    x1, x2, x_start, y_end1, y_end2 = terms
                    first_y, first_segs = rows_data[0]
                    first_entry = (first_segs[0][0], first_y)
                    # Lead-in: straight up the left margin beside the
                    # serpentine field (using the same inset clearance as
                    # the rows), then it merges directly into row 0 like an
                    # extension of the first serpentine row.
                    lead_pt = (x1, first_y)
                    rail = [(x1, y_end1), lead_pt]
                    if try_straight(rail):
                        for p in rail:
                            add(p)
                        cur = lead_pt
                    else:
                        route = route_checked((x1, y_end1), lead_pt)
                        if route is None:
                            return None
                        for p in route:
                            add(p)
                        cur = lead_pt
                for idx, (y, segs) in enumerate(rows_data):
                    direction = start_dir if idx % 2 == 0 else -start_dir
                    ordered = segs if direction > 0 else list(reversed(segs))
                    for a, b in ordered:
                        if direction > 0:
                            entry, exit_pt = (a, y), (b, y)
                        else:
                            entry, exit_pt = (b, y), (a, y)
                        if cur is None:
                            add(entry)
                        elif cur != entry:
                            if try_straight([cur, entry]):
                                add(entry)
                            else:
                                route = route_checked(cur, entry)
                                if route is None:
                                    return None
                                for p in route[1:]:
                                    add(p)
                        add(exit_pt)
                        cur = exit_pt
                if terms is not None:
                    x2, y_end2 = terms[1], terms[4]
                    end = (x2, y_end2)
                    corner_pt = (x2, y_bot)
                    if cur != end:
                        if try_straight([cur, end]):
                            add(end)
                        elif (cur != corner_pt and x2 <= cur[0]
                                and try_straight([cur, corner_pt, end])):
                            add(end)
                        else:
                            route = route_checked(cur, end)
                            if route is None:
                                return None
                            for p in route[1:]:
                                add(p)
                        cur = end
                return path

            path = (assemble(terminals, chosen_rows)
                    if terminals is not None else None)
            if path is None:
                chosen_rows = build_rows(raw_rows, left_x)
                if not chosen_rows:
                    return None
                path = assemble(None, chosen_rows)
            return path

        def path_length(pl):
            return sum(abs(b[0] - a[0]) + abs(b[1] - a[1])
                       for a, b in zip(pl, pl[1:]))

        path = None
        best_len = -1
        for mode in ('all', 'left', 'right'):
            raw = filter_raw(raw_all, mode)
            if not raw or not any(segs for _, segs in raw):
                continue
            candidate = run_attempt(raw)
            if not candidate:
                continue
            if mode == 'all':
                path = candidate
                break
            length = path_length(candidate)
            if length > best_len:
                path = candidate
                best_len = length
        if not path:
            return []
        path = cls.deduplicate(path)
        if len(path) < 2:
            return []
        if corner_radius_nm and corner_radius_nm > 0:
            path = cls.round_corners(path, corner_radius_nm,
                                     polygons=polygons)
            path = cls.deduplicate(path)
        return [path] if len(path) >= 2 else []

    @classmethod
    def generate_polylines(cls, curve_type: int, shape: int,
                           size_nm: int, height_nm: int,
                           order: int, corner_radius_nm: int = 0,
                           fit_bbox_nm: tuple[int, int, int, int] | None = None,
                           clip_polygons_nm=None,
                           inset_nm: int = 0,
                           pad_spacing_nm: int = 0,
                           pitch_nm: int = 0,
                           line_gap_nm: int = 0,
                           track_width_nm: int = 0) -> list[list[Point]]:
        """Return one or more polylines (rounded nm coordinates).

        curve_type:       0=Hilbert, 1=Moore, 2=Peano
        shape:            0=Square, 1=Circle, 2=Rectangle,
                          3=Polygon (bounding box + custom shape)
        corner_radius_nm: desired fillet radius at every turn (0 = sharp)
        fit_bbox_nm:      optional (min_x, min_y, max_x, max_y) target region
        clip_polygons_nm: optional sequence of polygons ``[outer, holes...]``
                          that the curve is clipped to (used for Polygon)
        inset_nm:         clearance from the outline for the serpentine path
        pad_spacing_nm:   distance between the two terminals (start / end)
                          of the serpentine path (0 = no paired terminals)
        pitch_nm:         centre-to-centre row pitch of the custom-shape
                          serpentine; overrides ``order`` when > 0
        line_gap_nm:      edge-to-edge gap between adjacent traces of the
                          custom-shape serpentine; overrides ``pitch_nm``
        track_width_nm:   trace width used with ``line_gap_nm``
        """
        if size_nm <= 0 or order < 1:
            return []
        if clip_polygons_nm:
            # Custom (Polygon) shape: serpentine heating path that stays
            # inside the outline with the requested clearance.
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
                                        corner_radius_nm,
                                        inset_nm=inset_nm,
                                        pad_spacing_nm=pad_spacing_nm,
                                        pitch_nm=pitch_nm,
                                        line_gap_nm=line_gap_nm,
                                        track_width_nm=track_width_nm)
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


class _MeanderGrid:
    """Orthogonal grid router for the serpentine heating path.

    Every edge is checked to stay inside the outline with the configured
    clearance.  Row strokes are marked occupied up front and routes may
    never reuse an occupied node or edge (only the start / goal nodes may
    be shared with a row), so the complete path never crosses or overlaps
    itself.
    """

    def __init__(self, polygons, x_coords, y_coords, inset_nm=0):
        self.polygons = polygons
        self.xs = sorted(set(int(round(v)) for v in x_coords))
        self.ys = sorted(set(int(round(v)) for v in y_coords))
        self.xi = {v: i for i, v in enumerate(self.xs)}
        self.yj = {v: j for j, v in enumerate(self.ys)}
        self.inset = int(inset_nm)
        self.edges = SpaceFillingCurveMethods._outline_edges(polygons)
        self.used_nodes = set()
        self.used_edges = set()
        self._node_cache = {}
        self._edge_cache = {}
        self.valid = (len(self.xs) >= 2 and len(self.ys) >= 2
                      and len(self.xs) * len(self.ys) <= 400_000)

    def has_point(self, p):
        return p[0] in self.xi and p[1] in self.yj

    def idx(self, p):
        return (self.xi[p[0]], self.yj[p[1]])

    def point(self, i, j):
        return (self.xs[i], self.ys[j])

    @staticmethod
    def _ekey(a, b):
        return (a, b) if a <= b else (b, a)

    def node_ok(self, i, j):
        key = (i, j)
        value = self._node_cache.get(key)
        if value is None:
            x, y = self.xs[i], self.ys[j]
            value = (
                SpaceFillingCurveMethods._point_strictly_inside(
                    x, y, self.polygons)
                and (self.inset <= 0 or
                     SpaceFillingCurveMethods._dist_to_edges(
                         x, y, self.edges) >= self.inset - 5_000.0))
            self._node_cache[key] = value
        return value

    def edge_open(self, a, b):
        key = self._ekey(a, b)
        value = self._edge_cache.get(key)
        if value is None:
            value = SpaceFillingCurveMethods._segment_clear(
                self.point(*a), self.point(*b), self.polygons,
                self.edges, self.inset)
            self._edge_cache[key] = value
        return value

    def occupy_segment(self, p0, p1):
        """Mark a horizontal or vertical grid segment as already used."""
        if not (self.has_point(p0) and self.has_point(p1)):
            return
        ia, ja = self.idx(p0)
        ib, jb = self.idx(p1)
        if ja == jb:
            lo, hi = (ia, ib) if ia <= ib else (ib, ia)
            for i in range(lo, hi + 1):
                self.used_nodes.add((i, ja))
            for i in range(lo, hi):
                self.used_edges.add(self._ekey((i, ja), (i + 1, ja)))
        elif ia == ib:
            lo, hi = (ja, jb) if ja <= jb else (jb, ja)
            for j in range(lo, hi + 1):
                self.used_nodes.add((ia, j))
            for j in range(lo, hi):
                self.used_edges.add(self._ekey((ia, j), (ia, j + 1)))

    def _straight_nodes(self, a, b):
        if not (self.has_point(a) and self.has_point(b)):
            return None
        ia, ja = self.idx(a)
        ib, jb = self.idx(b)
        if ja == jb:
            lo, hi = (ia, ib) if ia <= ib else (ib, ia)
            return [self.point(i, ja) for i in range(lo, hi + 1)]
        if ia == ib:
            lo, hi = (ja, jb) if ja <= jb else (jb, ja)
            return [self.point(ia, j) for j in range(lo, hi + 1)]
        return None

    def straight_allowed(self, a, b):
        """True when an axis-aligned segment may be used as-is."""
        pts = self._straight_nodes(a, b)
        if pts is None:
            return False
        prev = None
        last = len(pts) - 1
        for k, p in enumerate(pts):
            node = self.idx(p)
            if 0 < k < last and node in self.used_nodes:
                return False
            if prev is not None:
                if self._ekey(prev, node) in self.used_edges:
                    return False
                if not self.edge_open(prev, node):
                    return False
            prev = node
        return True

    def use_straight(self, a, b):
        """Validate and mark an axis-aligned segment; False when blocked."""
        if not self.straight_allowed(a, b):
            return False
        pts = self._straight_nodes(a, b)
        prev = None
        for p in pts:
            node = self.idx(p)
            if prev is not None:
                self.used_edges.add(self._ekey(prev, node))
            self.used_nodes.add(node)
            prev = node
        return True

    def route(self, p0, p1, extra_blocked=None):
        """Shortest orthogonal path p0 -> p1 avoiding used nodes/edges."""
        if not self.valid or not (self.has_point(p0) and self.has_point(p1)):
            return None
        if p0 == p1:
            return [p0]
        start = self.idx(p0)
        goal = self.idx(p1)
        gx, gy = self.xs[goal[0]], self.ys[goal[1]]
        dist = {start: 0.0}
        prev = {}
        heap = [(math.hypot(p0[0] - gx, p0[1] - gy), 0.0, start)]
        reached = False
        while heap:
            _, g, node = heapq.heappop(heap)
            if g > dist.get(node, float('inf')) + 1e-9:
                continue
            if node == goal:
                reached = True
                break
            ni, nj = node
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = (ni + di, nj + dj)
                if not (0 <= nb[0] < len(self.xs)
                        and 0 <= nb[1] < len(self.ys)):
                    continue
                if nb != goal:
                    if extra_blocked is not None and nb in extra_blocked:
                        continue
                    if nb in self.used_nodes:
                        continue
                    if not self.node_ok(nb[0], nb[1]):
                        continue
                if self._ekey(node, nb) in self.used_edges:
                    continue
                if not self.edge_open(node, nb):
                    continue
                w = (abs(self.xs[nb[0]] - self.xs[ni])
                     + abs(self.ys[nb[1]] - self.ys[nj]))
                ng = g + w
                if ng < dist.get(nb, float('inf')) - 1e-9:
                    dist[nb] = ng
                    prev[nb] = node
                    heapq.heappush(
                        heap,
                        (ng + math.hypot(self.xs[nb[0]] - gx,
                                         self.ys[nb[1]] - gy), ng, nb))
        if not reached:
            return None
        path = [goal]
        while path[-1] != start:
            path.append(prev[path[-1]])
        path.reverse()
        for k in range(len(path) - 1):
            self.used_edges.add(self._ekey(path[k], path[k + 1]))
        for node in path:
            self.used_nodes.add(node)
        return [self.point(i, j) for i, j in path]
