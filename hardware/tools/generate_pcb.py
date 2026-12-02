#!/usr/bin/env python3
"""Generate the KiCad boards for the P1 LoRa transmitter and receiver.

Run with the Python that ships with KiCad (it provides the `pcbnew` module):

    "C:/Program Files/KiCad/10.0/bin/python.exe" hardware/tools/generate_pcb.py hardware

Writes, for each board:
    hardware/<board>/<name>.kicad_pcb   placed footprints, routed tracks, GND pour
    hardware/<board>/bom.csv            bill of materials for the populated parts

Routing is a simple grid router: signals on F.Cu only, +5V (wider track) may also use B.Cu,
and GND is a pour on B.Cu (filled by KiCad). Run the DRC in KiCad afterwards and check it.
"""

import csv
import heapq
import math
import os
import sys

import pcbnew

KICAD_FOOTPRINTS = "C:/Program Files/KiCad/10.0/share/kicad/footprints/"

ROUTE_GRID = 0.2      # mm, routing grid
CLEARANCE = 0.2       # mm, copper-to-copper
SIG_WIDTH = 0.2       # mm
PWR_WIDTH = 0.5       # mm, +5V
VIA_DIA = 0.6
VIA_DRILL = 0.3
EDGE_MARGIN = 0.5     # mm, copper kept this far from the board edge (plus half the track)
HOLE_CLEARANCE = 0.3  # mm, drill edge to track centre line (DRC needs 0.25 + half track)
VIA_COST = 6          # routing cost of a layer change, in grid steps

# ESP32 DevKit, 38-pin (V1 style). Pin 1 is at the antenna end. ASSUMPTION: verify this
# mapping against the DevKit you buy; vendors differ. Row A = left column, row B = right.
ESP_ROW_A = ["3V3", "EN", "VP", "VN", "IO34", "IO35", "IO32", "IO33", "IO25", "IO26",
             "IO27", "IO14", "IO12", "GND", "IO13", "SD2", "SD3", "CMD", "VIN"]
ESP_ROW_B = ["GND", "IO23", "IO22", "TX0", "RX0", "IO21", "GND", "IO19", "IO18", "IO5",
             "IO17", "IO16", "IO4", "IO0", "IO2", "IO15", "SD1", "SD0", "CLK"]
ESP_ROW_GAP = 22.86              # 0.9 in: header row spacing of the generic 38-pin ESP32 DevKit
                                 # (Espressif's official DevKitC uses 25.4 mm)
ESP_ROW_Y = (12.0, 12.0 + ESP_ROW_GAP)
ESP_X0 = 5.0                    # x of pin 1 in both rows
# No copper between the rows at the antenna end of the DevKit (antenna overhang).
ANTENNA_KEEPOUT = (0.0, ESP_ROW_Y[0] + 1.5, 27.0, ESP_ROW_Y[1] - 1.5)   # x0, y0, x1, y1 in mm

# DX-LR22-900T22D socket, pin 1..7 (order from the README wiring table: VERIFY on module).
# Pin order from the module silkscreen (LR02-433T22D photo): M0 M1 RXD TXD AUX VCC GND.
LR22_PINS = ["M0", "M1", "RXD", "TXD", "AUX", "VCC", "GND"]
# LR22 socket lies horizontally. The module hangs off it toward the bottom edge (36 mm long),
# with its SMA antenna out through the bottom wall of the case.
LR22_X, LR22_Y = 55.0, 40.0


def esp_a(name):
    return ("J1", ESP_ROW_A.index(name) + 1)


def esp_b(index):
    return ("J2", index)


def lr22(name):
    return ("J3", LR22_PINS.index(name) + 1)


def part(ref, lib, fp, value, desc, pos, rot=0, anchor="origin"):
    return dict(ref=ref, lib=lib, fp=fp, value=value, desc=desc, pos=pos, rot=rot, anchor=anchor)


SOCKET_LIB = "Connector_PinSocket_2.54mm"
ESP_SOCKET_DESC = "2.54 mm female socket, 1x19 (one row of an ESP32 DevKit, 38-pin)"
LR22_SOCKET_DESC = "2.54 mm female socket, 1x7 (DX-LR22 module)"
C_0805 = "100nF 50V X7R 0805 decoupling"
R_0805 = "1k 0805 resistor"
MOUNT = dict(lib="MountingHole", fp="MountingHole_3.2mm_M3", value="M3 mounting hole",
             desc="mounting hole, no BOM item")


def esp_and_lr22_parts():
    return [
        part("J1", SOCKET_LIB, "PinSocket_1x19_P2.54mm_Vertical", "1x19 socket",
             ESP_SOCKET_DESC, (ESP_X0, ESP_ROW_Y[0]), rot=90, anchor="pad1"),
        part("J2", SOCKET_LIB, "PinSocket_1x19_P2.54mm_Vertical", "1x19 socket",
             ESP_SOCKET_DESC, (ESP_X0, ESP_ROW_Y[1]), rot=90, anchor="pad1"),
        part("J3", SOCKET_LIB, "PinSocket_1x07_P2.54mm_Vertical", "1x07 socket",
             LR22_SOCKET_DESC, (LR22_X, LR22_Y), rot=90, anchor="pad1"),
    ]


def decoupling(ref, pos, value=C_0805):
    return part(ref, "Capacitor_SMD", "C_0805_2012Metric", "100nF", value, pos)


def mount_holes(w, h):
    return [part(f"H{i + 1}", MOUNT["lib"], MOUNT["fp"], MOUNT["value"], MOUNT["desc"], p)
            for i, p in enumerate([(4, 4), (w - 4, 4), (4, h - 4), (w - 4, h - 4)])]


def transmitter_spec():
    w, h = 100.0, 50.0
    parts = esp_and_lr22_parts() + [
        part("J4", "Connector_RJ", "RJ12_Amphenol_54601-x06_Horizontal", "RJ12 6P6C jack",
             "RJ12 (6P6C) PCB jack, right-angle, for the meter P1 port", (w - 3.5, 21.8),
             rot=270, anchor="pad1"),
        part("C1", "Capacitor_THT", "CP_Radial_D8.0mm_P3.50mm", "220uF 16V",
             "electrolytic, radial, low ESR preferred; LoRa module 5V supply decoupling", (76.0, 8.0), anchor="pad1"),
        part("C2", "Capacitor_THT", "CP_Radial_D6.3mm_P2.50mm", "100uF 16V",
             "electrolytic, radial, low ESR preferred; P1 +5V supply decoupling", (76.0, 46.0), anchor="pad1"),
        decoupling("C3", (55.0, 8.0)),
        decoupling("C4", (60.0, 46.5)),
        part("R1", "Resistor_SMD", "R_0805_2012Metric", "1k", R_0805, (89.0, 38.0)),
        part("R2", "Resistor_SMD", "R_0805_2012Metric", "1k", R_0805, (84.0, 44.0)),
    ] + mount_holes(w, h)
    nets = {
        "+5V": [("J1", ESP_ROW_A.index("VIN") + 1), lr22("VCC"), ("J4", 1), ("C1", 1),
                ("C2", 1), ("R1", 1), ("C3", 1), ("C4", 1)],
        "GND": [("J1", ESP_ROW_A.index("GND") + 1), ("J2", 1), ("J2", 7), lr22("GND"),
                ("J4", 3), ("J4", 6), ("C1", 2), ("C2", 2), ("C3", 2), ("C4", 2)],
        "+3V3": [("J1", 1), ("R2", 1)],
        "P1_DATA": [("J4", 5), ("R2", 2), ("J2", ESP_ROW_B.index("IO16") + 1)],
        "P1_DR": [("J4", 2), ("R1", 2)],
        "LR_TXD": [lr22("TXD"), esp_a("IO26")],
        "LR_RXD": [lr22("RXD"), esp_a("IO27")],
        "LR_AUX": [lr22("AUX"), esp_a("IO25")],
    }
    return dict(name="p1lora-transmitter", title="P1 LoRa Transmitter v1", w=w, h=h,
                parts=parts, nets=nets)


def receiver_spec():
    w, h = 80.0, 50.0
    parts = esp_and_lr22_parts() + [
        decoupling("C3", (55.0, 8.0)),
        decoupling("C4", (60.0, 46.5)),
    ] + mount_holes(w, h)
    nets = {
        "+5V": [("J1", ESP_ROW_A.index("VIN") + 1), lr22("VCC"), ("C3", 1), ("C4", 1)],
        "GND": [("J1", ESP_ROW_A.index("GND") + 1), ("J2", 1), ("J2", 7), lr22("GND"),
                ("C3", 2), ("C4", 2)],
        "LR_TXD": [lr22("TXD"), esp_a("IO26")],
        "LR_RXD": [lr22("RXD"), esp_a("IO27")],
        "LR_AUX": [lr22("AUX"), esp_a("IO25")],
    }
    return dict(name="p1lora-receiver", title="P1 LoRa Receiver v1", w=w, h=h,
                parts=parts, nets=nets)


# ---------------------------------------------------------------------------
# pcbnew helpers
# ---------------------------------------------------------------------------

def mm(v):
    return pcbnew.FromMM(v)


def vec(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def pad_by_number(fp, number):
    for pad in fp.Pads():
        if pad.GetNumber() == str(number):
            return pad
    raise KeyError(f"{fp.GetReferenceAsString()} has no pad {number}")


def pad_radius(pad):
    """Radius (mm) of a circle that covers the pad copper; rectangles use the corner distance."""
    size = pad.GetSize()
    sx, sy = size.x / 1e6, size.y / 1e6
    if pad.GetShape() in (pcbnew.PAD_SHAPE_RECT, pcbnew.PAD_SHAPE_ROUNDRECT):
        return math.hypot(sx, sy) / 2
    return max(sx, sy) / 2


def pad_half_size(pad):
    """Half sizes (mm) of the pad copper, and whether the copper is elliptical."""
    size = pad.GetSize()
    ellipse = pad.GetShape() not in (pcbnew.PAD_SHAPE_RECT, pcbnew.PAD_SHAPE_ROUNDRECT)
    return size.x / 2e6, size.y / 2e6, ellipse


def pad_drill_radius(pad):
    drill = pad.GetDrillSize()
    return max(drill.x, drill.y) / 2e6 if drill.x > 0 else 0.0


def get_net(board, name):
    net = board.FindNet(name)
    if net is None:
        net = pcbnew.NETINFO_ITEM(board, name)
        board.Add(net)
    return net


def place(board, spec):
    fp = pcbnew.FootprintLoad(KICAD_FOOTPRINTS + spec["lib"] + ".pretty", spec["fp"])
    if fp is None:
        raise SystemExit(f"footprint not found: {spec['lib']}:{spec['fp']}")
    fp.SetReference(spec["ref"])
    fp.SetValue(spec["value"])
    fp.SetOrientationDegrees(spec["rot"])
    fp.SetPosition(vec(0, 0))
    origin = fp.GetPosition()
    anchor = pad_by_number(fp, 1).GetPosition() if spec["anchor"] == "pad1" else origin
    tx, ty = spec["pos"]
    fp.SetPosition(pcbnew.VECTOR2I(mm(tx) - (anchor.x - origin.x),
                                   mm(ty) - (anchor.y - origin.y)))
    board.Add(fp)
    return fp


def add_edge(board, w, h):
    corners = [(0, 0), (w, 0), (w, h), (0, h)]
    for (x1, y1), (x2, y2) in zip(corners, corners[1:] + corners[:1]):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(vec(x1, y1))
        seg.SetEnd(vec(x2, y2))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)


def add_text(board, text, x, y):
    txt = pcbnew.PCB_TEXT(board)
    txt.SetText(text)
    txt.SetPosition(vec(x, y))
    txt.SetLayer(pcbnew.F_SilkS)
    txt.SetTextSize(pcbnew.VECTOR2I(mm(1.5), mm(1.5)))
    txt.SetTextThickness(mm(0.2))
    board.Add(txt)


def add_keepout(board, x0, y0, x1, y1):
    zone = pcbnew.ZONE(board)
    zone.SetIsRuleArea(True)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowZoneFills(True)
    zone.SetDoNotAllowFootprints(False)
    zone.SetLayerSet(pcbnew.LSET.AllCuMask())
    zone.Outline().NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        zone.Outline().Append(mm(x), mm(y))
    board.Add(zone)


def zone_filled(board, zone):
    return zone.IsFilled()


def add_gnd_pour(board, w, h, gnd):
    zone = pcbnew.ZONE(board)
    zone.SetLayer(pcbnew.B_Cu)
    zone.SetNet(gnd)
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    m = 0.3
    zone.Outline().NewOutline()
    for x, y in [(m, m), (w - m, m), (w - m, h - m), (m, h - m)]:
        zone.Outline().Append(mm(x), mm(y))
    board.Add(zone)
    return zone


# ---------------------------------------------------------------------------
# Grid router
# ---------------------------------------------------------------------------

class Grid:
    def __init__(self, w, h):
        self.nx = int(round(w / ROUTE_GRID)) + 1
        self.ny = int(round(h / ROUTE_GRID)) + 1
        self.w, self.h = w, h

    def index(self, ix, iy):
        return iy * self.nx + ix

    def cell(self, idx):
        return idx % self.nx, idx // self.nx

    def disc_cells(self, cx, cy, r):
        g = ROUTE_GRID
        out = []
        for iy in range(max(0, int((cy - r) / g)), min(self.ny - 1, int(math.ceil((cy + r) / g))) + 1):
            dy = iy * g - cy
            for ix in range(max(0, int((cx - r) / g)), min(self.nx - 1, int(math.ceil((cx + r) / g))) + 1):
                dx = ix * g - cx
                if dx * dx + dy * dy <= r * r:
                    out.append(self.index(ix, iy))
        return out

    def stamp_disc(self, arr, cx, cy, r):
        for idx in self.disc_cells(cx, cy, r):
            arr[idx] = 1

    def stamp_capsule(self, arr, x1, y1, x2, y2, r):
        g = ROUTE_GRID
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        for iy in range(max(0, int((min(y1, y2) - r) / g)), min(self.ny - 1, int(math.ceil((max(y1, y2) + r) / g))) + 1):
            py = iy * g
            for ix in range(max(0, int((min(x1, x2) - r) / g)), min(self.nx - 1, int(math.ceil((max(x1, x2) + r) / g))) + 1):
                px = ix * g
                t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
                qx, qy = x1 + t * dx - px, y1 + t * dy - py
                if qx * qx + qy * qy <= r * r:
                    arr[self.index(ix, iy)] = 1


def pad_copper_cells(grid, pad):
    """Routing cells whose centre lies on the pad copper (used for route start and end)."""
    x, y, hx, hy, ellipse = pad["x"], pad["y"], pad["hx"], pad["hy"], pad["ellipse"]
    g = ROUTE_GRID
    out = []
    for iy in range(max(0, int((y - hy) / g)), min(grid.ny - 1, int(math.ceil((y + hy) / g))) + 1):
        dy = iy * g - y
        for ix in range(max(0, int((x - hx) / g)), min(grid.nx - 1, int(math.ceil((x + hx) / g))) + 1):
            dx = ix * g - x
            if ellipse:
                inside = (dx / hx) ** 2 + (dy / hy) ** 2 <= 1.0
            else:
                inside = abs(dx) <= hx and abs(dy) <= hy
            if inside:
                out.append(grid.index(ix, iy))
    return out


class Obstacles:
    """Blocked cells for one net and track width.

    blk[layer]: where a track of this net's width may not go (copper clearance).
    vblk:       where a via may not go (both layers at once, so a larger radius).
    """

    def __init__(self, grid, net, width, pads, tracks, vias, keepouts):
        n = grid.nx * grid.ny
        self.grid = grid
        self.blk = [bytearray(n), bytearray(n)]
        self.vblk = bytearray(n)
        m = int(math.ceil((EDGE_MARGIN + width / 2) / ROUTE_GRID))
        mv = int(math.ceil((EDGE_MARGIN + VIA_DIA / 2) / ROUTE_GRID))
        for iy in range(grid.ny):
            for ix in range(grid.nx):
                i = grid.index(ix, iy)
                if ix < m or ix > grid.nx - 1 - m or iy < m or iy > grid.ny - 1 - m:
                    self.blk[0][i] = self.blk[1][i] = 1
                if ix < mv or ix > grid.nx - 1 - mv or iy < mv or iy > grid.ny - 1 - mv:
                    self.vblk[i] = 1
        for x0, y0, x1, y1 in keepouts:
            for iy in range(grid.ny):
                for ix in range(grid.nx):
                    if x0 <= ix * ROUTE_GRID <= x1 and y0 <= iy * ROUTE_GRID <= y1:
                        i = grid.index(ix, iy)
                        self.blk[0][i] = self.blk[1][i] = 1
                        self.vblk[i] = 1
        for p in pads:
            if p["net"] == net:
                continue
            base = max(p["r"] + CLEARANCE, p["hr"] + HOLE_CLEARANCE)
            for layer in p["layers"]:
                grid.stamp_disc(self.blk[layer], p["x"], p["y"], base + width / 2)
            grid.stamp_disc(self.vblk, p["x"], p["y"], base + VIA_DIA / 2)
        for t in tracks:
            if t["net"] == net:
                continue
            grid.stamp_capsule(self.blk[t["layer"]], t["x1"], t["y1"], t["x2"], t["y2"],
                               t["w"] / 2 + CLEARANCE + width / 2)
            grid.stamp_capsule(self.vblk, t["x1"], t["y1"], t["x2"], t["y2"],
                               t["w"] / 2 + CLEARANCE + VIA_DIA / 2)
        for v in vias:
            if v["net"] == net:
                continue
            grid.stamp_disc(self.vblk, v["x"], v["y"], VIA_DIA + CLEARANCE)
            for layer in (0, 1):
                grid.stamp_disc(self.blk[layer], v["x"], v["y"], VIA_DIA / 2 + CLEARANCE + width / 2)

    def free(self, layer, idx):
        return self.blk[layer][idx] == 0

    def via_ok(self, idx):
        return self.vblk[idx] == 0


def route_net(grid, obs, pads, width):
    """Connect all pads of one net. Returns (tracks, vias) as mm tuples, or None if it fails."""
    tree = set()
    first = pads[0]
    for layer in first["layers"]:
        for idx in pad_copper_cells(grid, first):
            tree.add((layer, idx))
    remaining = list(pads[1:])
    tracks, vias = [], []
    while remaining:
        goal = {}
        for i, p in enumerate(remaining):
            for layer in p["layers"]:
                for idx in pad_copper_cells(grid, p):
                    goal.setdefault((layer, idx), i)
        centers = [(p["x"] / ROUTE_GRID, p["y"] / ROUTE_GRID) for p in remaining]

        def h(idx):
            ix, iy = grid.cell(idx)
            return min(abs(ix - cx) + abs(iy - cy) for cx, cy in centers)

        best, parent, heap = {}, {}, []
        for state in tree:
            best[state] = 0
            parent[state] = None
            heapq.heappush(heap, (h(state[1]), 0, state))
        found = None
        while heap:
            _, g, state = heapq.heappop(heap)
            if best.get(state, 1 << 30) < g:
                continue
            if state in goal:
                found = state
                break
            layer, idx = state
            ix, iy = grid.cell(idx)
            moves = []
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx_, ny_ = ix + dx, iy + dy
                if 0 <= nx_ < grid.nx and 0 <= ny_ < grid.ny:
                    moves.append((layer, grid.index(nx_, ny_), 1))
            other = 1 - layer
            moves.append((other, idx, VIA_COST))
            for nl, nidx, cost in moves:
                if nl == layer:
                    ok = (nl, nidx) in goal or obs.free(nl, nidx)
                else:
                    ok = ((nl, nidx) in goal or obs.free(nl, nidx)) and obs.free(layer, idx) \
                        and obs.via_ok(idx)
                if not ok:
                    continue
                ng = g + cost
                if ng < best.get((nl, nidx), 1 << 30):
                    best[(nl, nidx)] = ng
                    parent[(nl, nidx)] = state
                    heapq.heappush(heap, (ng + h(nidx), ng, (nl, nidx)))
        if found is None:
            return None
        path = []
        s_ = found
        while s_ is not None:
            path.append(s_)
            s_ = parent[s_]
        path.reverse()

        def xy(idx):
            ix, iy = grid.cell(idx)
            return ix * ROUTE_GRID, iy * ROUTE_GRID

        def emit(a, b):
            if a != b:
                x1, y1 = xy(a[1])
                x2, y2 = xy(b[1])
                tracks.append(dict(x1=x1, y1=y1, x2=x2, y2=y2, layer=a[0], w=width))

        # Straight runs become single segments; a layer change becomes a via.
        start = prev = path[0]
        direction = None
        for cur in path[1:]:
            if cur[0] != prev[0]:
                emit(start, prev)
                vx, vy = xy(prev[1])
                vias.append(dict(x=vx, y=vy))
                start = prev = cur
                direction = None
                continue
            d = (grid.cell(cur[1])[0] - grid.cell(prev[1])[0],
                 grid.cell(cur[1])[1] - grid.cell(prev[1])[1])
            if direction is None or d == direction:
                direction = d
                prev = cur
                continue
            emit(start, prev)
            start = prev
            direction = d
            prev = cur
        emit(start, prev)
        for state in path:
            tree.add(state)
        pad = remaining.pop(goal[found])
        for layer in pad["layers"]:
            for idx in pad_copper_cells(grid, pad):
                tree.add((layer, idx))
    return tracks, vias


# ---------------------------------------------------------------------------
# Board build
# ---------------------------------------------------------------------------

def gnd_stub(board, grid_tracks, grid_vias, gnd, fp, pad_num, width=SIG_WIDTH):
    """Give an SMD GND pad a short F.Cu stub and a via to the B.Cu pour."""
    pad = pad_by_number(fp, pad_num)
    px, py = pad.GetPosition().x / 1e6, pad.GetPosition().y / 1e6
    c = fp.GetPosition()
    cx, cy = c.x / 1e6, c.y / 1e6
    dx, dy = px - cx, py - cy
    norm = math.hypot(dx, dy) or 1.0
    vx, vy = px + dx / norm * 1.6, py + dy / norm * 1.6
    grid_tracks.append(dict(x1=px, y1=py, x2=vx, y2=vy, layer=0, w=width, net="GND"))
    grid_vias.append(dict(x=vx, y=vy, net="GND"))


def build(spec, out_dir):
    board = pcbnew.BOARD()
    w, h = spec["w"], spec["h"]
    add_edge(board, w, h)
    footprints = {}
    for p in spec["parts"]:
        footprints[p["ref"]] = place(board, p)
        if p["lib"] == "MountingHole":
            footprints[p["ref"]].Reference().SetVisible(False)

    # Nets: create them and assign each pad.
    for name, pins in spec["nets"].items():
        net = get_net(board, name)
        for ref, number in pins:
            pad_by_number(footprints[ref], number).SetNet(net)

    gnd = get_net(board, "GND")
    tracks, vias = [], []
    for ref in ("C3", "C4"):
        gnd_stub(board, tracks, vias, gnd, footprints[ref], 2)

    # Snapshot all pads for the router.
    all_pads = []
    for fp in footprints.values():
        for pad in fp.Pads():
            layers = [0, 1]
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                layers = [0] if pad.GetLayer() == pcbnew.F_Cu else [1]
            pos = pad.GetPosition()
            hx, hy, ellipse = pad_half_size(pad)
            all_pads.append(dict(ref=fp.GetReferenceAsString(), num=pad.GetNumber(),
                                 x=pos.x / 1e6, y=pos.y / 1e6, r=pad_radius(pad),
                                 hx=hx, hy=hy, ellipse=ellipse,
                                 hr=pad_drill_radius(pad), layers=layers,
                                 net=pad.GetNetname(), pad=pad))

    grid = Grid(w, h)
    keepouts = [ANTENNA_KEEPOUT]
    add_keepout(board, *ANTENNA_KEEPOUT)

    # Routing order matters on a single copper layer: the crowded LR22 nets go first.
    # (net, width, may use B.Cu). B.Cu is otherwise the GND pour, so only +5V may cross it.
    routes = [("P1_DR", SIG_WIDTH, False), ("P1_DATA", SIG_WIDTH, False),
              ("LR_RXD", SIG_WIDTH, False), ("LR_TXD", SIG_WIDTH, False),
              ("LR_AUX", SIG_WIDTH, False), ("+5V", PWR_WIDTH, True),
              ("+3V3", SIG_WIDTH, False), ("P1_DATA", SIG_WIDTH, False),
              ("P1_DR", SIG_WIDTH, False)]
    failed = []
    for name, width, back_ok in routes:
        if name not in spec["nets"]:
            continue
        pads = [p for p in all_pads if p["net"] == name]
        if len(pads) < 2:
            continue
        obs = Obstacles(grid, name, width, all_pads, tracks, vias, keepouts)
        if not back_ok:
            # Keep B.Cu free of signal tracks so the GND pour stays in one piece.
            obs.blk[1] = bytearray(b"") * len(obs.blk[1])
        result = route_net(grid, obs, pads, width)
        if result is None:
            failed.append(name)
            print(f"  ROUTE FAILED: {name}")
            continue
        new_tracks, new_vias = result
        for t in new_tracks:
            t["net"] = name
            tracks.append(t)
        for v in new_vias:
            v["net"] = name
            vias.append(v)
        print(f"  routed {name}: {len(new_tracks)} segments, {len(new_vias)} vias")

    # Write routed copper into the board.
    for t in tracks:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(vec(t["x1"], t["y1"]))
        tr.SetEnd(vec(t["x2"], t["y2"]))
        tr.SetWidth(mm(t["w"]))
        tr.SetLayer(pcbnew.F_Cu if t["layer"] == 0 else pcbnew.B_Cu)
        tr.SetNet(get_net(board, t["net"]))
        board.Add(tr)
    for v in vias:
        via = pcbnew.PCB_VIA(board)
        via.SetViaType(pcbnew.VIATYPE_THROUGH)
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetPosition(vec(v["x"], v["y"]))
        via.SetWidth(mm(VIA_DIA))
        via.SetDrill(mm(VIA_DRILL))
        via.SetNet(get_net(board, v["net"]))
        board.Add(via)

    gnd_zone = add_gnd_pour(board, w, h, gnd)
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    print(f"  GND pour filled: {zone_filled(board, gnd_zone)}")
    add_text(board, spec["title"], 45.0, 4.5)

    path = os.path.join(out_dir, spec["name"] + ".kicad_pcb")
    board.Save(path)
    print(f"wrote {path}" + (f" (UNROUTED: {', '.join(failed)})" if failed else ""))
    return spec


def write_bom(spec, out_dir):
    groups = {}
    for p in spec["parts"]:
        if p["lib"] == "MountingHole":
            continue
        key = (p["value"], p["fp"], p["desc"])
        groups.setdefault(key, []).append(p["ref"])
    path = os.path.join(out_dir, "bom.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Designator", "Qty", "Value", "Footprint", "Description",
                         "Manufacturer part number", "Supplier part number"])
        for (value, fp, desc), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
            writer.writerow([", ".join(sorted(refs)), len(refs), value, fp, desc, "", ""])
    print(f"wrote {path}")


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "hardware"
    for spec, folder in ((transmitter_spec(), "transmitter"), (receiver_spec(), "receiver")):
        out_dir = os.path.join(root, folder)
        os.makedirs(out_dir, exist_ok=True)
        print(f"== {spec['name']} ==")
        build(spec, out_dir)
        write_bom(spec, out_dir)


if __name__ == "__main__":
    main()
