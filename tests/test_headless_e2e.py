"""Real KiCad 11 headless IPC end-to-end test (kicad-cli api-server + temp PCB).

Run with the plugin's Python environment (with kipy + protobuf + pynng + zstandard):
    python tests/test_headless_e2e.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'plugins'))

import space_filling_curve_geom as geom
import space_filling_curve_ipc as ipc
from kipy import KiCad
from kipy.proto.board import board_types_pb2

BOARD_TEMPLATE = """(kicad_pcb
  (version 20241229)
  (generator "pcbnew")
  (general (thickness 1.6))
  (paper "A4")
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (37 "F.SilkS" user)
    (44 "Edge.Cuts" user)
  )
  (setup)
  (net 0 "")
)
"""


def main() -> int:
    tmpdir = tempfile.mkdtemp(prefix='sfc-e2e-')
    board_path = os.path.join(tmpdir, 'sfc_test.kicad_pcb')
    with open(board_path, 'w', encoding='utf-8') as f:
        f.write(BOARD_TEMPLATE)

    cli = os.environ.get('KICAD_CLI_PATH') or r'D:\Program Files\KiCad\11.0\bin\kicad-cli.exe'
    kicad = KiCad(headless=True, file_path=board_path,
                  kicad_cli_path=cli if os.path.isfile(cli) else None,
                  timeout_ms=30000)
    try:
        board = kicad.get_board()
        sess = types.SimpleNamespace(
            board=board,
            _make_item=ipc.KiCad11Session._make_item,
            _normalize_polylines=ipc.KiCad11Session._normalize_polylines,
            call=lambda fn, *args, **kwargs: fn(*args, **kwargs),
        )
        choices = ipc.KiCad11Session.layer_choices(sess)
        print('layers:', [name for _, name in choices][:6])
        assert any(name == 'F.Cu' for _, name in choices)

        f_cu = board_types_pb2.BoardLayer.Value('BL_F_Cu')
        f_silks = board_types_pb2.BoardLayer.Value('BL_F_SilkS')
        points = geom.SpaceFillingCurveMethods.generate_points(
            curve_type=0, shape=0, size_nm=20_000_000, height_nm=20_000_000, order=3)
        assert len(points) == 64

        res_track = ipc.KiCad11Session.draw_curve(
            sess, points, 0.25, 0, f_cu, group_name='Space-Filling Curve')
        print('track result:', res_track)
        assert res_track['segments'] == 63 and res_track['group'] == 'Space-Filling Curve'

        res_line = ipc.KiCad11Session.draw_curve(
            sess, points, 0.15, 1, f_silks, group_name='Space-Filling Curve Line')
        print('line result:', res_line)
        assert res_line['segments'] == 63 and res_line['group'] == 'Space-Filling Curve Line'

        tracks = board.get_tracks()
        shapes = board.get_shapes()
        groups = {g.name: list(g.item_ids) for g in board.get_groups()}
        print('readback: tracks=%d shapes=%d groups=%s' %
              (len(tracks), len(shapes), sorted(groups)))
        assert len(tracks) == 63
        assert len(shapes) == 63
        assert len(groups['Space-Filling Curve']) == 63
        assert len(groups['Space-Filling Curve Line']) == 63
        assert tracks[0].start.x == points[0][0] and tracks[0].start.y == points[0][1]
        assert tracks[0].end.x == points[1][0] and tracks[0].end.y == points[1][1]
        print('HEADLESS E2E PASS')
        return 0
    finally:
        kicad.close()


if __name__ == '__main__':
    raise SystemExit(main())
