# KiCad plugin Space-Filling Curve (KiCad 11 IPC API)

Hilbert, Moore, and Peano curves, and generate their circular and rectangular curves.

![image](https://github.com/user-attachments/assets/86f1116a-22f1-48a4-9f4d-fb928493fe0b)

## Requirements

- KiCad 11 (IPC API enabled: *Preferences → Plugins → Enable KiCad API*)
- Python dependencies (`wxPython`, `protobuf`, `pynng`, `zstandard`) are installed automatically by KiCad into the plugin's own virtual environment on first launch. `kipy` is bundled with KiCad 11.

## Installation

Install via KiCad Plugin and Content Manager (PCM) from the release package, or copy the contents of `plugins/` into your KiCad 11 `3rdparty/plugins/com_github_haydenhu_space-filling_curve/` directory.

## Features

- Curve types: Hilbert, Moore, Peano
- Outer contours: Square, Circle, Rectangle, and Polygon
- The dialog has two tabs: **Standard Curve** (Square / Circle / Rectangle, Hilbert / Moore / Peano, order) and **Custom Shape** (arbitrary board outlines)
- Custom Shape tab: generates a **continuous serpentine (meander) heating path** — one single unbroken polyline that fills the selected outline row by row, with no self-intersections, crossings or overlapping segments
- The custom shape uses a **line gap** parameter (线间距（临边 mm）) instead of an order: it is the **edge-to-edge distance between adjacent traces** (centre pitch = gap + trace width), kept exact by fitting as many rows as possible and centring them; the preview draws traces with the actual line width
- Lead-in / lead-out tracks extend the first and last serpentine rows directly, keeping the **same inset clearance** as the serpentine rows; the lead channel gap between the lead-in column and the field rows is **driven by the same line gap** (centre distance = gap + trace width, so its copper edge gap matches adjacent serpentine rows) and the lead-out runs directly from the last row to the second pad
- Live **preview** on the Custom Shape tab: shows the serpentine generated with the current spacing / inset / pad spacing / corner radius for the selected outline, or for a built-in L-shaped demo outline before a selection is made
- Configurable **inset distance** (内缩距离, default **0.5 mm**): every point and segment of the serpentine keeps this clearance from the outline and cutouts
- Start and end **pad spacing** (端子间距, default **2.5 mm**): the two terminals of the serpentine sit side by side on one horizontal line with their centres exactly this far apart, connected to the field by two parallel lead tracks
- Concave corners, notches, steps and holes are routed around (orthogonally or with a tight straight connector along the outline offset); rounded corners automatically shrink or stay sharp where the outline is close
- Optional rounded corners: fillet every turn with a configurable radius in mm (`0` = sharp corners)
- Auto-fit: select a board outline (Edge.Cuts lines/arcs) or a graphic shape/zone on the PCB and click **From Selection** to generate the curve inside it; arbitrary polygons (triangles, L-shapes, polygons with holes) get the exact selected outline; the dialog title shows the plugin version
- Multilingual UI (English / 简体中文) that follows the system language automatically
- Output: PCB Track or graphic Line, on a selectable PCB layer
- All segments are created in one undo step and placed in a `Space-Filling Curve` group
- Curve geometry is generated in a worker thread to keep the dialog responsive

## Branches

- `main`: KiCad 11 IPC API (`kipy`) plugin, PCM schema v2.
- `backup/kicad10-swig`: the original KiCad 8/9 `pcbnew` SWIG action plugin, preserved unchanged.
