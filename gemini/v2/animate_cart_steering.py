import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector, Matrix

KIT_DIR = "/Users/yiboc/Documents/antigravity/prj18/cart_ds51150_pitman"
ASM_DIR = os.path.join(KIT_DIR, "assembled_stl")
CART_DIR = os.path.join(KIT_DIR, "cart_export")
FRAMES_DIR = "/Users/yiboc/Documents/antigravity/prj18/renders/cart_pitman_frames"
os.makedirs(FRAMES_DIR, exist_ok=True)

TEST_ONLY = "--test" in sys.argv
SCALE = 0.001  # mm -> meters

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.fps = 30
scene.render.image_settings.file_format = 'PNG'
if hasattr(scene, "eevee"):
    scene.eevee.taa_render_samples = 32

scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass

world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.76, 0.78, 0.82, 1.0)
    bg.inputs[1].default_value = 0.35

def make_mat(name, rgba, metallic=0.0, roughness=0.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return m

mat_frame   = make_mat("CartSteel",   (0.20, 0.22, 0.25, 1.0), metallic=0.65, roughness=0.42)
mat_fabric  = make_mat("CartCanvas",  (0.76, 0.69, 0.56, 1.0), metallic=0.0,  roughness=0.85)
mat_caster  = make_mat("CasterDark",  (0.11, 0.12, 0.14, 1.0), metallic=0.25, roughness=0.55)
mat_petg    = make_mat("PETG_Blue",   (0.12, 0.44, 0.86, 1.0), metallic=0.05, roughness=0.35)
mat_cap     = make_mat("PETG_Cyan",   (0.08, 0.56, 0.88, 1.0), metallic=0.05, roughness=0.35)
mat_servo_r = make_mat("DS51150_Red", (0.78, 0.08, 0.08, 1.0), metallic=0.82, roughness=0.25)
mat_servo_b = make_mat("DS51150_Blk", (0.06, 0.06, 0.07, 1.0), metallic=0.10, roughness=0.45)
mat_tube    = make_mat("MetalTubeAl", (0.82, 0.85, 0.88, 1.0), metallic=0.95, roughness=0.18)
mat_floor   = make_mat("StudioFloor", (0.80, 0.82, 0.85, 1.0), metallic=0.0,  roughness=0.68)

def import_mm_stl(path, name, mat):
    bpy.ops.wm.stl_import(filepath=path)
    o = bpy.context.active_object
    o.name = name
    o.data.transform(Matrix.Scale(SCALE, 4))
    o.matrix_world = Matrix.Identity(4)
    o.data.materials.clear()
    o.data.materials.append(mat)
    return o

def mm(x, y, z):
    return Vector((x * SCALE, y * SCALE, z * SCALE))

def rot_z_about(cx_mm, cy_mm, ang_rad):
    O = mm(cx_mm, cy_mm, 0.0)
    return Matrix.Translation(O) @ Matrix.Rotation(ang_rad, 4, 'Z') @ Matrix.Translation(-O)

# 1. Import cart subassemblies
cart_frame  = import_mm_stl(os.path.join(CART_DIR, "cart_frame.stl"),  "cart_frame",  mat_frame)
cart_fabric = import_mm_stl(os.path.join(CART_DIR, "cart_fabric.stl"), "cart_fabric", mat_fabric)
caster_FL   = import_mm_stl(os.path.join(CART_DIR, "caster_FL.stl"),   "caster_FL",   mat_caster)
caster_FR   = import_mm_stl(os.path.join(CART_DIR, "caster_FR.stl"),   "caster_FR",   mat_caster)
caster_RL   = import_mm_stl(os.path.join(CART_DIR, "caster_RL.stl"),   "caster_RL",   mat_caster)
caster_RR   = import_mm_stl(os.path.join(CART_DIR, "caster_RR.stl"),   "caster_RR",   mat_caster)

# Place the 4 casters at their exact stem coordinates (and spin front casters 180 deg so wheels trail backward!)
caster_FL.data.transform(Matrix.Translation(mm( 415.0,  235.0, 203.6)) @ Matrix.Rotation(math.pi, 4, 'Z'))
caster_FR.data.transform(Matrix.Translation(mm( 415.0, -235.0, 203.6)) @ Matrix.Rotation(math.pi, 4, 'Z'))
caster_RL.data.transform(Matrix.Translation(mm(-404.0,  235.0, 203.6)))
caster_RR.data.transform(Matrix.Translation(mm(-404.0, -235.0, 203.6)))

# 2. Import our printed STL steering kit parts
mount_body = import_mm_stl(os.path.join(ASM_DIR, "servo_rail_mount_body.stl"), "servo_rail_mount_body", mat_petg)
cap_L      = import_mm_stl(os.path.join(ASM_DIR, "rail_clamp_cap_L.stl"),      "rail_clamp_cap_L",      mat_cap)
cap_R      = import_mm_stl(os.path.join(ASM_DIR, "rail_clamp_cap_R.stl"),      "rail_clamp_cap_R",      mat_cap)
pitman     = import_mm_stl(os.path.join(ASM_DIR, "pitman_arm_ds51150.stl"),    "pitman_arm_ds51150",    mat_petg)
arm_L      = import_mm_stl(os.path.join(ASM_DIR, "outboard_fork_arm_L.stl"),   "outboard_fork_arm_L",   mat_petg)
arm_R      = import_mm_stl(os.path.join(ASM_DIR, "outboard_fork_arm_R.stl"),   "outboard_fork_arm_R",   mat_petg)

# 3. Build DS51150-12V (RED) Servo visual model seated inside servo_rail_mount_body
# Body: 30 X x 65 Y x 48 Z centered at (455.0, 16.5, 248.0), flange at Z=241, spline at (455, 0, 217)
def add_box_mm(name, cx, cy, cz, sx, sy, sz, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=mm(cx, cy, cz))
    o = bpy.context.active_object
    o.name = name
    o.scale = (sx*SCALE, sy*SCALE, sz*SCALE)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    return o

add_box_mm("DS51150_case_red",   455.0, 16.5, 252.0, 30.0, 65.0, 26.0, mat_servo_r)
add_box_mm("DS51150_cap_top",    455.0, 16.5, 269.5, 30.0, 65.0,  9.0, mat_servo_b)
add_box_mm("DS51150_cap_bot",    455.0, 16.5, 231.5, 30.0, 65.0, 15.0, mat_servo_b)
add_box_mm("DS51150_flange",     455.0, 16.5, 242.5, 30.0, 85.0,  3.0, mat_servo_b)
bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=5.0*SCALE, depth=18.0*SCALE, location=mm(455.0, 0.0, 219.0))
spline = bpy.context.active_object
spline.name = "DS51150_spline"
spline.data.materials.append(mat_tube)

# 4. Build the 2 METAL TIE-ROD ASSEMBLIES (8mm OD brushed aluminum tube + 2x printed clevis ends each!)
# At rest: Pitman eyes P_L0=(493, +28, 211), P_R0=(493, -28, 211)
#          Arm eyes    K_L0=(493, +252, 211), K_R0=(493, -252, 211)
P_L0 = mm(493.0,  28.0, 211.0)
K_L0 = mm(493.0, 252.0, 211.0)
P_R0 = mm(493.0, -28.0, 211.0)
K_R0 = mm(493.0,-252.0, 211.0)

def build_tie_rod_assembly(name, P0, K0):
    # Tube between P0 and K0 (8mm OD aluminum tube, cut 160mm centered between eyes)
    mid = 0.5 * (P0 + K0)
    vec = K0 - P0
    L = vec.length
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=4.0*SCALE, depth=L - 28.0*SCALE, location=mid)
    tube = bpy.context.active_object
    tube.name = name + "_tube"
    q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
    tube.rotation_mode = 'QUATERNION'
    tube.rotation_quaternion = q
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    tube.data.materials.append(mat_tube)

    # Import 2 clevis ends (at rest clevis eye is at origin, socket extends along +Y)
    c1 = import_mm_stl(os.path.join(ASM_DIR, "tie_rod_clevis_end.stl"), name + "_c1", mat_petg)
    q1 = Vector((0, 1, 0)).rotation_difference(vec.normalized())
    c1.data.transform(Matrix.Translation(P0) @ q1.to_matrix().to_4x4())

    c2 = import_mm_stl(os.path.join(ASM_DIR, "tie_rod_clevis_end.stl"), name + "_c2", mat_petg)
    q2 = Vector((0, 1, 0)).rotation_difference((-vec).normalized())
    c2.data.transform(Matrix.Translation(K0) @ q2.to_matrix().to_4x4())

    # Join into one rigid assembly with preserved materials
    bpy.ops.object.select_all(action='DESELECT')
    for o in (tube, c1, c2):
        o.select_set(True)
    bpy.context.view_layer.objects.active = tube
    bpy.ops.object.join()
    rod = bpy.context.active_object
    rod.name = name
    return rod

tie_rod_L = build_tie_rod_assembly("metal_tie_rod_L", P_L0, K_L0)
tie_rod_R = build_tie_rod_assembly("metal_tie_rod_R", P_R0, K_R0)

# Studio floor at Z = 0
bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0.0, 0.0, -0.001))
floor = bpy.context.active_object
floor.name = "StudioFloor"
floor.data.materials.append(mat_floor)

# Lighting
def add_area_light(name, loc, target, energy, size, color=(1.0, 1.0, 1.0)):
    ld = bpy.data.lights.new(name, type='AREA')
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return lo

add_area_light("KeyLight",  (1.5, -1.2, 1.8), (0.35, 0.0, 0.25), energy=150, size=1.4, color=(1.0, 0.98, 0.95))
add_area_light("FillLight", (1.6,  1.2, 1.1), (0.35, 0.0, 0.25), energy=75,  size=1.6, color=(0.88, 0.93, 1.0))
add_area_light("RimLight",  (-0.8, 0.0, 1.5), (0.35, 0.0, 0.25), energy=95,  size=1.5, color=(1.0, 1.0, 1.0))

# Front-quarter camera focused on the cart front + steering linkage + both front wheels
cam_data = bpy.data.cameras.new("MainCam")
cam_data.lens = 38.0
cam_obj = bpy.data.objects.new("MainCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_loc = Vector((1.38, -0.82, 0.50))
cam_target = Vector((0.30, 0.0, 0.22))
cam_obj.location = cam_loc
cam_obj.rotation_euler = (cam_target - cam_loc).to_track_quat('-Z', 'Y').to_euler()

# === EXACT PLANAR ACKERMANN KINEMATICS ===
LEN_L = (K_L0 - P_L0).length
LEN_R = (K_R0 - P_R0).length

def solve_caster_angle(stem_x, stem_y, K0, P1, target_len):
    def err(phi):
        K1 = rot_z_about(stem_x, stem_y, phi) @ K0
        return (K1 - P1).length - target_len
    a, b = -0.85, 0.85
    steps = 80
    prev_phi, prev_e = a, err(a)
    bracket = None
    for i in range(1, steps + 1):
        phi = a + (b - a) * i / steps
        e = err(phi)
        if prev_e * e <= 0.0:
            if bracket is None or abs(phi) < abs(bracket[1]):
                bracket = (prev_phi, phi, prev_e, e)
        prev_phi, prev_e = phi, e
    if bracket is not None:
        lo, hi, elo, ehi = bracket
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            em = err(mid)
            if elo * em <= 0.0:
                hi, ehi = mid, em
            else:
                lo, elo = mid, em
        return 0.5 * (lo + hi)
    return 0.0

def rod_matrix(P0, K0, P1, K1):
    v0 = (K0 - P0).normalized()
    v1 = (K1 - P1).normalized()
    q = v0.rotation_difference(v1)
    return Matrix.Translation(P1) @ q.to_matrix().to_4x4() @ Matrix.Translation(-P0)

TOTAL_FRAMES = 120
scene.frame_start = 1
scene.frame_end = TOTAL_FRAMES
MAX_STEER_DEG = 34.0

for frame in range(1, TOTAL_FRAMES + 1):
    t = (frame - 1) / float(TOTAL_FRAMES)
    theta = math.radians(MAX_STEER_DEG) * math.sin(2.0 * math.pi * t)

    M_pit = rot_z_about(455.0, 0.0, theta)
    P_L1 = M_pit @ P_L0
    P_R1 = M_pit @ P_R0

    phi_L = solve_caster_angle(415.0,  235.0, K_L0, P_L1, LEN_L)
    phi_R = solve_caster_angle(415.0, -235.0, K_R0, P_R1, LEN_R)

    M_L = rot_z_about(415.0,  235.0, phi_L)
    M_R = rot_z_about(415.0, -235.0, phi_R)

    K_L1 = M_L @ K_L0
    K_R1 = M_R @ K_R0

    M_rod_L = rod_matrix(P_L0, K_L0, P_L1, K_L1)
    M_rod_R = rod_matrix(P_R0, K_R0, P_R1, K_R1)

    for obj, M in (
        (pitman, M_pit),
        (caster_FL, M_L),
        (arm_L, M_L),
        (caster_FR, M_R),
        (arm_R, M_R),
        (tie_rod_L, M_rod_L),
        (tie_rod_R, M_rod_R),
    ):
        obj.matrix_world = M
        obj.keyframe_insert(data_path="location", frame=frame)
        obj.rotation_mode = 'QUATERNION'
        obj.rotation_quaternion = M.to_quaternion()
        obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)

if TEST_ONLY:
    for fnum in (1, 31, 91):
        scene.frame_set(fnum)
        scene.render.filepath = os.path.join(FRAMES_DIR, f"test_{fnum:03d}.png")
        bpy.ops.render.render(write_still=True)
    print("CART_TEST_DONE")
else:
    scene.render.filepath = os.path.join(FRAMES_DIR, "frame_")
    bpy.ops.render.render(animation=True)
    print("CART_ANIM_DONE")
