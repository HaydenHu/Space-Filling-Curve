"""Pure geometry for Hilbert, Moore and Peano space-filling curves.

No KiCad / pcbnew dependency: all coordinates are in nanometres (integers),
so this module can be unit-tested headlessly and reused by the IPC layer.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

Point = tuple[int, int]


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
    @classmethod
    def generate_points(cls, curve_type: int, shape: int,
                        size_nm: int, height_nm: int,
                        order: int, corner_radius_nm: int = 0,
                        fit_bbox_nm: tuple[int, int, int, int] | None = None) -> list[Point]:
        """Return rounded nanometre coordinates for the requested curve.

        curve_type:       0=Hilbert, 1=Moore, 2=Peano
        shape:            0=Square, 1=Circle, 2=Rectangle
        corner_radius_nm: desired fillet radius at every turn (0 = sharp)
        fit_bbox_nm:      optional (min_x, min_y, max_x, max_y) target region;
                          when given, the generated curve is rescaled so its
                          bounding box matches this region exactly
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

        if shape == 1:
            raw = cls.square_to_disk(raw)
        elif shape == 2:
            height = height_nm if height_nm > 0 else size_nm
            raw = [(xi, yi * height / size_nm) for xi, yi in raw]
        if fit_bbox_nm is not None:
            raw = cls.fit_to_bbox(raw, fit_bbox_nm)

        pts: list[Point] = [(int(round(x)), int(round(y))) for x, y in raw]
        # Remove zero-length segments produced by rounding / degenerate orders.
        pts = cls.deduplicate(pts)
        if corner_radius_nm and corner_radius_nm > 0:
            pts = cls.deduplicate(cls.round_corners(pts, corner_radius_nm))
        return pts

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
