"""Pure geometry for Hilbert, Moore and Peano space-filling curves.

No KiCad / pcbnew dependency: all coordinates are in nanometres (integers),
so this module can be unit-tested headlessly and reused by the IPC layer.
"""
from __future__ import annotations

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
    def _point_in_ring(x: float, y: float, ring, eps: float = 1e-3) -> bool:
        """Even-odd point-in-ring test; points on the boundary count inside."""
        n = len(ring)
        if n < 3:
            return False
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
                    return True
            if (ay > y) != (by > y):
                x_int = ax + (y - ay) * ex / ey
                if x_int > x:
                    inside = not inside
        return inside

    @classmethod
    def point_in_polygons(cls, x: float, y: float, polygons) -> bool:
        """Return True when (x, y) lies inside one polygon (outer, holes)."""
        for polygon in polygons:
            if not polygon:
                continue
            if not cls._point_in_ring(x, y, polygon[0]):
                continue
            if any(cls._point_in_ring(x, y, hole) for hole in polygon[1:]):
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

    # ------------------------------------------------------------------
    # Unified entry points
    # ------------------------------------------------------------------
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
        if clip_polygons_nm:
            polylines = cls.clip_polyline(pts, clip_polygons_nm)
        else:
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
                      max_step_deg: float = 15.0) -> list[Point]:
        """Replace every sharp turn of a polyline with a tangent arc.

        radius_nm: desired fillet radius in nanometres (<= 0 disables).
        The tangent length at each corner is clamped to half of each
        adjacent segment so neighbouring fillets never overlap; arcs are
        sampled with at most ``max_step_deg`` between points.
        """
        if radius_nm <= 0 or len(points) < 3:
            return list(points)
        max_step = math.radians(max(1.0, max_step_deg))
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
            t = min(radius_nm / tan_half, 0.5 * lu, 0.5 * lv)
            if t <= 1e-6:
                out.append((bx, by))
                continue
            r = t * tan_half
            # Arc centre lies on the interior bisector of the corner.
            wx, wy = ux + vx, uy + vy
            wl = math.hypot(wx, wy)
            if wl < 1e-12:
                out.append((bx, by))
                continue
            wx /= wl
            wy /= wl
            offset = r / math.sin(half)
            ox, oy = bx + wx * offset, by + wy * offset
            t1x, t1y = bx + ux * t, by + uy * t
            t2x, t2y = bx + vx * t, by + vy * t
            a1 = math.atan2(t1y - oy, t1x - ox)
            a2 = math.atan2(t2y - oy, t2x - ox)
            delta = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
            if abs(delta) < 1e-9:
                out.append((bx, by))
                continue
            steps = max(2, int(math.ceil(abs(delta) / max_step)))
            out.append((int(round(t1x)), int(round(t1y))))
            for k in range(1, steps):
                ang = a1 + delta * k / steps
                out.append((int(round(ox + r * math.cos(ang))),
                            int(round(oy + r * math.sin(ang)))))
            out.append((int(round(t2x)), int(round(t2y))))
        out.append(points[-1])
        return SpaceFillingCurveMethods.deduplicate(out)

    @staticmethod
    def deduplicate(points: Iterable[Point]) -> list[Point]:
        out: list[Point] = []
        for p in points:
            if not out or out[-1] != p:
                out.append(p)
        return out
