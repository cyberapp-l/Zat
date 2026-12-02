"""Autodesk Fusion script: base and lid for the P1 LoRa transmitter and receiver boards.

Run it in Fusion: Utilities > Scripts and Add-Ins > Scripts > "+" > choose this file > Run.
It creates one design per board, with components "Base" and "Lid", and exports each
component as an STL to hardware/case/stl/.

All dimensions are in mm and follow the board layouts in hardware/tools/generate_pcb.py.
Board coordinates: origin at the board's lower-left corner, x to the right, y up.
Fusion's API works in cm internally, so every length goes through cm().
"""

import os
import traceback

import adsk.core
import adsk.fusion

STL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stl")

# Shared case parameters (mm)
BOARD_T = 1.6          # PCB thickness
FLOOR = 2.5            # base floor thickness
WALL = 4.0             # wall thickness (4 mm so the lid screws can sit in the walls)
MARGIN = 1.5           # board edge to inner wall
POST_H = 6.0           # floor to board underside (standoffs)
POST_D = 6.0           # standoff diameter
ABOVE_BOARD = 22.0     # inner headroom above the board (DevKit, LR22, electrolytic)
LID_T = 2.5            # lid plate thickness
LIP_H = 2.5            # lid lip depth (sits inside the walls)
PILOT_D = 2.5          # M3 self-tapping pilot
CLEAR_D = 3.4          # M3 clearance through the lid
MOUNT_HOLE = 3.2       # PCB mounting holes (M3)
ANTENNA_D = 8.0        # antenna hole in the side wall
PREVIEW = True         # also build a non-exported reference model of the PCB and sockets
SOCKET_H = 8.5         # socket height above the board
ESP_ROW_GAP = 22.86       # generic 38-pin DevKit header spacing, same as generate_pcb.py
ESP_ROW_Y = (12.0, 12.0 + ESP_ROW_GAP)
ESP_X0 = 5.0
# LR22 socket (7 pins along x) and the module on it, same as hardware/tools/generate_pcb.py.
LR22_X, LR22_Y = 55.0, 40.0
ANT_X = LR22_X + 3 * 2.54      # SMA antenna sits over the middle pin
ANT_Z = FLOOR + POST_H + BOARD_T + SOCKET_H + 2.0   # SMA axis, height of the module

BOARDS = [
    dict(
        name="P1LoRa Transmitter",
        slug="transmitter",
        w=100.0,
        h=50.0,
        right_margin=0.5,          # the RJ12 jack front sits near the board edge
        # Antenna hole through a side wall, centred on the LR22 socket x, 6 mm above the board.
        antenna=dict(side="bottom", pos=ANT_X, z=ANT_Z),
        # Openings are cut through the walls. side: "left" "right" "top" "bottom"
        openings=[dict(side="right", a=22.0, b=36.0, z0=-1.0, z1=9.0)],   # RJ12 jack
    ),
    dict(
        name="P1LoRa Receiver",
        slug="receiver",
        w=80.0,
        h=50.0,
        right_margin=MARGIN,
        # Antenna hole through a side wall, centred on the LR22 socket x, 6 mm above the board.
        antenna=dict(side="bottom", pos=ANT_X, z=ANT_Z),
        # USB cable hole in the right wall. The DevKit's USB port is at its VIN end (right),
        # centred on the socket rows (y = 23.4), about 11 mm above the board.
        # The 2-pin terminal J5 is not used in this case.
        openings=[dict(side="right", a=15.4, b=31.4, z0=8.0, z1=15.5)],
    ),
]


def cm(value_mm):
    return value_mm / 10.0


def new_component(root, name):
    occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    occ.component.name = name
    return occ.component


def plane_at(comp, z):
    planes = comp.constructionPlanes
    plane_in = planes.createInput()
    plane_in.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(cm(z)))
    return planes.add(plane_in)


def sketch_rect(comp, z, x0, y0, x1, y1):
    sk = comp.sketches.add(plane_at(comp, z))
    sk.sketchCurves.sketchLines.addTwoPointRectangle(
        adsk.core.Point3D.create(cm(x0), cm(y0), 0),
        adsk.core.Point3D.create(cm(x1), cm(y1), 0))
    return sk


def sketch_circles(comp, z, points, d):
    sk = comp.sketches.add(plane_at(comp, z))
    for x, y in points:
        sk.sketchCurves.sketchCircles.addByCenterRadius(
            adsk.core.Point3D.create(cm(x), cm(y), 0), cm(d / 2.0))
    return sk


def extrude_all(comp, sk, z0, z1, operation):
    """Extrude every closed profile of a sketch from z0 up to z1."""
    dist = adsk.core.ValueInput.createByReal(cm(z1 - z0))
    for i in range(sk.profiles.count):
        comp.features.extrudeFeatures.addSimple(sk.profiles.item(i), dist, operation)


def box(comp, x0, y0, z0, x1, y1, z1, operation):
    extrude_all(comp, sketch_rect(comp, z0, x0, y0, x1, y1), z0, z1, operation)


def inset(rect, d):
    x0, y0, x1, y1 = rect
    return (x0 + d, y0 + d, x1 - d, y1 - d)


def screw_points(b):
    """Lid screw positions in the walls, skipping any that fall inside an opening."""
    w, h = b["w"], b["h"]
    x0, y0, x1, y1 = inner_rect(b)
    pts = []
    for y in (0.2 * h, 0.8 * h):
        pts.append((x0 - WALL / 2.0, y, "left"))
        pts.append((x1 + WALL / 2.0, y, "right"))
    for x in (0.25 * w, 0.75 * w):
        pts.append((x, y0 - WALL / 2.0, "bottom"))
        pts.append((x, y1 + WALL / 2.0, "top"))
    keep = []
    ant = b["antenna"]
    for x, y, side in pts:
        blocked = False
        for op in b["openings"]:
            if op["side"] != side:
                continue
            pos = y if side in ("left", "right") else x
            if op["a"] - 4.0 <= pos <= op["b"] + 4.0:
                blocked = True
        if ant["side"] == side:
            pos = y if side in ("left", "right") else x
            if abs(pos - ant["pos"]) < ANTENNA_D / 2 + 4.0:
                blocked = True
        if not blocked:
            keep.append((x, y))
    return keep


def inner_rect(b):
    return (-MARGIN, -MARGIN, b["w"] + b["right_margin"], b["h"] + MARGIN)


def outer_rect(b):
    x0, y0, x1, y1 = inner_rect(b)
    return (x0 - WALL, y0 - WALL, x1 + WALL, y1 + WALL)


def board_top_z():
    return FLOOR + POST_H + BOARD_T


def ceiling_z():
    return board_top_z() + ABOVE_BOARD


def mount_points(b):
    w, h = b["w"], b["h"]
    return [(4.0, 4.0), (w - 4.0, 4.0), (4.0, h - 4.0), (w - 4.0, h - 4.0)]


def build_base(root, b):
    comp = new_component(root, "Base")
    z_top = ceiling_z()
    ox0, oy0, ox1, oy1 = outer_rect(b)
    ix0, iy0, ix1, iy1 = inner_rect(b)

    # Solid outer block, then hollow it out above the floor.
    extrude_all(comp, sketch_rect(comp, 0, ox0, oy0, ox1, oy1), 0, z_top,
                adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    box(comp, ix0, iy0, FLOOR, ix1, iy1, z_top + 1.0,
        adsk.fusion.FeatureOperations.CutFeatureOperation)

    # Standoffs under the board, with pilot holes for the board screws.
    join = adsk.fusion.FeatureOperations.JoinFeatureOperation
    cut = adsk.fusion.FeatureOperations.CutFeatureOperation
    extrude_all(comp, sketch_circles(comp, FLOOR, mount_points(b), POST_D),
                FLOOR, FLOOR + POST_H, join)
    extrude_all(comp, sketch_circles(comp, FLOOR, mount_points(b), PILOT_D),
                FLOOR, FLOOR + POST_H, cut)

    # Pilot holes in the walls for the lid screws.
    wall_pts = [(x, y) for x, y in screw_points(b)]
    extrude_all(comp, sketch_circles(comp, z_top - 8.0, wall_pts, PILOT_D),
                z_top - 8.0, z_top + 0.1, cut)

    # Openings through the walls (RJ12 jack, terminal, ...).
    for op in b["openings"]:
        if op["side"] == "right":
            box(comp, ix1 - 0.5, op["a"], board_top_z() + op["z0"],
                ox1 + 0.5, op["b"], board_top_z() + op["z1"], cut)
        elif op["side"] == "left":
            box(comp, ox0 - 0.5, op["a"], board_top_z() + op["z0"],
                ix0 + 0.5, op["b"], board_top_z() + op["z1"], cut)
        elif op["side"] == "top":
            box(comp, op["a"], iy1 - 0.5, board_top_z() + op["z0"],
                op["b"], oy1 + 0.5, board_top_z() + op["z1"], cut)
        elif op["side"] == "bottom":
            box(comp, op["a"], oy0 - 0.5, board_top_z() + op["z0"],
                op["b"], iy0 + 0.5, board_top_z() + op["z1"], cut)

    antenna_hole(comp, b)
    return comp


def antenna_hole(comp, b):
    """Round hole through one side wall, cut with a cylinder (no sketch plane needed)."""
    ant = b["antenna"]
    ox0, oy0, ox1, oy1 = outer_rect(b)
    ix0, iy0, ix1, iy1 = inner_rect(b)
    p, z = ant["pos"], ant["z"]
    # Hole axis runs across the wall. Sketch a circle on a plane through the wall's middle
    # and cut it symmetrically, long enough to pass through the whole wall.
    # The circle lies in a plane through the wall's middle. The hole is cut symmetrically
    # along the plane normal, long enough to pass through the whole wall.
    if ant["side"] in ("bottom", "top"):
        wall_mid = (oy0 + iy0) / 2.0 if ant["side"] == "bottom" else (iy1 + oy1) / 2.0
        wall_len = abs(iy0 - oy0) + 2.0
        plane = xz_plane_at(comp, wall_mid)
        world = (p, wall_mid, z)
    else:
        wall_mid = (ox0 + ix0) / 2.0 if ant["side"] == "left" else (ix1 + ox1) / 2.0
        wall_len = abs(ix0 - ox0) + 2.0
        plane = yz_plane_at(comp, wall_mid)
        world = (wall_mid, p, z)
    sk = comp.sketches.add(plane)
    # Convert the world point into sketch coordinates, so the axis directions don't matter.
    vec = sk.origin.vectorTo(adsk.core.Point3D.create(*[cm(v) for v in world]))
    u = sk.xDirection.dotProduct(vec)
    v = sk.yDirection.dotProduct(vec)
    sk.sketchCurves.sketchCircles.addByCenterRadius(
        adsk.core.Point3D.create(u, v, 0), cm(ANTENNA_D / 2.0))
    ext_in = comp.features.extrudeFeatures.createInput(
        sk.profiles.item(0), adsk.fusion.FeatureOperations.CutFeatureOperation)
    ext_in.setSymmetricExtent(adsk.core.ValueInput.createByReal(cm(wall_len)), True)
    comp.features.extrudeFeatures.add(ext_in)


def xz_plane_at(comp, y_mm):
    """Plane parallel to XZ at world y = y_mm."""
    return offset_plane(comp, comp.xZConstructionPlane, y_mm, lambda pt: pt.y)


def yz_plane_at(comp, x_mm):
    """Plane parallel to YZ at world x = x_mm."""
    return offset_plane(comp, comp.yZConstructionPlane, x_mm, lambda pt: pt.x)


def offset_plane(comp, base_plane, value_mm, coord):
    """Offset a base plane so it passes through the wanted world coordinate.

    The offset direction depends on the base plane's normal, so try +value first and
    use -value if the plane lands on the wrong side.
    """
    planes = comp.constructionPlanes
    for sign in (1.0, -1.0):
        pin = planes.createInput()
        pin.setByOffset(base_plane, adsk.core.ValueInput.createByReal(sign * cm(value_mm)))
        plane = planes.add(pin)
        if abs(coord(plane.geometry.origin) - cm(value_mm)) < 1e-6:
            return plane
    raise RuntimeError("could not place a plane at %.2f mm" % value_mm)


def build_lid(root, b):
    comp = new_component(root, "Lid")
    join = adsk.fusion.FeatureOperations.JoinFeatureOperation
    cut = adsk.fusion.FeatureOperations.CutFeatureOperation
    z_top = ceiling_z()
    ox0, oy0, ox1, oy1 = outer_rect(b)
    ix0, iy0, ix1, iy1 = inner_rect(b)

    # Plate over the walls, with a lip that sits just inside them.
    extrude_all(comp, sketch_rect(comp, z_top, ox0, oy0, ox1, oy1),
                z_top, z_top + LID_T,
                adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    lip_out = inset((ix0, iy0, ix1, iy1), 0.2)
    lip_in = inset((ix0, iy0, ix1, iy1), 1.8)
    extrude_all(comp, sketch_rect(comp, z_top - LIP_H, *lip_out),
                z_top - LIP_H, z_top, join)
    box(comp, lip_in[0], lip_in[1], z_top - LIP_H - 0.1, lip_in[2], lip_in[3], z_top - 0.1, cut)

    # Screw clearance holes (the antenna hole is in the base wall).
    extrude_all(comp, sketch_circles(comp, z_top, screw_points(b), CLEAR_D),
                z_top - 0.1, z_top + LID_T + 0.1, cut)
    return comp


def build_preview(root, b):
    """Reference model of the PCB, sockets and DevKit, to check the fit. Not exported."""
    comp = new_component(root, "Preview (not exported)")
    new = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    join = adsk.fusion.FeatureOperations.JoinFeatureOperation
    zb = FLOOR + POST_H                       # board underside
    zt = zb + BOARD_T                         # board top
    extrude_all(comp, sketch_rect(comp, zb, 0, 0, b["w"], b["h"]), zb, zt, new)

    # ESP32 socket rows: 19 pins at 2.54 mm, rows 22.86 mm apart (matches generate_pcb.py).
    for y in ESP_ROW_Y:
        extrude_all(comp, sketch_rect(comp, zt, ESP_X0 - 1.27, y - 1.27,
                                      ESP_X0 + 18 * 2.54 + 1.27, y + 1.27),
                    zt, zt + SOCKET_H, join)
    # LR22 socket: 7 pins along x.
    extrude_all(comp, sketch_rect(comp, zt, LR22_X - 1.27, LR22_Y - 1.27,
                                  LR22_X + 6 * 2.54 + 1.27, LR22_Y + 1.27),
                zt, zt + SOCKET_H, join)
    # LR02/LR22 module (36 x 16.5 x 4 mm) on the socket, body toward the bottom wall.
    extrude_all(comp, sketch_rect(comp, zt + SOCKET_H, LR22_X - 0.6, LR22_Y - 36.0,
                                  LR22_X - 0.6 + 16.5, LR22_Y),
                zt + SOCKET_H, zt + SOCKET_H + 4.0, join)
    # DevKit board resting on the ESP sockets (approximate 55 x 28 x 1.6 mm).
    extrude_all(comp, sketch_rect(comp, zt + SOCKET_H, ESP_X0 - 1.5, ESP_ROW_Y[0] - 2.5,
                                  ESP_X0 + 18 * 2.54 + 4.5, ESP_ROW_Y[1] + 2.5),
                zt + SOCKET_H, zt + SOCKET_H + 1.6, join)


def export_stl(design, comp, path):
    export_mgr = design.exportManager
    options = export_mgr.createSTLExportOptions(comp, path)
    export_mgr.execute(options)


def build_case(app, b):
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(doc.products.itemByProductType("DesignProductType"))
    root = design.rootComponent
    base = build_base(root, b)
    lid = build_lid(root, b)
    if PREVIEW:
        build_preview(root, b)
    os.makedirs(STL_DIR, exist_ok=True)
    export_stl(design, base, os.path.join(STL_DIR, b["slug"] + "-base.stl"))
    export_stl(design, lid, os.path.join(STL_DIR, b["slug"] + "-lid.stl"))


def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        for b in BOARDS:
            build_case(app, b)
        ui.messageBox("Cases built and exported to " + os.path.normpath(STL_DIR))
    except Exception:
        if ui:
            ui.messageBox("Case build failed:\n" + traceback.format_exc())
