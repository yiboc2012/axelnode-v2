import bpy
import bmesh
import json
import math
import os
from mathutils import Vector, Matrix

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
PRINT_DIR = os.path.join(OUT_DIR, "print_stl")
ASM_DIR = os.path.join(OUT_DIR, "assembled_stl")
os.makedirs(PRINT_DIR, exist_ok=True)
os.makedirs(ASM_DIR, exist_ok=True)

# Remove stale files from older designs
for d in (PRINT_DIR, ASM_DIR):
    for f in os.listdir(d):
        if f.endswith(".stl"):
            os.remove(os.path.join(d, f))

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# =============================================================================
# PARAMETERS (mm)
# =============================================================================
RAIL_W, RAIL_H = 16.6, 31.3      # real front cross tube, standing tall
RAIL_CLR = 0.35
RAIL_CX, RAIL_CZ = 423.0, 246.0

STEM_X, STEM_Y = 415.0, 235.0
FORK_OUTER_Y = 271.0
FORK_STANDOFF = 2.0
FORK_TOP_Z = 203.6

AXLE_X, AXLE_Z = STEM_X - 38.1, 98.0          # existing M8 wheel axle bolt
LOCK_X, LOCK_Z = STEM_X + 47.0, FORK_TOP_Z - 41.0  # existing M6 lock pivot bolt

SERVO_L, SERVO_W = 65.0, 30.0
SERVO_FLANGE_L = 85.0
SERVO_HOLE_X, SERVO_HOLE_Y = 75.0, 17.0
HORN_SLOT_W = 14.5

LINK_Z = 211.0
SERVO_CX = 455.0
SERVO_BODY_CY = 16.5     # puts output spline at Y = 0

PITMAN_EYE_X = SERVO_CX + 38.0   # 493
PITMAN_EYE_Y = 28.0
ARM_EYE_X, ARM_EYE_Y = 493.0, 252.0

TUBE_OD = 8.0
EYE_DIST = math.hypot(ARM_EYE_X - PITMAN_EYE_X, ARM_EYE_Y - PITMAN_EYE_Y)
TUBE_CUT_LEN = round(EYE_DIST - 2 * 14.0, 1)
M5_ROD_CUT_LEN = round(EYE_DIST - 2 * 6.0, 1)

# =============================================================================
# HELPERS
# =============================================================================
def clear_objects():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

def activate(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o

def make_box(name, cx, cy, cz, sx, sy, sz):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    o = bpy.context.active_object
    o.name = name
    o.data.transform(Matrix.Diagonal((sx, sy, sz, 1.0)))
    return o

def make_rbox(name, cx, cy, cz, sx, sy, sz, r=3.0):
    """Box with rounded vertical edges (radius r)."""
    r = min(r, sx / 2 - 0.01, sy / 2 - 0.01)
    pts = []
    for (ux, uy) in ((sx/2 - r, sy/2 - r), (-sx/2 + r, sy/2 - r), (-sx/2 + r, -sy/2 + r), (sx/2 - r, -sy/2 + r)):
        pts.append((ux, uy, r))
    return hull_prism(name, [(cx + p[0], cy + p[1], p[2]) for p in pts], 'Z', cz, sz)

def make_cyl(name, cx, cy, cz, r, h, axis='Z', segs=40):
    rot = (0, 0, 0)
    if axis == 'X':
        rot = (0, math.pi / 2, 0)
    elif axis == 'Y':
        rot = (math.pi / 2, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=h, location=(cx, cy, cz), rotation=rot)
    o = bpy.context.active_object
    o.name = name
    activate(o)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return o

def convex_hull_2d(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts
    def cross(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]

def hull_prism(name, circles, axis, center, thickness, segs=48):
    """Convex hull of circles (u, v, r) in a plane, extruded `thickness` along `axis`, centred at `center`.
    axis 'Z': (u,v) = (x,y); axis 'Y': (u,v) = (x,z)."""
    pts = []
    for (cu, cv, r) in circles:
        for i in range(segs):
            a = 2 * math.pi * i / segs
            pts.append((round(cu + r * math.cos(a), 5), round(cv + r * math.sin(a), 5)))
    hull = convex_hull_2d(pts)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    h0, h1 = center - thickness / 2, center + thickness / 2
    def to3(u, v, w):
        return (u, v, w) if axis == 'Z' else (u, w, v)
    bot = [bm.verts.new(to3(u, v, h0)) for (u, v) in hull]
    top = [bm.verts.new(to3(u, v, h1)) for (u, v) in hull]
    bm.faces.new(bot)
    bm.faces.new(top)
    n = len(hull)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    o = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(o)
    return o

def bool_op(target, cutter, op='DIFFERENCE'):
    mod = target.modifiers.new(name=op, type='BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = cutter
    activate(target)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return target

def export_stl(obj, path):
    activate(obj)
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, ascii_format=False)

def save_part(obj, name, print_rot=None):
    """Export assembled-pose STL, then bake print rotation into a copy, drop it to the origin and export."""
    obj.matrix_world = Matrix.Identity(4)
    export_stl(obj, os.path.join(ASM_DIR, f"{name}.stl"))

    pobj = obj.copy()
    pobj.data = obj.data.copy()
    scene.collection.objects.link(pobj)
    if print_rot is not None:
        axis, ang = print_rot
        pobj.data.transform(Matrix.Rotation(ang, 4, axis))   # bake directly into the mesh
    vs = [v.co for v in pobj.data.vertices]
    min_v = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    max_v = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    pobj.data.transform(Matrix.Translation(-min_v))
    export_stl(pobj, os.path.join(PRINT_DIR, f"{name}.stl"))

    bm = bmesh.new()
    bm.from_mesh(pobj.data)
    vol = round(abs(bm.calc_volume()) / 1000.0, 1)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    bpy.data.objects.remove(pobj, do_unlink=True)
    bpy.data.objects.remove(obj, do_unlink=True)
    size = [round(max_v.x - min_v.x, 1), round(max_v.y - min_v.y, 1), round(max_v.z - min_v.z, 1)]
    return {"name": name, "size_mm": size, "volume_cm3": vol, "watertight": non_man == 0}

manifest = {
    "design": "DS51150-12V Direct-Drive Pitman + 8mm Metal Tie-Rod Tubes + Outboard Fork Plates (No Drilling)",
    "servo": "DS51150-12V (65x30x48 mm, 165 kg-cm @ 12V)",
    "rail_mm": [RAIL_W, RAIL_H],
    "link_plane_z_mm": LINK_Z,
    "metal_tubes": {
        "tie_rod_tubes": {
            "qty": 2,
            "spec": "8 mm OD x 6 mm ID aluminum or steel round tube",
            "cut_length_mm": TUBE_CUT_LEN,
            "inner_core": f"2x M5 threaded rod cut to {M5_ROD_CUT_LEN} mm + 4x M5 jam nuts",
        }
    },
    "parts": [],
}

# =============================================================================
# 1. servo_rail_mount_body  (one flat base at Z=222, rounded corners)
# =============================================================================
clear_objects()
BASE_Z = 222.0
saddle = make_rbox("servo_rail_mount_body", RAIL_CX, 0.0, (BASE_Z + 245.5) / 2, 38.0, 112.0, 245.5 - BASE_Z, r=4.0)
sblk = make_rbox("sblk", SERVO_CX, SERVO_BODY_CY, (BASE_Z + 276.0) / 2, 44.0, 98.0, 276.0 - BASE_Z, r=4.0)
body = bool_op(saddle, sblk, 'UNION')
# rail channel
body = bool_op(body, make_box("rcut", RAIL_CX, 0.0, RAIL_CZ, RAIL_W + 2 * RAIL_CLR, 130.0, RAIL_H), 'DIFFERENCE')
# servo body pocket (through) + flange-ear recess from Z=241 up
body = bool_op(body, make_box("scut", SERVO_CX, SERVO_BODY_CY, 250.0, SERVO_W + 0.8, SERVO_L + 0.8, 70.0), 'DIFFERENCE')
body = bool_op(body, make_box("fcut", SERVO_CX, SERVO_BODY_CY, 261.0, SERVO_W + 0.8, SERVO_FLANGE_L + 1.0, 40.0), 'DIFFERENCE')
# 4x M4 servo ear holes
for sx in (-SERVO_HOLE_Y / 2, SERVO_HOLE_Y / 2):
    for sy in (-SERVO_HOLE_X / 2, SERVO_HOLE_X / 2):
        body = bool_op(body, make_cyl("sh", SERVO_CX + sx, SERVO_BODY_CY + sy, 232.0, 2.2, 30.0, 'Z', 24), 'DIFFERENCE')
# 4x M4 rail clamp bolts
for sy in (-45.0, 45.0):
    for sx in (-14.0, 14.0):
        body = bool_op(body, make_cyl("ch", RAIL_CX + sx, sy, 234.0, 2.2, 40.0, 'Z', 24), 'DIFFERENCE')
manifest["parts"].append(save_part(body, "servo_rail_mount_body"))

# =============================================================================
# 2-3. rail clamp caps (rounded, printed flat-top down)
# =============================================================================
for side, cy in (("rail_clamp_cap_L", 45.0), ("rail_clamp_cap_R", -45.0)):
    clear_objects()
    cap = make_rbox(side, RAIL_CX, cy, 257.25, 38.0, 22.0, 21.5, r=4.0)
    cap = bool_op(cap, make_box("rcut", RAIL_CX, cy, RAIL_CZ, RAIL_W + 2 * RAIL_CLR, 30.0, RAIL_H), 'DIFFERENCE')
    for sx in (-14.0, 14.0):
        cap = bool_op(cap, make_cyl("ch", RAIL_CX + sx, cy, 257.0, 2.2, 30.0, 'Z', 24), 'DIFFERENCE')
    manifest["parts"].append(save_part(cap, side, print_rot=('X', math.pi)))

# =============================================================================
# 4. pitman arm (smooth rounded triangle = hull of hub + 2 eyes)
# =============================================================================
clear_objects()
pit = hull_prism("pitman_arm_ds51150",
                 [(SERVO_CX - 4.0, 0.0, 17.0), (PITMAN_EYE_X, PITMAN_EYE_Y, 9.0), (PITMAN_EYE_X, -PITMAN_EYE_Y, 9.0)],
                 'Z', LINK_Z, 11.0)
# lightening window in the middle
pit = bool_op(pit, hull_prism("win", [(476.0, 0.0, 5.0), (485.0, 12.0, 3.0), (485.0, -12.0, 3.0)], 'Z', LINK_Z, 20.0), 'DIFFERENCE')
# open-ended 14.5 mm horn slot (top side), runs out the back of the hub
pit = bool_op(pit, make_box("horn_slot", SERVO_CX - 10.0, 0.0, LINK_Z + 3.0, 40.0, HORN_SLOT_W, 5.5), 'DIFFERENCE')
pit = bool_op(pit, make_cyl("c", SERVO_CX, 0.0, LINK_Z, 2.2, 20.0, 'Z', 24), 'DIFFERENCE')
pit = bool_op(pit, make_cyl("h1", SERVO_CX - 14.0, 0.0, LINK_Z, 1.65, 20.0, 'Z', 20), 'DIFFERENCE')
pit = bool_op(pit, make_cyl("h2", SERVO_CX + 12.0, 0.0, LINK_Z, 1.65, 20.0, 'Z', 20), 'DIFFERENCE')
for s in (-1.0, 1.0):
    pit = bool_op(pit, make_cyl("e", PITMAN_EYE_X, s * PITMAN_EYE_Y, LINK_Z, 2.65, 20.0, 'Z', 24), 'DIFFERENCE')
manifest["parts"].append(save_part(pit, "pitman_arm_ds51150"))

# =============================================================================
# 5-7. outboard fork arms (smooth hull plate + tab), and the T4 bolt template
# =============================================================================
def build_outboard(name, sign, template=False):
    clear_objects()
    t = 3.0 if template else 7.0
    inner_y = sign * (FORK_OUTER_Y + FORK_STANDOFF)          # plate inner face
    plate_cy = inner_y + sign * t / 2
    A = (AXLE_X, AXLE_Z, 14.0)
    B = (LOCK_X, LOCK_Z, 12.0)
    C = (460.0, LINK_Z, 12.0)
    circles = [A, B] if template else [A, B, C]
    plate = hull_prism(name, circles, 'Y', plate_cy, t)

    if not template:
        # triangular lightening window
        win = hull_prism("win", [(410.0, 150.0, 6.0), (440.0, 165.0, 4.0), (440.0, 190.0, 4.0)], 'Y', plate_cy, t + 4)
        plate = bool_op(plate, win, 'DIFFERENCE')
        # standoff bosses on the inner face (clear lock-pedal arms)
        so_cy = sign * (FORK_OUTER_Y + FORK_STANDOFF / 2)
        plate = bool_op(plate, make_cyl("sa", A[0], so_cy, A[1], 10.0, FORK_STANDOFF + 0.4, 'Y', 32), 'UNION')
        plate = bool_op(plate, make_cyl("sb", B[0], so_cy, B[1], 9.0, FORK_STANDOFF + 0.4, 'Y', 32), 'UNION')
        # steering tab: smooth hull from the top shoulder to the tie-rod eye, horizontal at LINK_Z
        # start circle stays inside the plate so the outer face remains perfectly flat
        tab_start_y = sign * (FORK_OUTER_Y + FORK_STANDOFF + t - 8.0)
        tab = hull_prism("tab", [(C[0], tab_start_y, 8.0), (ARM_EYE_X, sign * ARM_EYE_Y, 9.0)], 'Z', LINK_Z, 11.0)
        plate = bool_op(plate, tab, 'UNION')
        plate = bool_op(plate, make_cyl("eye", ARM_EYE_X, sign * ARM_EYE_Y, LINK_Z, 2.65, 20.0, 'Z', 24), 'DIFFERENCE')

    plate = bool_op(plate, make_cyl("ah", A[0], plate_cy, A[1], 4.2, 30.0, 'Y', 32), 'DIFFERENCE')   # M8
    plate = bool_op(plate, make_cyl("lh", B[0], plate_cy, B[1], 3.2, 30.0, 'Y', 28), 'DIFFERENCE')   # M6
    # print lying on its flat outer face: outer face (sign*Y) must point down
    return save_part(plate, name, print_rot=('X', -sign * math.pi / 2))

manifest["parts"].append(build_outboard("outboard_fork_arm_L", 1.0))
manifest["parts"].append(build_outboard("outboard_fork_arm_R", -1.0))
manifest["parts"].append(build_outboard("T4_outboard_bolt_template", 1.0, template=True))

# =============================================================================
# 8. tie-rod clevis end (print 4x), printed standing on its eye end, socket up
# =============================================================================
clear_objects()
clev = hull_prism("tie_rod_clevis_end", [(0.0, 0.0, 9.0), (0.0, 27.0, 7.5)], 'Z', 0.0, 20.0)
clev = bool_op(clev, make_box("slot", 0.0, -1.5, 0.0, 22.0, 21.0, 11.6), 'DIFFERENCE')
clev = bool_op(clev, make_cyl("ph", 0.0, 0.0, 0.0, 2.65, 26.0, 'Z', 24), 'DIFFERENCE')
clev = bool_op(clev, make_cyl("ts", 0.0, 27.5, 0.0, (TUBE_OD + 0.35) / 2, 15.0, 'Y', 32), 'DIFFERENCE')
clev = bool_op(clev, make_cyl("rh", 0.0, 14.0, 0.0, 2.7, 12.0, 'Y', 24), 'DIFFERENCE')
manifest["parts"].append(save_part(clev, "tie_rod_clevis_end", print_rot=('X', math.pi / 2)))

with open(os.path.join(OUT_DIR, "kit_manifest.json"), "w") as f:
    json.dump(manifest, f, indent=2)
print("KIT_OK", json.dumps(manifest["parts"], indent=1))
