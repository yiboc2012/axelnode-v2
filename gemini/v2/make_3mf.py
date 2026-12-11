"""Pack every print_stl part (4x clevis) into one Bambu-ready 3MF, laid out on a 256 mm plate."""
import os, struct, zipfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PRINT_DIR = os.path.join(HERE, "print_stl")
OUT_3MF = os.path.join(HERE, "cart_ds51150_pitman_kit.3mf")

PARTS = [
    ("outboard_fork_arm_L", "outboard_fork_arm_L.stl"),
    ("outboard_fork_arm_R", "outboard_fork_arm_R.stl"),
    ("servo_rail_mount_body", "servo_rail_mount_body.stl"),
    ("pitman_arm_ds51150", "pitman_arm_ds51150.stl"),
    ("rail_clamp_cap_L", "rail_clamp_cap_L.stl"),
    ("rail_clamp_cap_R", "rail_clamp_cap_R.stl"),
    ("tie_rod_clevis_end_1", "tie_rod_clevis_end.stl"),
    ("tie_rod_clevis_end_2", "tie_rod_clevis_end.stl"),
    ("tie_rod_clevis_end_3", "tie_rod_clevis_end.stl"),
    ("tie_rod_clevis_end_4", "tie_rod_clevis_end.stl"),
    ("T4_outboard_bolt_template", "T4_outboard_bolt_template.stl"),
]

def read_stl(path):
    verts, vmap, tris = [], {}, []
    with open(path, "rb") as f:
        f.read(80)
        n = struct.unpack("<I", f.read(4))[0]
        for _ in range(n):
            d = struct.unpack("<12fH", f.read(50))
            tri = []
            for i in (3, 6, 9):
                key = (round(d[i], 4), round(d[i + 1], 4), round(d[i + 2], 4))
                if key not in vmap:
                    vmap[key] = len(verts)
                    verts.append(key)
                tri.append(vmap[key])
            if len(set(tri)) == 3:
                tris.append(tri)
    xs, ys = [v[0] for v in verts], [v[1] for v in verts]
    return verts, tris, max(xs) - min(xs), max(ys) - min(ys)

NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
ET.register_namespace("", NS)
model = ET.Element(f"{{{NS}}}model", {"unit": "millimeter"})
res = ET.SubElement(model, f"{{{NS}}}resources")
build = ET.SubElement(model, f"{{{NS}}}build")

x, y, row, GAP, MAXW = 8.0, 8.0, 0.0, 6.0, 248.0
for oid, (label, fn) in enumerate(PARTS, 1):
    verts, tris, w, d = read_stl(os.path.join(PRINT_DIR, fn))
    if x + w > MAXW and x > 8.0:
        x, y, row = 8.0, y + row + GAP, 0.0
    o = ET.SubElement(res, f"{{{NS}}}object", {"id": str(oid), "type": "model", "name": label})
    m = ET.SubElement(o, f"{{{NS}}}mesh")
    vs = ET.SubElement(m, f"{{{NS}}}vertices")
    for vx, vy, vz in verts:
        ET.SubElement(vs, f"{{{NS}}}vertex", {"x": f"{vx:.4f}", "y": f"{vy:.4f}", "z": f"{vz:.4f}"})
    ts = ET.SubElement(m, f"{{{NS}}}triangles")
    for a, b, c in tris:
        ET.SubElement(ts, f"{{{NS}}}triangle", {"v1": str(a), "v2": str(b), "v3": str(c)})
    ET.SubElement(build, f"{{{NS}}}item", {"objectid": str(oid), "transform": f"1 0 0 0 1 0 0 0 1 {x:.3f} {y:.3f} 0"})
    x += w + GAP
    row = max(row, d)

CT = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
with zipfile.ZipFile(OUT_3MF, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", CT)
    z.writestr("_rels/.rels", RELS)
    z.writestr("3D/3dmodel.model", ET.tostring(model, encoding="utf-8", xml_declaration=True))
print("WROTE", OUT_3MF, "layout depth used:", round(y + row, 1), "mm")
