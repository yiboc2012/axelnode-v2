"""Build a clean solid model of the folding cart from dimensions measured off the mesh scans.

Run headless:
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd cad/build_kart_model.py

Change dimensions in `DIMS` below and re-run; the model is regenerated from scratch.
The original kart_model.FCStd is never written to; the scan reference step only reads
the mesh data out of its zip.

Model frame (mm): origin on the ground at the centre of the cart.
    +X forward (handle end), +Y left, +Z up.

Environment overrides:
    KART_OUT_DIR    where to write kart_model_clean.FCStd / .step (default: project folder)
    KART_DUMP_DIR   also dump each part as a tessellated .npz (used for scan comparison)
    KART_NO_SCANS   set to skip embedding the aligned scan reference meshes
    KART_IMPORT_ONLY  define dimensions and builders only; build nothing
"""
import json
import math
import os
import tempfile
import zipfile

import FreeCAD as App
import Part
from FreeCAD import Placement, Rotation, Vector as V

# The project folder is the one holding cad/. Scripts that exec this file pass __file__.
PROJECT = os.environ.get("KART_PROJECT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DOC = os.path.join(PROJECT, "kart_model.FCStd")
OUT_DIR = os.environ.get("KART_OUT_DIR", PROJECT)
DUMP_DIR = os.environ.get("KART_DUMP_DIR")
# Scan label -> mesh file inside kart_model.FCStd (see its Document.xml).
SCAN_MEMBERS = {"10_8_2026": "MeshKernel2.bms", "10_8_2026-2": "MeshKernel1.bms"}

# name: (value mm, how it was obtained, note)
#   tape     = measured on the real cart with a tape (2026-11-19 measuring sheet)
#   scan     = measured from a mesh section/slab
#   photo    = estimated from the photos, scaled against scanned parts
#   assumed  = not visible in any source: filled in by symmetry or judgement
DIMS = {
    # wheels
    "wheel_r":          (98.0,  "scan",    "OD section ~190-199 in 10_8_2026-2"),
    "wheel_w":          (48.0,  "scan",    "tread width, 10_8_2026-2 underside view"),
    "wheel_y":          (242.7, "tape",    "533.4 over the front tyres, less one tread width"),
    "rim_r":            (76.0,  "photo",   "tyre/rim boundary, ratio from photos"),
    # front caster
    "fork_drop":        (122.5, "tape",    "rear fork; rear photo gives ~125, same part front and rear"),
    "front_trail":      (38.1,  "tape",    "1.5 in, measured three times"),
    "fork_plate_x":     (61.0,  "scan",    "plate length along trail, 10_15_2026-2"),
    "fork_outer_y":     (69.0,  "scan",    "across cheeks, 10_15_2026-2"),
    "fork_t":           (3.0,   "photo",   "sheet thickness; scan reads thick from noise"),
    "boss_r":           (18.0,  "photo",   "axle boss radius"),
    "stem_d":           (14.0,  "photo",   "stem diameter"),
    "stem_len":         (60.0,  "photo",   "fork plate to top of stem head; stays inside the corner block"),
    "front_stem_in":    (13.0,  "scan",    "front stem axis, inside the front end"),
    # rear caster
    "rear_axle_in":     (100.0, "photo",   "rear tyre flush with the rear end, rear wheel photo"),
    "rear_trail":       (38.1,  "tape",    "1.5 in; rear wheels are fixed, axle inward of the mount"),
    # body
    "rim_z":            (556.5, "tape",    "571.5 floor to top of rim binding"),
    "base_z":           (246.0, "scan",    "base rail centre, section at v=-0.10"),
    "rail_y":           (248.5, "tape",    "527.05 over the rim binding"),
    "post_in":          (15.0,  "scan",    "corner post axis, inside each end"),
    "body_x":           (466.7, "tape",    "half of 933.4 (36.75 in) overall; scans read 856"),
    "rim_d":            (25.0,  "scan",    "rim rail diameter"),
    "post_d":           (22.0,  "scan",    "post diameter, photo 4 vs screw head"),
    "diag_d":           (16.0,  "scan",    "side scissor diameter"),
    "diag_y":           (260.5, "scan",    "scissor plane, rail_y + 12 (scan offset)"),
    # base ladder
    "ladder_y":         (219.5, "scan",    "long floor rails, rail_y - 29 (scan offset)"),
    "ladder_d":         (16.0,  "scan",    "long floor rail diameter"),
    "cross_d":          (14.0,  "scan",    "floor cross members"),
    "stringer_y":       (72.0,  "scan",    "floor stringers"),
    "stringer_d":       (12.0,  "scan",    "floor stringer diameter"),
    "front_base_in":    (5.0,   "scan",    "front base cross rail, inside the front end"),
    "rear_base_in":     (11.0,  "scan",    "rear base cross rail, inside the rear end"),
    "base_rail_d":      (25.0,  "scan",    "rear base cross rail (round; not measured)"),
    "front_rail_w":     (16.6,  "tape",    "front base cross tube, front to back (rectangular)"),
    "front_rail_h":     (31.3,  "tape",    "front base cross tube, height (stands tall)"),
    "midbar_z":         (235.0, "scan",    "centre fold bar"),
    "midbar_d":         (30.0,  "scan",    "centre fold bar diameter"),
    "midbar_y":         (256.5, "scan",    "centre fold bar half length, rail_y + 8"),
    # fabric
    "liner_in":         (30.0,  "scan",    "end panels inside each end; real fabric sags ~10 more"),
    "liner_y":          (244.5, "scan",    "side panels, rail_y - 4"),
    "liner_floor_z":    (256.0, "scan",    "floor"),
    "liner_t":          (1.5,   "assumed", "each of the outer and inner layers"),
    # side scissors, rear end and rear lock
    "front_diag_rim":   (184.15, "tape",   "front cap end to front diagonal's rim pivot"),
    "rear_diag_rim":    (209.55, "tape",   "rear cap end to rear diagonal's rim pivot"),
    "rear_brace_hinge_y": (77.0, "photo",  "rear X-brace top hinge discs, rear photo"),
    "rear_lock_rod_z":  (138.0, "photo",   "lock bar between rear wheels, ~40 above axle"),
    "rear_pedal_x":     (150.0, "scan",    "centre lock pedal length; box seen in 10_8_2026-2"),
    "rear_pedal_y":     (155.0, "scan",    "centre lock pedal width"),
    "rear_pedal_z":     (97.0,  "scan",    "centre lock pedal height, Z 108-205"),
    # handle
    "hub_out":          (2.0,   "scan",    "handle axis, just outside the front end"),
    "hub_z":            (432.0, "scan",    "hub centre; 10_8_2026 end view"),
    "handle_d":         (25.0,  "scan",    "handle tube"),
    "handle_top_z":     (780.0, "scan",    "tube top / grip start, 320 above hub"),
    "grip_top_z":       (945.0, "scan",    "grip end, 10_8_2026-2 handle extended"),
    "grip_w":           (165.0, "scan",    "grip width"),
    "grip_d":           (22.0,  "assumed", "scan fills the loop, so D-ring opening is assumed"),
}
D = {k: v[0] for k, v in DIMS.items()}

# Lengthwise layout. Parts near an end are placed by their distance from that end. The
# middle of the frame (scissor crossings, floor ladder) stretches from the 856 mm the
# scans showed to the taped length.
L2 = D["body_x"]
SX = L2 / 428.0
D.update({
    "front_stem_x": L2 - D["front_stem_in"],
    "rear_stem_x": -L2 + D["rear_axle_in"] - D["rear_trail"],
    "post_x": L2 - D["post_in"],
    "front_base_x": L2 - D["front_base_in"],
    "rear_base_x": -(L2 - D["rear_base_in"]),
    "liner_x": L2 - D["liner_in"],
    "hub_x": L2 + D["hub_out"],
})

COLORS = {
    "steel":   (0.40, 0.41, 0.43),
    "zinc":    (0.76, 0.77, 0.79),
    "black":   (0.06, 0.06, 0.07),
    "orange":  (1.00, 0.45, 0.05),
    "tyre":    (0.09, 0.09, 0.09),
    "rim":     (0.13, 0.13, 0.14),
    "hubcap":  (0.82, 0.82, 0.80),
    "beige":   (0.74, 0.68, 0.57),
    "grey":    (0.52, 0.53, 0.54),
    "cream":   (0.93, 0.88, 0.76),
}


# --- geometry helpers --------------------------------------------------------------

def tube(a, b, d):
    a, b = V(*a), V(*b)
    return Part.makeCylinder(d / 2.0, (b - a).Length, a, b - a)


def box(x0, x1, y0, y1, z0, z1, r=0.0):
    s = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))
    return s.makeFillet(r, s.Edges) if r > 0 else s


def prism_xz(points, y0, y1):
    """Extrude a closed polygon given in (x, z) along Y from y0 to y1."""
    pts = [V(x, y0, z) for x, z in points]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.extrude(V(0, y1 - y0, 0))


def revolve_about_y(profile, center=(0, 0, 0)):
    """Revolve a closed (r, y) polygon about the Y axis through center."""
    cx, cy, cz = center
    pts = [V(cx + r, cy + y, cz) for r, y in profile]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.revolve(V(cx, cy, cz), V(0, 1, 0), 360)


def revolve_about_z(profile):
    """Revolve a closed (r, z) polygon about the Z axis."""
    pts = [V(r, 0, z) for r, z in profile]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.revolve(V(0, 0, 0), V(0, 0, 1), 360)


def fuse_all(shapes):
    result = shapes[0]
    if len(shapes) > 1:
        result = result.multiFuse(shapes[1:])
    return result.removeSplitter()


def compound(shapes):
    return Part.makeCompound(shapes)


def hex_prism(center, axis_y_sign, across_flats, height):
    """Hex head/nut on the Y axis, starting at center and going toward axis_y_sign."""
    cx, cy, cz = center
    r = across_flats / 2.0 / math.cos(math.radians(30))
    pts = [V(cx + r * math.cos(math.radians(60 * i)), cy,
             cz + r * math.sin(math.radians(60 * i))) for i in range(6)]
    face = Part.Face(Part.makePolygon(pts + [pts[0]]))
    return face.extrude(V(0, axis_y_sign * height, 0))


def tangent_point(p, c, r, side):
    """Tangent point on circle (c, r) as seen from external point p, in (x, z)."""
    dx, dz = c[0] - p[0], c[1] - p[1]
    d = math.hypot(dx, dz)
    base = math.atan2(dz, dx)
    off = math.asin(r / d)
    ang = base + side * off
    length = math.sqrt(d * d - r * r)
    return (p[0] + length * math.cos(ang), p[1] + length * math.sin(ang))


def intersect_2d(a, b, c, d):
    """Intersection of segments ab and cd treated as infinite lines, in (x, z)."""
    x1, y1, x2, y2, x3, y3, x4, y4 = *a, *b, *c, *d
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


# --- casters -----------------------------------------------------------------------
# Local frame: origin on the stem axis at the top of the fork plate, axle at
# (trail, 0, -fork_drop). Hubcap faces +Y; right-hand casters are mirrored.

def make_wheel(axle):
    ax, _, az = axle
    r = D["wheel_r"]
    rim_r = D["rim_r"]
    # Tyre: a ribbed tread section, revolved. Grooves are circumferential only.
    tyre = revolve_about_y([
        (rim_r, -21), (r - 10, -24), (r - 5, -23), (r - 1.5, -18), (r - 1.5, -14),
        (r, -13), (r, -7), (r - 2, -6), (r - 2, -3), (r, -2), (r, 2), (r - 2, 3),
        (r - 2, 6), (r, 7), (r, 13), (r - 1.5, 14), (r - 1.5, 18), (r - 5, 23),
        (r - 10, 24), (rim_r, 21)], axle)

    # Rim: hoop + dish + hub + 16 radial ribs on the inboard side (photo 1).
    hoop = revolve_about_y([(rim_r - 6, -22), (rim_r, -22), (rim_r, 20), (rim_r - 6, 20)], axle)
    dish = revolve_about_y([(16, 6), (rim_r - 5, 6), (rim_r - 5, 10), (16, 10)], axle)
    hub = revolve_about_y([(4.2, -16), (18, -16), (18, 16), (4.2, 16)], axle)
    ribs = []
    rib_len = rim_r - 5 - 16
    for i in range(16):
        rib = Part.makeBox(rib_len, 24, 3, V(16, -18, -1.5))
        rib.rotate(V(0, 0, 0), V(0, 1, 0), 22.5 * i)
        rib.translate(V(ax, 0, az))
        ribs.append(rib)
    rim = fuse_all([hoop, dish, hub] + ribs)

    # Hubcap: shallow cone with three triangular windows and three slits (photo 3).
    cap = revolve_about_y([(4.2, 20.5), (rim_r - 2, 16.5), (rim_r - 2, 19.5),
                           (34, 24.5), (4.2, 24.5)], axle)
    cuts = []
    for i in range(3):
        tri = prism_xz([(ax + 36, az - 16), (ax + 66, az - 28), (ax + 66, az + 12)], 10, 30)
        slit = prism_xz([(ax + 42, az + 5), (ax + 68, az + 2), (ax + 68, az + 6), (ax + 42, az + 9)], 10, 30)
        for tool, off in ((tri, 0), (slit, 60)):
            t = tool.copy()
            t.rotate(V(ax, 0, az), V(0, 1, 0), 120 * i + off)
            cuts.append(t)
    cap = cap.cut(compound(cuts))
    return tyre, rim, cap


def make_fork(trail, with_rib=True):
    """U-shaped sheet fork: top plate plus two tapered cheeks with a pressed rib."""
    drop = D["fork_drop"]
    half_x = D["fork_plate_x"] / 2.0
    outer = D["fork_outer_y"] / 2.0
    t = D["fork_t"]
    boss = D["boss_r"]
    axle = (trail, -drop)
    top_front = (half_x, 0)
    top_rear = (-half_x, 0)
    kink = (-half_x + 6, -36)
    # Taper from the plate corners to tangents on the axle boss.
    t_front = tangent_point(top_front, axle, boss, 1)
    t_rear = tangent_point(kink, axle, boss, -1)
    outline = [top_front, top_rear, kink, t_rear, t_front]

    def cheek(y0, y1):
        body = prism_xz(outline, y0, y1)
        round_end = Part.makeCylinder(boss, y1 - y0, V(axle[0], y0, axle[1]), V(0, 1, 0))
        return body.fuse(round_end).removeSplitter()

    parts = [cheek(outer - t, outer), cheek(-outer, -outer + t),
             box(-half_x, half_x, -outer, outer, -t, 0)]

    if with_rib:
        # Teardrop pressing on the outer face of each cheek.
        ax, az = axle
        hi = (trail * 0.15, -26.0)
        lo = (ax + (hi[0] - ax) * 0.3, az + (hi[1] - az) * 0.3)
        r_hi, r_lo = 17.0, 7.0
        nx, nz = hi[0] - lo[0], hi[1] - lo[1]
        n = math.hypot(nx, nz)
        px, pz = -nz / n, nx / n
        rib_pts = [(lo[0] + px * r_lo, lo[1] + pz * r_lo), (hi[0] + px * r_hi, hi[1] + pz * r_hi),
                   (hi[0] - px * r_hi, hi[1] - pz * r_hi), (lo[0] - px * r_lo, lo[1] - pz * r_lo)]
        for y0, y1 in ((outer, outer + 1.5), (-outer - 1.5, -outer)):
            rib = prism_xz(rib_pts, y0, y1)
            rib = rib.fuse(Part.makeCylinder(r_hi, y1 - y0, V(hi[0], y0, hi[1]), V(0, 1, 0)))
            rib = rib.fuse(Part.makeCylinder(r_lo, y1 - y0, V(lo[0], y0, lo[1]), V(0, 1, 0)))
            parts.append(rib)
    return fuse_all(parts)


def make_stem():
    d = D["stem_d"] / 2.0
    L = D["stem_len"]
    return revolve_about_z([(0, 0), (13, 0), (13, 3), (d, 3), (d, L - 13), (4.5, L - 13),
                            (4.5, L - 7), (d, L - 7), (d, L - 2), (d - 2, L), (0, L)])


def make_axle_hardware(trail):
    drop = D["fork_drop"]
    outer = D["fork_outer_y"] / 2.0
    c = (trail, 0, -drop)
    bolt = tube((trail, -outer - 8, -drop), (trail, outer + 2, -drop), 8)
    head = hex_prism((trail, outer + 1.5, -drop), 1, 13, 5.5)
    nut = hex_prism((trail, -outer - 1.5, -drop), -1, 13, 7.5)
    spacer_a = revolve_about_y([(4.2, 16), (9, 16), (9, outer - D["fork_t"]), (4.2, outer - D["fork_t"])], c)
    spacer_b = revolve_about_y([(4.2, -outer + D["fork_t"]), (9, -outer + D["fork_t"]), (9, -16), (4.2, -16)], c)
    return compound([bolt, head, nut, spacer_a, spacer_b])


def make_lock(trail):
    """Lock pedal, orange release tab, brake shoe and pivot pin (photo 2)."""
    drop = D["fork_drop"]
    outer = D["fork_outer_y"] / 2.0
    # Pivot and pedal hang off the fork plate; the shoe tip is placed against the tyre.
    px, pz = trail - 85.0, -40.6
    pin = tube((px, -outer - 2, pz), (px, outer + 2, pz), 6)
    pedal = prism_xz([(px + 4, pz - 3), (px + 4, pz + 4), (trail - 122, pz - 3),
                      (trail - 122, pz - 9)], -26, 26)
    tab = prism_xz([(px + 2, pz + 3), (px + 2, pz + 9), (px - 21, pz + 6), (px - 21, pz + 1)], -18, 18)
    shoe = prism_xz([(px + 3, pz), (px - 3, pz), (trail - 90, -drop + 38), (trail - 84, -drop + 38)], -18, 18)
    return pedal, tab, shoe, pin


def make_rear_lock():
    """Lock bar between the fixed rear wheels with a centre foot pedal (rear photos)."""
    ax = D["rear_stem_x"] + D["rear_trail"]
    rz = D["rear_lock_rod_z"]
    inner = D["wheel_y"] - D["fork_outer_y"] / 2.0
    rod = tube((ax, -inner, rz), (ax, inner, rz), 10)
    bushings = compound([tube((ax, s * (inner - 14), rz), (ax, s * inner, rz), 28) for s in (1, -1)])
    lx, ly, lz = D["rear_pedal_x"] / 2, D["rear_pedal_y"] / 2, D["rear_pedal_z"]
    pedal = box(ax - lx, ax + lx, -ly, ly, 108.0, 108.0 + lz, 20)
    return rod, bushings, pedal


# --- frame -------------------------------------------------------------------------

def corner_block(x0, x1, y_sign, clevis_x=None):
    """Black moulded corner block. y_sign chooses the side of the cart."""
    y = D["rail_y"]
    z1 = 285.0
    z0 = D["wheel_r"] + D["fork_drop"] + 1.5   # sits just above the fork plate
    yc = y_sign * y
    y0, y1 = yc - 20, yc + 20
    if clevis_x is not None:
        # Front block (photo 4): shallow tail toward the rear, deep rounded nose forward.
        # The nose must stay above the fork plate, so its radius shrinks if the fork sits high.
        nose_z = 250.0
        nose_r = min(32.0, nose_z - z0)
        tail, step, nose_x = x0, x0 + 35.0, x1 - nose_r
        block = prism_xz([(tail, 238), (step, 238), (step + 8, z0), (nose_x, z0),
                          (nose_x, z1), (tail, z1)], y0, y1)
        block = block.fuse(Part.makeCylinder(nose_r, y1 - y0, V(nose_x, y0, nose_z), V(0, 1, 0)))
        block = block.removeSplitter()
    else:
        # Rear block: same section, no nose.
        block = prism_xz([(x1, 238), (x1 - 30, 238), (x1 - 38, z0), (x0, z0), (x0, z1), (x1, z1)], y0, y1)
    if clevis_x is not None:
        # Open clevis for the Y-arm, with a cross pin hole (photo 4).
        yn = y_sign * (y - 8)
        notch = box(clevis_x - 16, clevis_x + 40, yn - 12, yn + 12, 256, z1 + 5)
        hole = tube((clevis_x, yc - 25, 268), (clevis_x, yc + 25, 268), 10)
        block = block.cut(notch).cut(hole)
    return block


def make_frame():
    y = D["rail_y"]
    px = D["post_x"]
    rz = D["rim_z"]
    bz = D["base_z"]
    block_top = 285.0
    out = {}

    # Base ladder: end rails, long rails, cross members, stringers, centre fold bar.
    fx, rx = D["front_base_x"], D["rear_base_x"]
    ly, ld = D["ladder_y"], D["ladder_d"]
    fw, fh = D["front_rail_w"], D["front_rail_h"]
    members = [box(fx - fw / 2, fx + fw / 2, -y + 20, y - 20, bz - fh / 2, bz + fh / 2),
               tube((rx, -y + 20, bz), (rx, y - 20, bz), D["base_rail_d"]),
               tube((rx, ly, bz), (fx, ly, bz), ld),
               tube((rx, -ly, bz), (fx, -ly, bz), ld)]
    for x in (356.0 * SX, 88.0 * SX, -82.0 * SX, -352.0 * SX):
        members.append(tube((x, -ly, bz), (x, ly, bz), D["cross_d"]))
    sy, sd = D["stringer_y"], D["stringer_d"]
    for ys in (sy, -sy):
        members.append(tube((88.0 * SX, ys, bz), (356.0 * SX, ys, bz), sd))
        members.append(tube((-352.0 * SX, ys, bz), (-82.0 * SX, ys, bz), sd))
    out["BaseLadder"] = (fuse_all(members), "steel")
    out["CentreFoldBar"] = (tube((0, -D["midbar_y"], D["midbar_z"]),
                                 (0, D["midbar_y"], D["midbar_z"]), D["midbar_d"]), "steel")

    # End frames: posts and rim end rails. Side rim rails run between the corner caps.
    posts = []
    for x in (px, -px):
        for s in (1, -1):
            posts.append(tube((x, s * y, block_top - 2), (x, s * y, rz - 10), D["post_d"]))
    out["CornerPosts"] = (compound(posts), "steel")

    rim = [tube((-(L2 - 28), y, rz), (L2 - 28, y, rz), D["rim_d"]),
           tube((-(L2 - 28), -y, rz), (L2 - 28, -y, rz), D["rim_d"]),
           tube((px, -y + 20, rz), (px, y - 20, rz), D["rim_d"]),
           tube((-px, -y + 20, rz), (-px, y - 20, rz), D["rim_d"])]
    out["RimRails"] = (compound(rim), "steel")

    # Corner blocks, with the socket bored for the caster stem. Screws go on the outer face.
    blocks, screws, buttons = [], [], []
    for s in (1, -1):
        plate_z = D["wheel_r"] + D["fork_drop"]
        stem_hole = tube((D["front_stem_x"], s * D["wheel_y"], plate_z - 5),
                         (D["front_stem_x"], s * D["wheel_y"], 283), D["stem_d"] + 1)
        blocks.append(corner_block(L2 - 63.0, L2 + 34.0, s, clevis_x=L2 + 20.0).cut(stem_hole))
        stem_hole_r = tube((D["rear_stem_x"], s * D["wheel_y"], plate_z - 5),
                           (D["rear_stem_x"], s * D["wheel_y"], 283), D["stem_d"] + 1)
        # Rear block is longer: the rear wheel mounts ~60 in from the end (rear wheel photo).
        blocks.append(corner_block(-L2, -L2 + 95.0, s).cut(stem_hole_r))
        face = s * (y + 20)
        for x in (L2 - 48, L2 - 15, -(L2 - 48), -(L2 - 15)):
            screws.append(tube((x, face - s * 0.5, 256), (x, face + s * 2.5, 256), 9))
        for x in (px, -px):
            buttons.append(box(x - 5, x + 5, s * y + (0 if s > 0 else -13), s * y + (13 if s > 0 else 0), 305, 316, 1.5))
    out["CornerBlocks"] = (compound(blocks), "black")
    out["BlockScrews"] = (compound(screws), "zinc")
    out["FoldButtons"] = (compound(buttons), "orange")

    # Rim corner caps with a domed knob on top (IMG_2093).
    caps = []
    for x in (1, -1):
        for s in (1, -1):
            cx0, cx1 = sorted((x * (L2 - 40), x * L2))
            cy0, cy1 = sorted((s * (y - 18), s * (y + 20)))
            cap = box(cx0, cx1, cy0, cy1, rz - 22, rz + 12, 7)
            knob = Part.makeSphere(13, V(x * (L2 - 18), s * (y + 1), rz + 10))
            caps.append(fuse_all([cap, knob]))
    out["RimCornerCaps"] = (compound(caps), "black")

    # Side scissors. Each side has two X's, measured from 10_8_2026-2 and rescaled
    # so their upper ends meet the rim at its in-use height.
    d1 = ((L2 - 23, 253.0), (25.0 * SX, 498.0))     # front corner -> rim fold
    # The two diagonals that run from the base fold up to the rim end where the tape put
    # their rim pivots, just under the rail.
    pivot_z = rz - D["rim_d"] / 2 - 8
    d2 = ((0.0, 235.0), (D["body_x"] - D["front_diag_rim"], pivot_z))    # base fold -> rim, front
    d3 = ((-(L2 - 43), 236.0), (-30.0 * SX, 512.0))                      # rear corner -> rim fold
    d4 = ((0.0, 235.0), (-D["body_x"] + D["rear_diag_rim"], pivot_z))   # base fold -> rim, rear
    pivots = [intersect_2d(*d1, *d2), intersect_2d(*d3, *d4)]
    dy, dd = D["diag_y"], D["diag_d"]
    diags, hardware = [], []
    for s in (1, -1):
        yy = s * dy
        for a, b in (d1, d2, d3, d4):
            diags.append(tube((a[0], yy, a[1]), (b[0], yy, b[1]), dd))
        # Fold plates at the rim and base mid-points.
        p0, p1 = sorted((s * (dy - 11), s * (dy - 6)))
        hardware.append(box(-50, 50, p0, p1, 488, rz - 3))
        hardware.append(box(-45, 45, p0, p1, 222, 262))
        # Rivets at the scissor crossings and the upper ends.
        for (px_, pz_) in pivots + [d2[1], d4[1]]:
            r0, r1 = sorted((s * (dy - 11), s * (dy + 11)))
            hardware.append(tube((px_, r0, pz_), (px_, r1, pz_), 14))
    out["SideScissors"] = (compound(diags), "steel")
    out["ScissorHardware"] = (compound(hardware), "black")

    # Rear end X-brace (rear photo): each diagonal runs from a bottom corner block to a
    # hinge disc on the top rail on the far side of centre; they cross at a rivet.
    bx = -(px + 20)
    hy = D["rear_brace_hinge_y"]
    top_z, bot_z, bot_y = rz - 24, 262.0, y - 14
    braces, brace_hw = [], []
    for s in (1, -1):
        braces.append(tube((bx, s * bot_y, bot_z), (bx, -s * hy, top_z), 19))
        brace_hw.append(tube((bx - 8, s * hy, top_z), (bx + 9, s * hy, top_z), 44))  # reaches the end rail
    cross = intersect_2d((bot_y, bot_z), (-hy, top_z), (-bot_y, bot_z), (hy, top_z))
    brace_hw.append(tube((bx - 13, cross[0], cross[1]), (bx + 13, cross[0], cross[1]), 12))
    out["RearXBrace"] = (compound(braces), "steel")
    out["RearBraceHinges"] = (compound(brace_hw), "black")
    return out


# --- fabric ------------------------------------------------------------------------

def make_liner():
    lx, ly, fz, t = D["liner_x"], D["liner_y"], D["liner_floor_z"], D["liner_t"]
    top = D["rim_z"] + 3

    def tub(off):
        s = Part.makeBox(2 * (lx - off), 2 * (ly - off), top - fz + 10, V(-lx + off, -ly + off, fz + off))
        vertical = [e for e in s.Edges if abs(e.tangentAt(e.FirstParameter).z) > 0.9]
        return s.makeFillet(max(1.0, 15.0 - off), vertical)

    def clip(s):
        return s.cut(Part.makeBox(1200, 800, 100, V(-600, -400, top)))

    outer = clip(tub(0).cut(tub(t)))
    inner = clip(tub(t).cut(tub(2 * t)))
    return outer, inner


def make_binding():
    """Cream cloth binding wrapped around the rim rails, plus the flat hem to the liner."""
    y, px, rz = D["rail_y"], D["post_x"], D["rim_z"]
    lx, ly = D["liner_x"], D["liner_y"]
    od, id_ = 30.0, D["rim_d"]
    sleeves = []
    e = L2 - 40
    for a, b in (((-e, y, rz), (e, y, rz)), ((-e, -y, rz), (e, -y, rz)),
                 ((px, -(y - 18), rz), (px, y - 18, rz)), ((-px, -(y - 18), rz), (-px, y - 18, rz))):
        sleeves.append(tube(a, b, od).cut(tube(a, b, id_)))
    hem = box(-px, px, -y, y, rz - 2, rz + 2).cut(box(-lx, lx, -ly, ly, rz - 5, rz + 5))
    rails = compound([tube((-(L2 - 38), s * y, rz), (L2 - 38, s * y, rz), id_) for s in (1, -1)] +
                     [tube((x, -(y - 15), rz), (x, y - 15, rz), id_) for x in (px, -px)])
    return compound(sleeves + [hem.cut(rails)])


def make_zips():
    """Black zips at the rear corners; the rear panel unzips as a tailgate (IMG_2093)."""
    lx, ly, fz = D["liner_x"], D["liner_y"], D["liner_floor_z"]
    t = 2 * D["liner_t"] + 0.5
    zips = []
    for s in (1, -1):
        y0, y1 = sorted((s * (ly - 24), s * (ly - 16)))
        zips.append(box(-lx + t, -lx + t + 1, y0, y1, fz + 8, D["rim_z"] - 8))
    return compound(zips)


# --- handle ------------------------------------------------------------------------

def make_grip(hx, half, top, grip_top, section):
    """D-shaped loop in the YZ plane: narrow at the neck, wide and flat-ended on top."""

    def d_prism(inset):
        w, b, m, t = half - inset, top + inset * 1.6, top + 85.0, grip_top - inset
        pts = [V(hx - section / 2, 0, b), V(hx - section / 2, w, m), V(hx - section / 2, w * 0.72, t),
               V(hx - section / 2, -w * 0.72, t), V(hx - section / 2, -w, m)]
        solid = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(section, 0, 0))
        along_x = [e for e in solid.Edges if abs(e.tangentAt(e.FirstParameter).x) > 0.9]
        return solid.makeFillet(48.0 if inset == 0 else 26.0, along_x)

    ring = d_prism(0).cut(d_prism(section))
    try:
        rounded = ring.makeFillet(section * 0.3, ring.Edges)
        if rounded.isValid():
            return rounded
    except Part.OCCError:
        pass
    return ring


def make_handle():
    hx, hz = D["hub_x"], D["hub_z"]
    top = D["handle_top_z"]
    grip_top = D["grip_top_z"]
    half = D["grip_w"] / 2.0
    # Hub: back plate and handle socket, both black mouldings.
    plate = box(hx - 50, hx - 20, -55, 55, hz - 32, hz + 33, 8)
    socket = box(hx - 22, hx + 20, -32, 32, hz - 32, hz + 23, 6)
    hub = fuse_all([plate, socket])
    # Y-arms from the hub to the corner clevises.
    y = D["rail_y"]
    cx = L2 + 20.0  # clevis in the front corner blocks
    arms = compound([tube((hx + 10, s * 25.0, hz + 8), (cx, s * (y - 8), 268.0), 20) for s in (1, -1)])
    arm_pins = compound([tube((cx, s * (y - 24), 268.0), (cx, s * (y + 24), 268.0), 9) for s in (1, -1)])
    # Handle tube and moulded D-grip.
    grip = make_grip(hx, half, top, grip_top, D["grip_d"])
    # Run the tube into the grip's neck: rounding the D lifts the neck above handle_top_z.
    bar = tube((hx, 0, hz + 20), (hx, 0, grip.BoundBox.ZMin + D["grip_d"] / 2.0), D["handle_d"])
    return hub, arms, arm_pins, bar, grip


# --- assembly ----------------------------------------------------------------------

def write_binary_stl(path, tris):
    import numpy as np
    rec = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    rec["n"] = n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    rec["v"] = tris
    with open(path, "wb") as fh:
        fh.write(b"\0" * 80)
        fh.write(np.uint32(len(tris)).tobytes())
        rec.tofile(fh)


def add_scan_reference(doc):
    """Copy the two whole-cart scans, cropped to the cart and moved into the model frame."""
    import Mesh
    import numpy as np

    # Read the mesh blobs from the zip rather than opening the source document.
    meshes = {}
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(SOURCE_DOC) as zf:
        for label, member in SCAN_MEMBERS.items():
            meshes[label] = Mesh.Mesh(zf.extract(member, tmp))

    # Each transform: floor plane normal/point and yaw found by aligning the scan, then
    # the axis mapping and offsets into the model frame. Scan units are metres.
    transforms = {
        "10_8_2026": dict(up=(0.01866224, 0.9996839, 0.01684771), a=(0.69137985, 0.01218607, 0.22416595),
                          yaw=110.5, standing_on_end=False),
        "10_8_2026-2": dict(up=(0.00187968, 0.999989, 0.00428829), a=(-0.3931139, 0.01409359, 0.40575764),
                            yaw=49.5, standing_on_end=True),
    }
    result = []
    for label, tr in transforms.items():
        t = meshes[label].Topology
        v = np.array([(p.x, p.y, p.z) for p in t[0]])
        f = np.array(t[1])
        up = np.array(tr["up"], float)
        up /= np.linalg.norm(up)
        ex = np.array([1.0, 0, 0]) - up[0] * up
        ex /= np.linalg.norm(ex)
        ey = np.cross(up, ex)
        p = np.c_[(v - tr["a"]) @ ex, (v - tr["a"]) @ ey, (v - tr["a"]) @ up]
        c, s = math.cos(math.radians(tr["yaw"])), math.sin(math.radians(tr["yaw"]))
        u = p[:, 0] * c + p[:, 1] * s
        w = -p[:, 0] * s + p[:, 1] * c
        h = p[:, 2]
        if tr["standing_on_end"]:
            m = np.c_[(h - 0.472) * 1000, -(w + 0.23) * 1000, (u - 0.103) * 1000]
            box_ok = (np.abs(m[:, 0]) < 560) & (np.abs(m[:, 1]) < 300) & (m[:, 2] > 10) & (m[:, 2] < 1000)
        else:
            m = np.c_[430 - u * 1000, -(w - 0.525) * 1000, h * 1000]
            box_ok = (np.abs(m[:, 0]) < 560) & (np.abs(m[:, 1]) < 300) & (m[:, 2] > 10) & (m[:, 2] < 1000)
        keep = box_ok[f].all(axis=1)
        f_kept = f[keep]
        # Thin the mesh by snapping vertices to a 4 mm grid: enough for a reference layer.
        snapped = np.round(m / 4.0) * 4.0
        tris = snapped[f_kept]
        a_, b_, c_ = tris[:, 0], tris[:, 1], tris[:, 2]
        solid = ~((a_ == b_).all(1) | (b_ == c_).all(1) | (a_ == c_).all(1))
        tris = tris[solid]
        # Go through a binary STL: FreeCAD loads that natively, far faster than Python lists.
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "scan.stl")
            write_binary_stl(path, tris)
            mesh = Mesh.Mesh(path)
        obj = doc.addObject("Mesh::Feature", "Scan_" + label.replace("-", "_"))
        obj.Label = "Scan " + label + (" (aligned, standing on end)" if tr["standing_on_end"] else " (aligned)")
        obj.Mesh = mesh
        result.append(obj)
        print("scan", label, "kept", len(f_kept), "->", mesh.CountFacets)
    return result


def build():
    doc = App.newDocument("kart_model_clean")
    leaves = []  # (feature, colour name)

    def feature(container, name, shape, color):
        obj = doc.addObject("Part::Feature", name)
        obj.Shape = shape
        container.addObject(obj)
        leaves.append((obj, color))
        return obj

    cart = doc.addObject("App::Part", "Cart")

    frame = doc.addObject("App::Part", "Frame")
    cart.addObject(frame)
    for name, (shape, color) in make_frame().items():
        feature(frame, name, shape, color)

    fabric = doc.addObject("App::Part", "Fabric")
    cart.addObject(fabric)
    outer, inner = make_liner()
    feature(fabric, "LinerOuter", outer, "beige")
    feature(fabric, "LinerInner", inner, "grey")
    feature(fabric, "RimBinding", make_binding(), "cream")
    feature(fabric, "TailgateZips", make_zips(), "black")

    handle = doc.addObject("App::Part", "Handle")
    cart.addObject(handle)
    hub, arms, pins, bar, grip = make_handle()
    feature(handle, "Hub", hub, "black")
    feature(handle, "YArms", arms, "steel")
    feature(handle, "ArmPins", pins, "zinc")
    feature(handle, "HandleTube", bar, "steel")
    feature(handle, "Grip", grip, "black")

    casters = doc.addObject("App::Part", "Casters")
    cart.addObject(casters)
    plate_z = D["wheel_r"] + D["fork_drop"]
    for key, sx, sy, front in (("FL", D["front_stem_x"], 1, True), ("FR", D["front_stem_x"], -1, True),
                               ("RL", D["rear_stem_x"], 1, False), ("RR", D["rear_stem_x"], -1, False)):
        trail = D["front_trail"] if front else D["rear_trail"]
        axle = (trail, 0, -D["fork_drop"])
        tyre, rim, cap = make_wheel(axle)
        items = [("Tyre", tyre, "tyre"), ("Rim", rim, "rim"), ("Hubcap", cap, "hubcap"),
                 ("Fork", make_fork(trail), "steel"), ("Stem", make_stem(), "zinc"),
                 ("AxleBolt", make_axle_hardware(trail), "zinc")]
        if front:
            pedal, tab, shoe, pin = make_lock(trail)
            items += [("LockPedal", pedal, "black"), ("LockTab", tab, "orange"),
                      ("BrakeShoe", shoe, "zinc"), ("LockPin", pin, "zinc")]
        # Front casters swivel: rotate the Part about its local Z. Rear wheels are fixed.
        part = doc.addObject("App::Part", ("Caster_" if front else "RearWheel_") + key)
        part.Placement = Placement(V(sx, sy * D["wheel_y"], plate_z), Rotation())
        casters.addObject(part)
        for nm, shape, color in items:
            if sy < 0:
                # Keep the hubcap facing outboard on the right-hand side.
                shape = shape.mirror(V(0, 0, 0), V(0, 1, 0))
            feature(part, f"{nm}_{key}", shape, color)

    rear_lock = doc.addObject("App::Part", "RearLock")
    casters.addObject(rear_lock)
    rod, bushings, pedal = make_rear_lock()
    feature(rear_lock, "RearLockBar", rod, "zinc")
    feature(rear_lock, "RearLockBushings", bushings, "black")
    feature(rear_lock, "RearLockPedal", pedal, "black")

    sheet = doc.addObject("Spreadsheet::Sheet", "Dimensions")
    for col, title in zip("ABCD", ("Dimension (edit build_kart_model.py, this sheet is a record)",
                                   "mm", "Source", "Note")):
        sheet.set(col + "1", title)
    for row, (name, (val, src, note)) in enumerate(DIMS.items(), start=2):
        sheet.set(f"A{row}", name)
        sheet.set(f"B{row}", str(val))
        sheet.set(f"C{row}", src)
        sheet.set(f"D{row}", "'" + note)

    doc.recompute()
    return doc, cart, leaves


def dump(leaves):
    import numpy as np
    os.makedirs(DUMP_DIR, exist_ok=True)
    manifest = []
    for obj, color in leaves:
        verts, facets = obj.Shape.tessellate(0.4)
        pl = obj.getGlobalPlacement()
        v = np.array([tuple(pl.multVec(p)) for p in verts], dtype=np.float32)
        np.savez(os.path.join(DUMP_DIR, obj.Name + ".npz"), v=v, f=np.array(facets, dtype=np.int32))
        manifest.append(dict(name=obj.Name, color=COLORS[color]))
    with open(os.path.join(DUMP_DIR, "manifest.json"), "w") as fh:
        json.dump(manifest, fh)


def main():
    doc, cart, leaves = build()

    bad = [o.Name for o, _ in leaves if not o.Shape.isValid()]
    print("features:", len(leaves), "invalid:", bad)
    # isValid alone misses parts dropped by a failed fuse, so check volumes too.
    expect = {"Fork_FL": 25000.0, "Fork_RL": 25000.0, "Grip": 150000.0, "LinerOuter": 1000000.0,
              "RearXBrace": 100000.0, "RearLockPedal": 1000000.0}
    for o, _ in leaves:
        if o.Name in expect and o.Shape.Volume < expect[o.Name]:
            raise RuntimeError("%s volume %.0f below expected %.0f" % (o.Name, o.Shape.Volume, expect[o.Name]))
    print("volumes:", {o.Name: round(o.Shape.Volume) for o, _ in leaves if o.Name in expect})
    bb = None
    for o, _ in leaves:
        s = o.Shape.copy()
        s.Placement = o.getGlobalPlacement()
        if bb is None:
            bb = s.BoundBox
        else:
            bb.add(s.BoundBox)
    print("overall X %.1f..%.1f Y %.1f..%.1f Z %.1f..%.1f" % (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax))

    if DUMP_DIR:
        dump(leaves)

    if not os.environ.get("KART_NO_SCANS") and os.path.exists(SOURCE_DOC):
        group = doc.addObject("App::DocumentObjectGroup", "ScanReference")
        for obj in add_scan_reference(doc):
            group.addObject(obj)
            if App.GuiUp:
                obj.ViewObject.Visibility = False

    if App.GuiUp:
        for obj, color in leaves:
            obj.ViewObject.ShapeColor = COLORS[color]
    doc.recompute()

    os.makedirs(OUT_DIR, exist_ok=True)
    doc.saveAs(os.path.join(OUT_DIR, "kart_model_clean.FCStd"))
    import Import
    Import.export([cart], os.path.join(OUT_DIR, "kart_model_clean.step"))
    print("SAVED", OUT_DIR)


# KART_IMPORT_ONLY lets other scripts (cad/steering) reuse the dimensions and part builders.
if not os.environ.get("KART_IMPORT_ONLY"):
    main()
