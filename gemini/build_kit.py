import bpy
import bmesh
import json
import math
import os
from mathutils import Vector, Matrix

OUT_DIR = "/Users/yiboc/Documents/antigravity/prj18/cart_ds51150_pitman"
PRINT_DIR = os.path.join(OUT_DIR, "print_stl")
ASM_DIR = os.path.join(OUT_DIR, "assembled_stl")
os.makedirs(PRINT_DIR, exist_ok=True)
os.makedirs(ASM_DIR, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# =============================================================================
# PARAMETRIC DIMENSIONS (all in mm, synced with owner's project notes)
# =============================================================================
# Real front base cross tube (tape-measured)
RAIL_W = 16.6          # X width (front-to-back)
RAIL_H = 31.3          # Z height (stands tall)
RAIL_CLR = 0.35        # per-side print clearance
CLAMP_GAP = 1.0        # vertical pinch gap between saddle and cap

# Cart coordinates (mm)
RAIL_CX = 423.0        # Front rail X center
RAIL_CZ = 246.0        # Front rail Z center (bottom=230.35, top=261.65)
STEM_X = 415.0         # Front caster swivel stem X
STEM_Y = 235.0         # Front caster swivel stem +/-Y (470 mm track)
FORK_OUTER_Y = 271.0   # Outboard cheek outer face of Fork_FL / Fork_FR
FORK_STANDOFF = 2.0    # 2 mm standoff from fork outer cheek (clears lock pedal arms)
FORK_TOP_Z = 203.6     # Top of fork plate in kart_model_clean

# Existing caster bolts (swapped for longer bolts - NO DRILLING, wheel lock keeps working!)
# With casters trailing backward (-X):
AXLE_X = STEM_X - 38.1 # 376.9 mm (1.5 in = 38.1 mm caster trail behind stem)
AXLE_Z = 98.0          # Wheel center height (radius = 98 mm)
LOCK_X = STEM_X + 47.0 # 462.0 mm (~47 mm ahead of stem in open front of fork)
LOCK_Z = FORK_TOP_Z - 41.0  # 162.6 mm (~41 mm below fork top plate)

# DS51150-12V Servo (datasheet + owner's test print notes)
SERVO_L = 65.0
SERVO_W = 30.0
SERVO_H = 48.0
SERVO_FLANGE_L = 85.0
SERVO_HOLE_X = 75.0
SERVO_HOLE_Y = 17.0
HORN_SLOT_W = 14.5     # 13.9 mm horn + 0.6 mm clearance, open-ended through hub

# Link plane: Z = 211.0 mm (between tyre top 196 mm and fork top / rail bottom 230.35 mm!)
LINK_Z = 211.0

# Servo mounted vertically (shaft pointing DOWN) right in front of the 16.6x31.3 rail
SERVO_CX = 455.0
SERVO_BODY_CY = 16.5   # Shifts 65mm body so output spline sits DEAD CENTER at Y = 0.0 mm!

# Direct-drive Pitman arm (replaces fragile PETG rack teeth; handles full 165 kg-cm torque!)
PITMAN_R = 38.0
PITMAN_HALF_Y = 28.0
PITMAN_EYE_X = SERVO_CX + PITMAN_R   # 493.0 mm
PITMAN_EYE_Y = PITMAN_HALF_Y         # +/- 28.0 mm

# Outboard fork plate steering arm eye at Z = LINK_Z = 211.0 mm
# Plate sits on outboard side Y = +/-(FORK_OUTER_Y + FORK_STANDOFF) = +/-273.0 mm, arm curves in to Ackermann eye
ARM_EYE_X = 493.0      # Coplanar in X with pitman eyes -> straight horizontal metal tie-rod tubes!
ARM_EYE_Y = 252.0      # Clears fork outboard cheek & tyre cleanly at full 30+ deg lock!

# Metal tie-rod tubes (8 mm OD x 6 mm ID aluminum/steel round tube over M5 threaded rod)
TUBE_OD = 8.0
TUBE_ID = 6.0
EYE_DIST = math.hypot(ARM_EYE_X - PITMAN_EYE_X, ARM_EYE_Y - PITMAN_EYE_Y)  # 224.0 mm eye-to-eye
TUBE_CUT_LEN = round(EYE_DIST - 2 * 14.0, 1)   # 196.0 mm metal tube cut length
M5_ROD_CUT_LEN = round(EYE_DIST - 2 * 6.0, 1)  # 212.0 mm M5 threaded rod core

# =============================================================================
# HELPERS
# =============================================================================
def clear_objects():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def make_box(name, cx, cy, cz, sx, sy, sz):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    o = bpy.context.active_object
    o.name = name
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o

def make_cyl(name, cx, cy, cz, r, h, axis='Z', segs=36):
    rot = (0, 0, 0)
    if axis == 'X':
        rot = (0, math.pi / 2, 0)
    elif axis == 'Y':
        rot = (math.pi / 2, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=r, depth=h, location=(cx, cy, cz), rotation=rot)
    o = bpy.context.active_object
    o.name = name
    return o

def bool_op(target, cutter, op='DIFFERENCE'):
    mod = target.modifiers.new(name=op, type='BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return target

def export_stl(obj, path):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, ascii_format=False)

def save_part(obj, name, print_rot_euler=(0, 0, 0)):
    asm_path = os.path.join(ASM_DIR, f"{name}.stl")
    export_stl(obj, asm_path)

    pobj = obj.copy()
    pobj.data = obj.data.copy()
    scene.collection.objects.link(pobj)
    if any(print_rot_euler):
        pobj.rotation_euler = print_rot_euler
        bpy.context.view_layer.objects.active = pobj
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    bb = [pobj.matrix_world @ Vector(c) for c in pobj.bound_box]
    min_v = Vector((min(p.x for p in bb), min(p.y for p in bb), min(p.z for p in bb)))
    max_v = Vector((max(p.x for p in bb), max(p.y for p in bb), max(p.z for p in bb)))
    pobj.data.transform(Matrix.Translation(-min_v))
    size_mm = [round(max_v.x - min_v.x, 1), round(max_v.y - min_v.y, 1), round(max_v.z - min_v.z, 1)]
    export_stl(pobj, os.path.join(PRINT_DIR, f"{name}.stl"))

    bm = bmesh.new()
    bm.from_mesh(pobj.data)
    vol_cm3 = round(abs(bm.calc_volume()) / 1000.0, 1)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()

    bpy.data.objects.remove(pobj, do_unlink=True)
    bpy.data.objects.remove(obj, do_unlink=True)
    return {"name": name, "size_mm": size_mm, "volume_cm3": vol_cm3, "watertight": non_man == 0}

manifest = {
    "design": "DS51150-12V Direct-Drive Pitman + 8mm Metal Tie-Rod Tubes + Outboard Fork Plates (No Drilling)",
    "servo": "DS51150-12V (65x30x48 mm, 165 kg-cm @ 12V, 14.5mm open horn slot, 2mm face-nub recess)",
    "rail_mm": [RAIL_W, RAIL_H],
    "link_plane_z_mm": LINK_Z,
    "metal_tubes": {
        "tie_rod_tubes": {
            "qty": 2,
            "spec": "8 mm OD x 6 mm ID aluminum or steel round tube",
            "cut_length_mm": TUBE_CUT_LEN,
            "inner_core": f"2x M5 threaded rod cut to {M5_ROD_CUT_LEN} mm + 4x M5 jam nuts"
        }
    },
    "parts": []
}

# =============================================================================
# PART 1: servo_rail_mount_body (clamps 16.6x31.3 rail + DS51150 + 2mm nub recess)
# =============================================================================
clear_objects()
# Rail saddle: X=[404, 442], Y=[-56, +56], Z=[222, 245.5]
body = make_box("servo_rail_mount_body", RAIL_CX, 0.0, 233.75, 38.0, 112.0, 23.5)
# Servo housing in front: X=[433, 477], Y=[-32.5, +65.5], Z=[224, 276]
# Servo flange sits at Z=241 -> servo bottom (up) at Z=272, servo top (down) at Z=224, horn at Z=211!
servo_block = make_box("sblk", SERVO_CX, SERVO_BODY_CY, 250.0, 44.0, 98.0, 52.0)
body = bool_op(body, servo_block, 'UNION')

# Cut 16.6x31.3 rectangular rail pocket
body = bool_op(body, make_box("rcut", RAIL_CX, 0.0, RAIL_CZ, RAIL_W + 2*RAIL_CLR, 120.0, RAIL_H), 'DIFFERENCE')

# Cut DS51150-12V servo body pocket (30.8 X x 65.8 Y)
body = bool_op(body, make_box("scut", SERVO_CX, SERVO_BODY_CY, 254.0, SERVO_W + 0.8, SERVO_L + 0.8, 66.0), 'DIFFERENCE')

# Cut flange ear recess (Z >= 241 upward)
body = bool_op(body, make_box("fcut", SERVO_CX, SERVO_BODY_CY, 261.0, SERVO_W + 0.8, SERVO_FLANGE_L + 1.0, 40.0), 'DIFFERENCE')

# 2 mm recess on bottom face around output spline/nub (lesson #4 from test print history)
body = bool_op(body, make_cyl("nub_recess", SERVO_CX, 0.0, 224.5, 13.0, 4.0, 'Z', 32), 'DIFFERENCE')

# 4x M4 servo mounting holes (75 mm in Y, 17 mm in X)
for sx in (-SERVO_HOLE_Y/2.0, SERVO_HOLE_Y/2.0):
    for sy in (-SERVO_HOLE_X/2.0, SERVO_HOLE_X/2.0):
        body = bool_op(body, make_cyl("sh", SERVO_CX + sx, SERVO_BODY_CY + sy, 232.0, 2.2, 30.0, 'Z', 24), 'DIFFERENCE')

# 4x M4 vertical rail-clamp bolt holes (Y = +/-45, X = RAIL_CX +/- 14)
for sy in (-45.0, 45.0):
    for sx in (-14.0, 14.0):
        body = bool_op(body, make_cyl("ch", RAIL_CX + sx, sy, 234.0, 2.2, 36.0, 'Z', 24), 'DIFFERENCE')

manifest["parts"].append(save_part(body, "servo_rail_mount_body"))

# =============================================================================
# PART 2 & 3: rail_clamp_cap_L & rail_clamp_cap_R (upper clamp over 16.6x31.3 rail)
# =============================================================================
for side_name, cy in [("rail_clamp_cap_L", 45.0), ("rail_clamp_cap_R", -45.0)]:
    clear_objects()
    cap = make_box(side_name, RAIL_CX, cy, 257.25, 38.0, 22.0, 21.5)
    cap = bool_op(cap, make_box("rcut", RAIL_CX, cy, RAIL_CZ, RAIL_W + 2*RAIL_CLR, 26.0, RAIL_H), 'DIFFERENCE')
    for sx in (-14.0, 14.0):
        cap = bool_op(cap, make_cyl("ch", RAIL_CX + sx, cy, 257.0, 2.2, 30.0, 'Z', 24), 'DIFFERENCE')
    manifest["parts"].append(save_part(cap, side_name, print_rot_euler=(math.pi, 0, 0)))

# =============================================================================
# PART 4: pitman_arm_ds51150 (open-ended 14.5 mm horn slot at Z=LINK_Z=211)
# =============================================================================
clear_objects()
hub = make_cyl("pitman_arm_ds51150", SERVO_CX, 0.0, LINK_Z, 17.0, 11.0, 'Z', 40)
for sign in (-1.0, 1.0):
    ex, ey = PITMAN_EYE_X, sign * PITMAN_EYE_Y
    mx, my = 0.5 * (SERVO_CX + ex), 0.5 * ey
    ang = math.atan2(ey, ex - SERVO_CX)
    L = math.hypot(ex - SERVO_CX, ey)
    arm = make_box("arm", mx, my, LINK_Z, L, 15.0, 10.0)
    arm.rotation_euler = (0, 0, ang)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    hub = bool_op(hub, arm, 'UNION')
    hub = bool_op(hub, make_cyl("boss", ex, ey, LINK_Z, 8.5, 10.0, 'Z', 32), 'UNION')

hub = bool_op(hub, make_box("web", PITMAN_EYE_X - 8.0, 0.0, LINK_Z, 14.0, 2 * PITMAN_EYE_Y - 6.0, 10.0), 'UNION')

# Open-ended 14.5 mm wide horn slot on top face (+Z side) running out through hub (lesson #5!)
hub = bool_op(hub, make_box("horn_slot", SERVO_CX - 6.0, 0.0, LINK_Z + 4.0, 44.0, HORN_SLOT_W, 5.5), 'DIFFERENCE')
# Center M4 screw hole + 2x M3 horn clamp holes
hub = bool_op(hub, make_cyl("ch", SERVO_CX, 0.0, LINK_Z, 2.2, 18.0, 'Z', 24), 'DIFFERENCE')
hub = bool_op(hub, make_cyl("hh1", SERVO_CX - 14.0, 0.0, LINK_Z, 1.65, 18.0, 'Z', 20), 'DIFFERENCE')
hub = bool_op(hub, make_cyl("hh2", SERVO_CX + 14.0, 0.0, LINK_Z, 1.65, 18.0, 'Z', 20), 'DIFFERENCE')

# 2x M5 tie-rod pivot holes
for sign in (-1.0, 1.0):
    hub = bool_op(hub, make_cyl("eh", PITMAN_EYE_X, sign * PITMAN_EYE_Y, LINK_Z, 2.65, 18.0, 'Z', 24), 'DIFFERENCE')

manifest["parts"].append(save_part(hub, "pitman_arm_ds51150"))

# =============================================================================
# PART 5 & 6: outboard_fork_arm_L & outboard_fork_arm_R (NO DRILLING! Uses axle + lock bolts!)
# =============================================================================
def build_outboard_plate(name, sign, template_only=False):
    clear_objects()
    plate_t = 3.0 if template_only else 7.0
    # Outboard cheek is at Y = sign * 271.0; 2 mm standoff -> inner face of plate at sign * 273.0
    plate_cy = sign * (FORK_OUTER_Y + FORK_STANDOFF + plate_t / 2.0)

    # Structural triangle connecting:
    # A = Wheel Axle Bolt (AXLE_X=376.9, AXLE_Z=98.0)
    # B = Lock Pivot Bolt (LOCK_X=462.0, LOCK_Z=162.6)
    # C = Top Shoulder (462.0, LINK_Z=211.0)
    def add_strut(p1, p2, w, cy, t):
        mx, mz = 0.5*(p1[0]+p2[0]), 0.5*(p1[1]+p2[1])
        L = math.hypot(p2[0]-p1[0], p2[1]-p1[1])
        ang = math.atan2(p2[1]-p1[1], p2[0]-p1[0])
        s = make_box("strut", mx, cy, mz, L, t, w)
        s.rotation_euler = (0, -ang, 0)
        bpy.context.view_layer.objects.active = s
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        return s

    A = (AXLE_X, AXLE_Z)
    B = (LOCK_X, LOCK_Z)
    C = (460.0, LINK_Z)

    plate = make_cyl(name, A[0], plate_cy, A[1], 14.0, plate_t, 'Y', 32)
    plate = bool_op(plate, make_cyl("b_boss", B[0], plate_cy, B[1], 12.0, plate_t, 'Y', 32), 'UNION')
    plate = bool_op(plate, add_strut(A, B, 22.0, plate_cy, plate_t), 'UNION')

    if not template_only:
        plate = bool_op(plate, make_cyl("c_boss", C[0], plate_cy, C[1], 11.0, plate_t, 'Y', 32), 'UNION')
        plate = bool_op(plate, add_strut(B, C, 20.0, plate_cy, plate_t), 'UNION')
        plate = bool_op(plate, add_strut(A, C, 18.0, plate_cy, plate_t), 'UNION')

        # 2 mm standoff spacer rings on the inner face around Axle & Lock bolts (so plate clears lock pedal arms!)
        standoff_cy = sign * (FORK_OUTER_Y + FORK_STANDOFF / 2.0)
        plate = bool_op(plate, make_cyl("sp_a", A[0], standoff_cy, A[1], 11.0, FORK_STANDOFF + 0.5, 'Y', 28), 'UNION')
        plate = bool_op(plate, make_cyl("sp_b", B[0], standoff_cy, B[1], 9.5,  FORK_STANDOFF + 0.5, 'Y', 28), 'UNION')

        # Horizontal steering arm tab at Z = LINK_Z = 211.0 reaching from C=(460, plate_cy) to Ackermann eye=(ARM_EYE_X=493, sign*ARM_EYE_Y=sign*252)
        end_x = ARM_EYE_X
        end_y = sign * ARM_EYE_Y
        mx, my = 0.5*(C[0] + end_x), 0.5*(plate_cy + end_y)
        ang = math.atan2(end_y - plate_cy, end_x - C[0])
        L = math.hypot(end_x - C[0], end_y - plate_cy)
        tab = make_box("tab", mx, my, LINK_Z, L, 16.0, 11.0)
        tab.rotation_euler = (0, 0, ang)
        bpy.context.view_layer.objects.active = tab
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        plate = bool_op(plate, tab, 'UNION')
        plate = bool_op(plate, make_cyl("eye_boss", end_x, end_y, LINK_Z, 9.0, 11.0, 'Z', 32), 'UNION')
        # M5 tie-rod pivot hole
        plate = bool_op(plate, make_cyl("eye_h", end_x, end_y, LINK_Z, 2.65, 18.0, 'Z', 24), 'DIFFERENCE')

    # Bolt holes through plate & standoffs: M8 axle bolt (Ø8.4) + M6 lock pivot bolt (Ø6.4)
    plate = bool_op(plate, make_cyl("axle_h", A[0], plate_cy, A[1], 4.2, plate_t + 10.0, 'Y', 28), 'DIFFERENCE')
    plate = bool_op(plate, make_cyl("lock_h", B[0], plate_cy, B[1], 3.2, plate_t + 10.0, 'Y', 24), 'DIFFERENCE')

    # Print flat on its outer face (rotate 90 deg around X)
    rot_print = (sign * math.pi / 2.0, 0, 0)
    return save_part(plate, name, print_rot_euler=rot_print)

manifest["parts"].append(build_outboard_plate("outboard_fork_arm_L",  1.0, template_only=False))
manifest["parts"].append(build_outboard_plate("outboard_fork_arm_R", -1.0, template_only=False))
manifest["parts"].append(build_outboard_plate("T4_outboard_bolt_template", 1.0, template_only=True))

# =============================================================================
# PART 8: tie_rod_clevis_end (print 4x — sockets onto 8mm OD metal tube + M5 core)
# =============================================================================
clear_objects()
clevis = make_cyl("tie_rod_clevis_end", 0.0, 0.0, 0.0, 8.5, 20.0, 'Z', 32)
clevis = bool_op(clevis, make_box("neck", 0.0, 14.0, 0.0, 14.0, 28.0, 16.0), 'UNION')
clevis = bool_op(clevis, make_box("slot", 0.0, -1.5, 0.0, 20.0, 19.0, 11.6), 'DIFFERENCE')
clevis = bool_op(clevis, make_cyl("ph", 0.0, 0.0, 0.0, 2.65, 26.0, 'Z', 24), 'DIFFERENCE')
clevis = bool_op(clevis, make_cyl("ts", 0.0, 21.0, 0.0, (TUBE_OD + 0.35)/2.0, 14.5, 'Y', 32), 'DIFFERENCE')
clevis = bool_op(clevis, make_cyl("rh", 0.0, 11.5, 0.0, 2.7, 10.0, 'Y', 24), 'DIFFERENCE')
manifest["parts"].append(save_part(clevis, "tie_rod_clevis_end"))

with open(os.path.join(OUT_DIR, "kit_manifest.json"), "w") as f:
    json.dump(manifest, f, indent=2)

print("OUTBOARD_KIT_OK:", json.dumps(manifest, indent=2))
