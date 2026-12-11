"""Print pack for steering candidate A: parts laid out for printing, plus small test prints.

Run after build_steering.py (it rebuilds A itself, so it picks up any SERVO / HORN changes):
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd cad/steering/make_print_pack.py

Writes to A_front_rack_ackermann/print/:
    parts/   every printed part, oriented for printing and sitting on the bed at the origin
    tests/   quick coupons that check each critical fit before printing the big parts
    print_pack.json   size, volume and orientation of every file
"""
import json
import math
import os

import MeshPart
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "build_steering.py")).read().replace("\nmain()\n", "\n")
S = {"__name__": "steering", "__file__": os.path.join(HERE, "build_steering.py")}
exec(compile(src, "build_steering.py", "exec"), S)

OUT = os.path.join(HERE, "A_front_rack_ackermann", "print")
BED = (220.0, 220.0, 250.0)   # a common small bed; anything bigger fits too

box, vcyl, fuse_all = S["box"], S["vcyl"], S["fuse_all"]
c = S["candidate_A_tucked"]()
P = c["parts"]


def flip_x(shape):
    """Turn a part upside down (180 degrees about X)."""
    s = shape.copy()
    bb = s.BoundBox
    s.rotate(V(bb.Center.x, bb.Center.y, bb.Center.z), V(1, 0, 0), 180)
    return s


def lay_long_side_x(shape):
    """Turn about Z so the longest footprint side runs along X."""
    s = shape.copy()
    bb = s.BoundBox
    if bb.YLength > bb.XLength:
        s.rotate(V(bb.Center.x, bb.Center.y, 0), V(0, 0, 1), 90)
    return s


def face_down(shape, side):
    """Lay a fork side plate on its outer face (the face away from the fork)."""
    s = shape.copy()
    bb = s.BoundBox
    s.rotate(V(bb.Center.x, bb.Center.y, bb.Center.z), V(1, 0, 0), -90 if side > 0 else 90)
    return s


def export(shape, folder, name, how):
    s = shape.copy()
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    os.makedirs(folder, exist_ok=True)
    mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.03, AngularDeflection=0.15, Relative=False)
    path = os.path.join(folder, name + ".stl")
    mesh.write(path)
    bb = s.BoundBox
    size = [round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)]
    fits = sorted(size[:2]) <= sorted(BED[:2]) and size[2] <= BED[2]
    return {"file": os.path.relpath(path, OUT), "size_mm": size, "volume_cm3": round(s.Volume / 1000.0, 1),
            "watertight": mesh.isSolid() and not mesh.hasNonManifolds(), "fits_220_bed": fits, "orientation": how}


report = {"parts": {}, "tests": {}}
parts_dir, tests_dir = os.path.join(OUT, "parts"), os.path.join(OUT, "tests")

# --- parts, oriented -----------------------------------------------------------------
orient = {
    # name: (transform, how it sits)
    "rack": (lambda s: lay_long_side_x(s), "as installed, flat; teeth form in every layer. Fits diagonally-free on a 220 bed"),
    "pinion": (lambda s: s, "as installed: teeth down, horn pocket facing up"),
    "rack_housing": (lambda s: s, "as installed: channel floor on the bed, rail cradle opening up. Support only the nut slots if your slicer asks"),
    "rail_clamp_cap_1": (flip_x, "upside down: flat top on the bed, cradle opening up; no supports"),
    "rail_clamp_cap_2": (flip_x, "upside down: flat top on the bed, cradle opening up; no supports"),
    "servo_mount": (lambda s: s, "as installed: deck on the bed, fences and strap posts up; no supports"),
    "servo_strap": (lambda s: lay_long_side_x(s), "flat"),
    "steering_arm_L": (lambda s: lay_long_side_x(face_down(s, +1)), "on its side: the face away from the fork on the bed; no supports"),
    "steering_arm_R": (lambda s: lay_long_side_x(face_down(s, -1)), "on its side: the face away from the fork on the bed; no supports"),
    "tie_rod_end_L_arm": (lambda s: lay_long_side_x(s), "flat, nut slot facing up"),
    "tie_rod_end_L_rack": (lambda s: lay_long_side_x(s), "flat, nut slot facing up"),
    "tie_rod_end_R_arm": (lambda s: lay_long_side_x(s), "flat, nut slot facing up"),
    "tie_rod_end_R_rack": (lambda s: lay_long_side_x(s), "flat, nut slot facing up"),
}
for name, (fn, how) in orient.items():
    report["parts"][name] = export(fn(P[name]), parts_dir, name, how)
for stale in ("fork_drill_jig.stl",):
    if os.path.exists(os.path.join(parts_dir, stale)):
        os.remove(os.path.join(parts_dir, stale))

# --- test coupons --------------------------------------------------------------------
m = S["GEAR"]["module"]
CLR = S["RACK_CLR"]   # the jig holds the rack slice with the channel's clearance
pitch_x, axis_x = c["pitch_x"], c["axis_x"]
RACK_Z = S["RACK_Z"]
housing = P["rack_housing"]
hb = housing.BoundBox

# T1: one end tunnel of the rack channel plus a little of the open middle, and a 40 mm
# rack slice.
chan_slice = housing.common(box(pitch_x - 8.0, hb.XMax + 1, -50.0, -26.0, hb.ZMin - 1, RACK_Z[1] + 10))
rack_slice = P["rack"].common(box(pitch_x - 10, pitch_x + 30, -20.0, 20.0, RACK_Z[0] - 1, RACK_Z[1] + 1))
report["tests"]["T1_channel_slice"] = export(chan_slice, tests_dir, "T1_channel_slice", "as installed; slide T1_rack_slice through it")
report["tests"]["T1_rack_slice"] = export(rack_slice, tests_dir, "T1_rack_slice", "flat, as installed")
# The rack's end, with its pivot boss: it must pass through the same tunnel.
rk = P["rack"].BoundBox
rack_end = P["rack"].common(box(rk.XMin - 1, rk.XMax + 1, rk.YMax - 30.0, rk.YMax + 1, rk.ZMin - 1, rk.ZMax + 1))
report["tests"]["T1_rack_end"] = export(rack_end, tests_dir, "T1_rack_end", "flat, as installed; push it through the channel slice too")

# T2: gear mesh jig. A plate with an M3 axle hole for the pinion and a slot that holds the
# T1 rack slice at the real centre distance. Uses the real pinion.
rp = c["rp"]
plate_t = 4.0
z0 = 0.0
rack_back = pitch_x + 1.25 * m + 10.0          # rack body back face (teeth face -X)
jig = box(axis_x - 32, rack_back + 10, -40, 40, z0, z0 + plate_t)
jig = jig.fuse(box(rack_back + CLR, rack_back + CLR + 6, -40, 40, z0 + plate_t, z0 + plate_t + 8))  # back fence
for y0, y1 in ((-40, -26), (26, 40)):                                                             # front guides
    jig = jig.fuse(box(pitch_x - m - CLR - 4, pitch_x - m - CLR, y0, y1, z0 + plate_t, z0 + plate_t + 8))
jig = jig.removeSplitter().cut(vcyl(axis_x, 0, 1.65, z0 - 1, z0 + plate_t + 1))
jig = jig.cut(vcyl(axis_x, 0, 3.0, z0 - 1, z0 + 2.0))   # M3 head recess underneath
report["tests"]["T2_gear_mesh_jig"] = export(jig, tests_dir, "T2_gear_mesh_jig",
                                             "flat; M3 bolt up through the hole as the pinion axle, rack slice in the slot")

# T3: the top of the pinion hub with the horn pocket, to check the horn fits.
pin = P["pinion"]
pb = pin.BoundBox
horn_ring = pin.common(box(pb.XMin - 1, pb.XMax + 1, pb.YMin - 1, pb.YMax + 1, pb.ZMax - 6.0, pb.ZMax + 1))
report["tests"]["T3_horn_pocket"] = export(horn_ring, tests_dir, "T3_horn_pocket", "pocket facing up")

# T4: flat template of the fork side plate with its two bolt holes. Hold it against the
# outside of the fork with the bolts through: both holes should line up.
tmpl = S["make_fork_plate_template"](c["linkage"])
tb = tmpl.BoundBox
tmpl.rotate(V(tb.Center.x, tb.Center.y, tb.Center.z), V(1, 0, 0), 90)
for stale in ("T4_fork_block_gauge.stl",):
    if os.path.exists(os.path.join(tests_dir, stale)):
        os.remove(os.path.join(tests_dir, stale))
report["tests"]["T4_fork_plate_template"] = export(tmpl, tests_dir, "T4_fork_plate_template", "flat, 3 mm")

# T5: 10 mm slices of the front-tube saddle and its cap, to check the tube pocket.
xr, zr, rw, rh = S["FRONT_RAIL"]
half = S["rail_half_x"](S["FRONT_RAIL"]) + 11.0
sad = housing.common(box(xr - half - 1, xr + half + 1, 40.0, 50.0, zr - rh / 2 - 14.0, zr + 1))
cap = P["rail_clamp_cap_1"]
cb = cap.BoundBox
cap_slice = cap.common(box(cb.XMin - 1, cb.XMax + 1, cb.YMin + 4, cb.YMin + 14, cb.ZMin - 1, cb.ZMax + 1))
report["tests"]["T5_tube_saddle_slice"] = export(sad, tests_dir, "T5_tube_saddle_slice", "as installed, cradle up")
report["tests"]["T5_tube_cap_slice"] = export(flip_x(cap_slice), tests_dir, "T5_tube_cap_slice", "upside down, cradle up")

# T6: the servo deck and fences, 9 mm tall. Set the servo in face-down: the spline should
# sit in the round hole and the body should drop between the fences.
mount = P["servo_mount"]
mb = mount.BoundBox
frame = mount.common(box(mb.XMin - 1, mb.XMax + 1, mb.YMin - 1, mb.YMax + 1, mb.ZMin - 1, mb.ZMin + 9.0))
report["tests"]["T6_servo_footprint"] = export(frame, tests_dir, "T6_servo_footprint", "deck on the bed")

with open(os.path.join(OUT, "print_pack.json"), "w") as fh:
    json.dump(report, fh, indent=1)
for group in ("parts", "tests"):
    for n, info in report[group].items():
        print("PACK", group, n, info["size_mm"], info["volume_cm3"], "watertight" if info["watertight"] else "NOT WATERTIGHT",
              "" if info["fits_220_bed"] else "TOO BIG FOR 220 BED")
print("PRINT_PACK_DONE")
