import bpy, os, math
from mathutils import Vector, Matrix

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "print_stl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "print_preview.png")
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.91, 0.93, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.25

mat = bpy.data.materials.new("PETG"); mat.use_nodes = True
b = mat.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.1, 0.42, 0.85, 1); b.inputs["Roughness"].default_value = 0.4

files = sorted(f for f in os.listdir(D) if f.endswith(".stl"))
x = 0.0; y = 0.0; row = 0.0; S = 0.001
for f in files:
    bpy.ops.wm.stl_import(filepath=os.path.join(D, f))
    o = bpy.context.active_object
    o.data.transform(Matrix.Scale(S, 4))
    o.data.materials.append(mat)
    for p in o.data.polygons: p.use_smooth = False
    vs = [v.co for v in o.data.vertices]
    dims = Vector((max(v.x for v in vs) - min(v.x for v in vs), max(v.y for v in vs) - min(v.y for v in vs), 0))
    if x + dims.x > 0.42:
        x = 0.0; y += row + 0.03; row = 0.0
    o.location = (x, y, 0)
    x += dims.x + 0.03; row = max(row, dims.y)

bpy.ops.mesh.primitive_plane_add(size=3, location=(0.2, 0.15, 0))
fl = bpy.data.materials.new("F"); fl.use_nodes = True
fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.82, 0.83, 0.85, 1)
bpy.context.active_object.data.materials.append(fl)

for loc, e in (((0.6, -0.4, 0.9), 40), ((-0.3, 0.6, 0.7), 18)):
    ld = bpy.data.lights.new("L", 'AREA'); ld.energy = e; ld.size = 1.0
    lo = bpy.data.objects.new("L", ld); sc.collection.objects.link(lo); lo.location = loc
    lo.rotation_euler = (Vector((0.2, 0.15, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

cd = bpy.data.cameras.new("C"); cd.lens = 35
co = bpy.data.objects.new("C", cd); sc.collection.objects.link(co); sc.camera = co
co.location = (0.21, -0.32, 0.48)
co.rotation_euler = (Vector((0.21, 0.17, 0.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
