"""Servo rack-and-pinion steering candidates for the cart's front casters.

Run headless (writes STLs, an assembly file and a fit report next to this script):
    /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd cad/steering/build_steering.py

It reuses the cart's dimensions from ../build_kart_model.py, so the linkages follow any
change made there. The servo and horn numbers in SERVO / HORN are not published for the
DS5160; measure yours and edit them before printing the pinion and servo mount.

Frame and units match the cart model: mm, origin on the ground at the cart centre,
+X toward the front (handle end), +Y left, +Z up. Steering assumes the front casters run
trailing: axle behind the stem when the cart moves forward.

Candidates
    A  Front rack, Ackermann tie rods. Rack in a printed channel ahead of the front stems.
    B  Full-width tie bar. One bar spans both casters through slots; parallel steering.
    C  Rod-guided rack. Like A, but the rack rides on two 8 mm rods with LM8UU bearings.
    D  Under-floor rack. Rack behind the front stems under the floor; servo hangs below.

Environment overrides:
    STEER_DUMP_DIR   also dump tessellated parts per candidate for rendering
    STEER_ONLY       build just one candidate letter (A-D)
"""
import json
import math
import os

import FreeCAD as App
import Mesh
import MeshPart
import Part
from FreeCAD import Placement, Rotation, Vector as V

PROJECT = os.environ.get("KART_PROJECT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.join(PROJECT, "cad", "steering")
DUMP_DIR = os.environ.get("STEER_DUMP_DIR")
ONLY = os.environ.get("STEER_ONLY")

os.environ["KART_IMPORT_ONLY"] = "1"
K = {"__name__": "kart_model", "__file__": os.path.join(PROJECT, "cad", "build_kart_model.py")}
with open(os.path.join(PROJECT, "cad", "build_kart_model.py")) as fh:
    exec(compile(fh.read(), "build_kart_model.py", "exec"), K)
D = K["D"]
tube, box, fuse_all, compound = K["tube"], K["box"], K["fuse_all"], K["compound"]

# --- what to measure on your parts (defaults are guesses) ------------------------------
SERVO = {
    "body_w": 30.0,           # across the body, perpendicular to the length
    "body_l": 65.0,           # body length, not counting mounting tabs
    "body_h": 48.0,           # top face (spline side) to bottom face
    "shaft_from_end": 16.0,   # output shaft centre to the nearer end of the body
}
HORN = {
    "hub_d": 16.5,   # round boss around the spline, plus clearance
    "arm_w": 14.5,   # arm width, plus clearance (aluminium 18T horn: 13.9 mm at its widest)
    "arm_len": 30.0, # spline centre to the arm tip
    "t": 5.0,        # thickness of the arm horn
}
GEAR = {"module": 2.0, "teeth": 26, "face": 14.0, "pressure_deg": 20.0, "backlash": 0.25}
CLR = 0.3              # sliding clearance for printed fits
RACK_CLR = 0.5         # rack in its channel (T1 test: 0.3 was too tight)
BRIDGE_SAG = 0.3       # extra room under the channel's bridged roof, which droops a little
FOOT_RELIEF = 0.6      # notch in the channel's floor corners for the rack's flared first layers
NUB_RELIEF = (3.5, 2.0)  # servo deck: recess inset from the body edges, and its depth
CLAMP_GAP = 1.0        # gap left between rail saddle and cap, so the bolts squeeze the tube
PIN_HOLE = 5.3         # M5 pivot bolts
STEER_MAX_DEG = 30.0   # inner-wheel lock used to size travel
TRAVEL_MARGIN = 3.0    # extra rack travel beyond STEER_MAX_DEG before anything binds

# --- cart references ---------------------------------------------------------------
STEM_X = D["front_stem_x"]
STEM_Y = D["wheel_y"]
PLATE_Z = D["wheel_r"] + D["fork_drop"]           # top of the fork plate
TRAIL = D["front_trail"]
REAR_AXLE_X = D["rear_stem_x"] + D["rear_trail"]
WHEELBASE = STEM_X - REAR_AXLE_X                   # steering axis to rear axle
# Front base tube: rectangular, (x, z, width front-to-back, height).
FRONT_RAIL = (D["front_base_x"], D["base_z"], D["front_rail_w"], D["front_rail_h"])
CROSS_RAIL = (356.0 * K["SX"], D["base_z"], D["cross_d"])
LINER_X = D["liner_x"]

# Link plane: arms sit under the fork plate, above the tyre top (Z 196); tie rod eyes and
# slots sit just below the arm and rack bosses.
ARM_Z = (PLATE_Z - 13.5, PLATE_Z - 5.5)   # 207..215
EYE_Z = (ARM_Z[0] - 8.5, ARM_Z[0] - 0.5)  # 198.5..206.5
RACK_Z = (PLATE_Z - 18.5, PLATE_Z - 4.5)  # 202..216

# Holes drilled through both fork cheeks to bolt the arm block in (fork-local, see jig).
# M4 bolts; the two holes sit one above the other with a 2 mm web between them.
ARM_HOLES_LOCAL = [(19.0, -8.0), (19.0, -14.5)]   # (distance from stem, depth below plate)
ARM_BOLT_HOLE = 4.4
ARM_BLOCK = {"x0": 12.0, "x1": 30.0, "z0": -19.0, "z1": -3.3}
CHEEK_GAP = D["fork_outer_y"] - 2 * D["fork_t"]   # 63 between the cheeks

# Candidate A's arms bolt to a plate on the outside of each fork, held by two bolts already
# on the caster: the wheel axle bolt and the wheel lock's pivot bolt (both swapped for longer
# ones). No drilling, and the lock still works. Positions are from the cart model, which
# took them from photos: check them with the T4 template and correct them here.
FORK_PLATE = {
    "axle_d": 8.0,            # axle bolt diameter (model; measure)
    "pivot_d": 6.0,           # lock pivot bolt diameter (model; measure)
    "pivot_fwd": 85.0 - D["front_trail"],   # pivot ahead of the stem centre, 46.9 (estimate)
    "pivot_drop": 40.6,       # pivot below the top of the fork plate (estimate)
    "standoff": 2.0,          # plate's bosses hold it this far off the cheek (clears the pressed rib)
    "t": 8.5,                 # plate thickness
    "boss_r": 10.0,           # boss radius around each bolt
}
TIP_CLEAR_X = 20.0   # plate kept out of the link plane this far behind the arm tip


# --- geometry helpers ----------------------------------------------------------------

def prism_xy(points, z0, z1):
    pts = [V(x, y, z0) for x, y in points]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, z1 - z0))


def vcyl(x, y, r, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def hull2d(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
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


def circle_pts(cx, cy, r, n=28):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def hex_pocket_z(x, y, af, z0, z1, rot=0.0):
    r = af / 2.0 / math.cos(math.radians(30))
    pts = [(x + r * math.cos(math.radians(60 * i + rot)), y + r * math.sin(math.radians(60 * i + rot))) for i in range(6)]
    return prism_xy(pts, z0, z1)


def mirror_y(shape):
    return shape.mirror(V(0, 0, 0), V(0, 1, 0))


# --- gears ---------------------------------------------------------------------------

def pinion_profile(m, z, pa_deg, backlash):
    pa = math.radians(pa_deg)
    rp, rb = m * z / 2.0, m * z / 2.0 * math.cos(pa)
    ra, rf = rp + m, rp - 1.25 * m
    inv = lambda a: math.tan(a) - a
    half = (math.pi * m / 2.0 - backlash / 2.0) / (2.0 * rp)   # half tooth angle at pitch

    def flank_angle(r):
        r = max(r, rb)
        return half + inv(pa) - inv(math.acos(rb / r))
    radii = [max(rf, rb) + (ra - max(rf, rb)) * i / 10 for i in range(11)]
    pts = []
    for k in range(z):
        c = math.pi + 2 * math.pi * k / z     # tooth 0 points toward -X, at the rack
        right = [(rf, c - flank_angle(rb))] + [(r, c - flank_angle(r)) for r in radii]
        left = [(r, c + flank_angle(r)) for r in reversed(radii)] + [(rf, c + flank_angle(rb))]
        for r, a in right + left:
            pts.append((r * math.cos(a), r * math.sin(a)))
        nxt = c + 2 * math.pi / z - flank_angle(rb)
        a0 = c + flank_angle(rb)
        for i in range(1, 4):
            a = a0 + (nxt - a0) * i / 4
            pts.append((rf * math.cos(a), rf * math.sin(a)))
    return pts, rp, ra


def make_pinion(axis_x, axis_y, z0, servo_up=True, horn_deg=0.0):
    """Involute pinion with a hub that takes the servo's arm horn. Built servo-up, then
    mirrored about the face mid-plane when the servo hangs below."""
    m, z, face = GEAR["module"], GEAR["teeth"], GEAR["face"]
    pts, rp, ra = pinion_profile(m, z, GEAR["pressure_deg"], GEAR["backlash"])
    gear = prism_xy([(axis_x + x, axis_y + y) for x, y in pts], z0, z0 + face)
    hub_h = 8.5
    hub = vcyl(axis_x, axis_y, 22.0, z0 + face, z0 + face + hub_h)
    p = fuse_all([gear, hub])
    top = z0 + face + hub_h
    # Pocket for the horn: round boss plus the arm, toward +X (away from the servo body).
    pocket = [vcyl(axis_x, axis_y, HORN["hub_d"] / 2, top - 4.0, top + 1)]
    # The arm slot runs out through the side of the hub, so an arm of any length fits.
    pocket.append(box(axis_x, axis_x + 30.0, axis_y - HORN["arm_w"] / 2, axis_y + HORN["arm_w"] / 2, top - 4.0, top + 1))
    pocket = compound(pocket)
    pocket.rotate(V(axis_x, axis_y, 0), V(0, 0, 1), horn_deg)
    p = p.cut(pocket)
    # Centre screw from below: a longer screw through the pinion and horn into the spline.
    p = p.cut(vcyl(axis_x, axis_y, 1.8, z0 - 1, top + 1)).cut(vcyl(axis_x, axis_y, 3.3, z0 - 1, z0 + 6))
    if not servo_up:
        p = p.mirror(V(0, 0, z0 + face / 2), V(0, 0, 1))
    return p, rp, top


def make_rack(pitch_x, y0, y1, z0, z1, teeth_y, teeth_dir=1):
    """Rack along Y, teeth facing +X (teeth_dir=-1: facing -X), pitch line at pitch_x. A tooth
    space sits at Y=0 so a pinion tooth meshes at the centre position."""
    m, pa = GEAR["module"], math.radians(GEAR["pressure_deg"])
    p = math.pi * m
    h = (p / 2 - GEAR["backlash"] / 2) / 2
    body = box(pitch_x - 1.25 * m - 10.0, pitch_x - 1.25 * m, y0, y1, z0, z1)
    teeth = []
    k = 0
    while True:
        done = True
        for c in (p / 2 + k * p, -(p / 2 + k * p)):
            if abs(c) <= teeth_y:
                done = False
                a, b = h + 1.25 * m * math.tan(pa), h - m * math.tan(pa)
                teeth.append(prism_xy([(pitch_x - 1.25 * m, c - a), (pitch_x + m, c - b),
                                       (pitch_x + m, c + b), (pitch_x - 1.25 * m, c + a)], z0, z1))
        if done:
            break
        k += 1
    rack = fuse_all([body] + teeth)
    return rack if teeth_dir > 0 else rack.mirror(V(pitch_x, 0, 0), V(1, 0, 0))


# --- kinematics ----------------------------------------------------------------------

def arm_tip(side, base_dir, alpha_deg, delta_deg=0.0, arm_len=55.0):
    """Arm tip for the caster on `side` (+1 left, -1 right). base_dir +1 = arm points
    forward (leading), -1 = rearward (trailing). alpha tilts the tip outward (+) or inward."""
    a0 = (0.0 if base_dir > 0 else math.pi) + side * math.radians(alpha_deg) * base_dir
    a = a0 + math.radians(delta_deg)
    return (STEM_X + arm_len * math.cos(a), side * STEM_Y + arm_len * math.sin(a))


def solve_delta(side, base_dir, alpha_deg, pivot, tie_len, arm_len):
    """Wheel angle (deg, + turns left) that puts the arm tip tie_len from the rack pivot."""
    def f(d):
        t = arm_tip(side, base_dir, alpha_deg, d, arm_len)
        return math.hypot(t[0] - pivot[0], t[1] - pivot[1]) - tie_len
    best = None
    prev_d, prev_v = -60.0, f(-60.0)
    d = -60.0
    while d < 60.0:
        d += 0.5
        v = f(d)
        if prev_v * v <= 0:
            lo, hi = prev_d, d
            for _ in range(50):
                mid = (lo + hi) / 2
                if f(lo) * f(mid) <= 0:
                    hi = mid
                else:
                    lo = mid
            root = (lo + hi) / 2
            if best is None or abs(root) < abs(best):
                best = root
        prev_d, prev_v = d, v
    return best


class Linkage:
    """Steering geometry for one candidate: arm direction and length, rack pivots, tie rods.
    pivot_dx moves the rack pivots ahead of (+) or behind (-) the arm tips, which keeps the
    tie rods clear of the forks at full lock (solved in the design notes)."""

    def __init__(self, base_dir, alpha_deg, pivot_y, tie_rods=True, arm_len=55.0, pivot_dx=0.0):
        self.base_dir, self.alpha, self.tie_rods, self.arm_len = base_dir, alpha_deg, tie_rods, arm_len
        t0 = arm_tip(1, base_dir, alpha_deg, 0.0, arm_len)
        self.pivot_x = t0[0] + pivot_dx
        self.pivot_y = pivot_y
        self.tie_len = math.hypot(t0[0] - self.pivot_x, t0[1] - pivot_y) if tie_rods else None

    def tip(self, side, delta=0.0):
        return arm_tip(side, self.base_dir, self.alpha, delta, self.arm_len)

    def angles(self, s):
        """(left, right) wheel angles in degrees for rack shift s (+Y)."""
        if not self.tie_rods:
            d = math.degrees(math.asin(max(-1.0, min(1.0, s / self.arm_len))))
            return d, d
        return tuple(solve_delta(side, self.base_dir, self.alpha,
                                 (self.pivot_x, side * self.pivot_y + s), self.tie_len, self.arm_len) for side in (1, -1))

    def inner_outer(self, s):
        dl, dr = self.angles(s)
        if dl is None or dr is None:      # past the linkage's reach: treat as beyond full lock
            return 999.0, 999.0
        return max(abs(dl), abs(dr)), min(abs(dl), abs(dr))

    def shift_for(self, inner_deg):
        """Rack shift (magnitude) that turns the inner wheel to inner_deg. Works for both
        linkage directions: a trailing linkage turns the wheels the other way for +s."""
        lo, hi = 0.0, 60.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if self.inner_outer(mid)[0] < inner_deg:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    def ackermann_error(self, inner_max=STEER_MAX_DEG):
        worst = 0.0
        s_max = self.shift_for(inner_max)
        for i in range(1, 21):
            s = s_max * i / 20
            inner, outer = self.inner_outer(s)
            ideal = math.degrees(math.atan(1 / (1 / math.tan(math.radians(inner)) + 2 * STEM_Y / WHEELBASE)))
            worst = max(worst, abs(outer - ideal))
        return worst


# --- shared printed parts ------------------------------------------------------------

def make_arm(linkage, side, slot_pin=False):
    """Steering arm for one caster, at the straight-ahead pose, in cart coordinates.
    A block fills the fork channel under the top plate and is bolted through both cheeks;
    the arm runs out of the open end of the fork to the pivot boss."""
    bd = linkage.base_dir
    sy = side * STEM_Y
    # Block sits on the side of the stem away from the axle (leading arms) or on the axle
    # side (trailing arms). The axle is behind the stem (-X) when the caster trails.
    sgn = 1.0 if bd > 0 else -1.0
    bx0, bx1 = sorted((STEM_X + sgn * ARM_BLOCK["x0"], STEM_X + sgn * ARM_BLOCK["x1"]))
    half = CHEEK_GAP / 2 - 0.2
    block = box(bx0, bx1, sy - half, sy + half, PLATE_Z + ARM_BLOCK["z0"], PLATE_Z + ARM_BLOCK["z1"])
    tip = linkage.tip(side)
    # Straight 20 mm bar from inside the block out to the tip boss. Its edges cross the
    # block faces well away from the corners, which keeps the exported mesh clean.
    ux, uy = tip[0] - STEM_X, tip[1] - sy
    n = math.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    nx, ny = -uy, ux
    w = 10.0
    start = (STEM_X + ux * 15.0, sy + uy * 15.0)
    bar = [(start[0] - nx * w, start[1] - ny * w), (tip[0] - nx * w, tip[1] - ny * w),
           (tip[0] + nx * w, tip[1] + ny * w), (start[0] + nx * w, start[1] + ny * w)]

    def bar_solid(z0, z1):
        return prism_xy(bar, z0, z1).fuse(vcyl(tip[0], tip[1], 11.0, z0, z1)).removeSplitter()
    beam = bar_solid(ARM_Z[0], ARM_Z[1] + 2.0)
    # Outside the fork the beam can grow up to just under the corner block.
    edge = STEM_X + sgn * (D["fork_plate_x"] / 2 + 1.5)
    keep = box(edge, edge + sgn * 200, sy - 200, sy + 200, 0, 400) if sgn > 0 else box(edge - 200, edge, sy - 200, sy + 200, 0, 400)
    upper = bar_solid(ARM_Z[1] + 1.0, PLATE_Z).common(keep)
    arm = fuse_all([block, beam, upper])
    for dx, dz in ARM_HOLES_LOCAL:
        x = STEM_X + sgn * dx
        arm = arm.cut(Part.makeCylinder(ARM_BOLT_HOLE / 2, 80, V(x, sy - 40, PLATE_Z + dz), V(0, 1, 0)))
    arm = arm.cut(vcyl(tip[0], tip[1], PIN_HOLE / 2, ARM_Z[0] - 1, PLATE_Z + 1))
    # Counterbore for the M5 head from the top of the tip boss.
    arm = arm.cut(vcyl(tip[0], tip[1], 4.6, PLATE_Z - 4.0, PLATE_Z + 1))
    return arm.removeSplitter(), tip


def fork_plate_outline(tip_x):
    """Side-plate outline in the X-Z plane (cart coordinates, straight-ahead pose)."""
    fp = FORK_PLATE
    ax, az = STEM_X - TRAIL, PLATE_Z - D["fork_drop"]
    px, pz = STEM_X + fp["pivot_fwd"], PLATE_Z - fp["pivot_drop"]
    r = fp["boss_r"]
    pts = circle_pts(ax, az, r) + circle_pts(px, pz, r)
    pts += [(px - r, ARM_Z[0]), (px - r, PLATE_Z - 0.5), (tip_x, ARM_Z[0]), (tip_x, PLATE_Z - 0.5)]
    return hull2d(pts), (ax, az), (px, pz)


def xz_prism(points, y0, y1):
    pts = [V(x, y0, z) for x, z in points]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, y1 - y0, 0))


def make_fork_plate_arm(linkage, side):
    """Steering arm for candidate A: a plate on the outer face of the fork's outboard cheek,
    bolted through the axle bolt and the lock's pivot bolt, with the arm's pivot boss at its
    top front corner. Returns (arm, tip) in cart coordinates at the straight-ahead pose."""
    fp = FORK_PLATE
    sy = side * STEM_Y
    cheek = D["fork_outer_y"] / 2.0
    tip = linkage.tip(side)
    outline, (ax, az), (px, pz) = fork_plate_outline(tip[0])
    y_in, y_out = sy + side * (cheek + fp["standoff"]), sy + side * (cheek + fp["standoff"] + fp["t"])
    plate = xz_prism(outline, min(y_in, y_out), max(y_in, y_out))
    # Bosses that bear on the cheek around each bolt, leaving the pressed rib clear.
    y_c = sy + side * cheek
    bosses = [Part.makeCylinder(fp["boss_r"], abs(y_out - y_c), V(x, min(y_c, y_out), z), V(0, 1, 0))
              for x, z in ((ax, az), (px, pz))]
    # Arm pivot boss: a disc around the tip pin, trimmed flush with the plate's outer face.
    disc = vcyl(tip[0], tip[1], 11.0, ARM_Z[0], PLATE_Z - 0.5)
    lo, hi = sorted((y_out, tip[1] - side * 30.0))
    disc = disc.common(box(tip[0] - 20, tip[0] + 20, lo, hi, 0, 400))
    # Fill between the plate and the disc so the boss is fully backed.
    web = box(px - fp["boss_r"], tip[0], min(y_in, tip[1]), max(y_in, tip[1]), ARM_Z[0], PLATE_Z - 0.5)
    arm = fuse_all([plate, disc, web] + bosses)
    # The tie rod end and rod pass under the arm's tip: keep the plate out of the link plane
    # there (between the pivot boss and the arm).
    nz0 = pz + fp["boss_r"] + 2.0
    arm = arm.cut(box(tip[0] - TIP_CLEAR_X, tip[0] + 30, sy - 120, sy + 120, nz0, ARM_Z[0]))
    for (x, z), d in (((ax, az), fp["axle_d"]), ((px, pz), fp["pivot_d"])):
        arm = arm.cut(Part.makeCylinder(d / 2 + 0.25, 200, V(x, sy - 100, z), V(0, 1, 0)))
    arm = arm.cut(vcyl(tip[0], tip[1], PIN_HOLE / 2, ARM_Z[0] - 1, PLATE_Z + 1))
    arm = arm.cut(vcyl(tip[0], tip[1], 4.6, PLATE_Z - 4.5, PLATE_Z + 1))     # M5 head counterbore
    return arm.removeSplitter(), tip


def make_fork_plate_template(linkage, side=1):
    """T4: a 3 mm slice of the plate's outline with the two bolt holes, to hold against the
    real fork and check where the axle and lock pivot bolts are."""
    fp = FORK_PLATE
    tip = linkage.tip(side)
    outline, (ax, az), (px, pz) = fork_plate_outline(tip[0])
    t = xz_prism(outline, 0.0, 3.0)
    for (x, z), d in (((ax, az), fp["axle_d"]), ((px, pz), fp["pivot_d"])):
        t = t.cut(Part.makeCylinder(d / 2 + 0.25, 10, V(x, -1, z), V(0, 1, 0)))
    # A notch marking the line of the fork's top plate.
    t = t.cut(box(STEM_X - 3, STEM_X + 3, -1, 4, PLATE_Z - 3.5, PLATE_Z + 1))
    return t


def make_tie_rod_end(at, toward):
    """Eye with an M5 pivot hole and a socket for M5 threaded rod (captive nut)."""
    ex, ey = at
    ang = math.atan2(toward[1] - ey, toward[0] - ex)
    z0, z1 = EYE_Z
    L = 26.0
    local = prism_xy(hull2d(circle_pts(0, 0, 8.0) + [(L, -6.0), (L, 6.0)]), z0, z1)
    local = local.cut(vcyl(0, 0, PIN_HOLE / 2, z0 - 1, z1 + 1))
    zc = (z0 + z1) / 2
    local = local.cut(Part.makeCylinder(2.6, 20.0, V(L - 18.0, 0, zc), V(1, 0, 0)))
    local = local.cut(box(L - 13.2, L - 8.8, -4.75, 4.75, zc - 2.7, z1 + 1))   # nut slot from above
    local.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(ang))
    local.translate(V(ex, ey, 0))
    return local


def tie_rod_rod(a, b):
    return tube((a[0], a[1], sum(EYE_Z) / 2), (b[0], b[1], sum(EYE_Z) / 2), 5.0)


def make_drill_jig():
    """Slides onto the fork from its open end and guides a 4.4 mm drill through both
    cheeks at the arm-bolt positions. Fork-local: stem at origin, plate top Z=0,
    open end toward -X."""
    outer = D["fork_outer_y"] / 2.0
    t = 6.0
    side_plates = [box(-34.0, -10.0, s * outer + (0 if s > 0 else -t), s * outer + (t if s > 0 else 0), -22.0, -3.6)
                   for s in (1, -1)]
    bridge = box(-44.0, -33.0, -outer - t, outer + t, -22.0, -3.6)
    tongue = box(-33.2, -24.0, -CHEEK_GAP / 2 + 0.3, CHEEK_GAP / 2 - 0.3, -16.0, -3.6)
    jig = fuse_all(side_plates + [bridge, tongue])
    for dx, dz in ARM_HOLES_LOCAL:
        jig = jig.cut(Part.makeCylinder(ARM_BOLT_HOLE / 2 + 0.1, 100, V(-dx, -50, dz), V(0, 1, 0)))
    return jig


# --- mounts --------------------------------------------------------------------------

def rail_half_x(rail):
    """Half the rail's front-to-back size plus fit clearance (round or rectangular rail)."""
    return (rail[2] / 2 + CLR) if len(rail) == 4 else (rail[2] / 2 + 0.15)


def rail_saddle(rail, ys, z_low, x_back, ziptie=False):
    """Blocks that run from the housing up to a frame rail, cradling its lower half, plus
    separate top caps. `rail` is (x, z, d) for a round tube or (x, z, w, h) for a
    rectangular one. A rectangular rail gets a square pocket; saddle and cap each stop
    CLAMP_GAP / 2 short of the tube centre, so the bolts squeeze the tube top and bottom.
    Returns (saddle blocks, separate top caps)."""
    rect = len(rail) == 4
    xr, zr = rail[0], rail[1]
    hx = rail_half_x(rail)
    if rect:
        hz = rail[3] / 2
        bore = box(xr - hx, xr + hx, -200, 200, zr - hz, zr + hz)
        split_lo, split_hi, cap_top = zr - CLAMP_GAP / 2, zr + CLAMP_GAP / 2, zr + hz + 4.0
        bolt_off = hx + 6.0          # keeps 2+ mm of wall between the nut slot and the pocket
    else:
        hz = hx
        bore = Part.makeCylinder(hx, 400, V(xr, -200, zr), V(0, 1, 0))
        split_lo, split_hi, cap_top = zr, zr, zr + hx + 4.0
        bolt_off = hx + 4.75
    half = bolt_off + 5.0
    blocks, caps = [], []
    for y0, y1 in ys:
        x0 = xr - half
        blk = box(x0, max(x_back, xr + half), y0, y1, z_low, split_lo).cut(bore)
        if ziptie:
            for dy in (0.3, 0.7):
                yc = y0 + (y1 - y0) * dy
                blk = blk.cut(box(x0 - 1, xr + half + 2, yc - 2.9, yc + 2.9, zr - hz - 4.5, zr - hz - 1.5))
        else:
            cap = box(x0, xr + half, y0, y1, split_hi, cap_top).cut(bore)
            nut_z = min(zr - 13.0, zr - hz + 2.0)
            for bx in (xr - bolt_off, xr + bolt_off):
                hole = vcyl(bx, (y0 + y1) / 2, 2.2, nut_z - 5.0, cap_top + 1)
                blk = blk.cut(hole).cut(box(bx - 3.6, bx + 3.6, y0 - 1, (y0 + y1) / 2 + 3.6, nut_z, nut_z + 3.2))
                cap = cap.cut(hole)
            caps.append(cap)
        blocks.append(blk)
    return blocks, caps


def make_servo_mount(axis_x, axis_y, deck_z0, sweep_deg, pads, servo_up=True, mid_z=None,
                     body_rot_deg=0.0, horn_c_deg=0.0, deck_world=None):
    """Deck the servo rests on face-down, with side fences, strap posts and a strap.
    The horn swings in a sector cut through the deck. Built servo-up with the body along
    +Y and the horn toward horn_c_deg, then turned body_rot_deg about the shaft (a multiple
    of 90) and, if the servo hangs below the rack, mirrored about mid_z."""
    bw, bl, bh = SERVO["body_w"], SERVO["body_l"], SERVO["body_h"]
    near = SERVO["shaft_from_end"]
    by0, by1 = axis_y - near, axis_y - near + bl

    def to_canon(box_w):
        """World box -> box in the unrotated build frame."""
        a = math.radians(-body_rot_deg)
        xs, ys = [], []
        for x, y in ((box_w[0], box_w[2]), (box_w[1], box_w[2]), (box_w[0], box_w[3]), (box_w[1], box_w[3])):
            dx, dy = x - axis_x, y - axis_y
            xs.append(axis_x + dx * math.cos(a) - dy * math.sin(a))
            ys.append(axis_y + dx * math.sin(a) + dy * math.cos(a))
        return (min(xs), max(xs), min(ys), max(ys))
    pads = [to_canon(p) for p in pads]
    if deck_world is not None:
        x0, x1, y0, y1 = to_canon(deck_world)
    else:
        x0 = min(p[0] for p in pads) - 2
        x1 = axis_x + bw / 2 + 16
        y0 = min(by0 - 10, min(p[2] for p in pads))
        y1 = max(by1 + 10, max(p[3] for p in pads))
    t = 4.0
    deck = box(x0, x1, y0, y1, deck_z0, deck_z0 + t)
    # Horn sector, centred on horn_c_deg, plus the round boss.
    r = HORN["arm_len"] + 5
    a = math.radians(sweep_deg + 12)
    hc = math.radians(horn_c_deg)
    sector = [(axis_x, axis_y)] + [(axis_x + r * math.cos(hc - a + 2 * a * i / 16), axis_y + r * math.sin(hc - a + 2 * a * i / 16)) for i in range(17)]
    deck = deck.cut(prism_xy(sector, deck_z0 - 1, deck_z0 + t + 1)).cut(vcyl(axis_x, axis_y, HORN["hub_d"] / 2 + 2.5, deck_z0 - 1, deck_z0 + t + 1))
    top = deck_z0 + t
    fx = bw / 2 + CLR
    # The +X fence and the strap posts stay clear of the horn sector cut through the deck.
    fences = [box(axis_x - fx - 3, axis_x - fx, by0, by1, top, top + 8), box(axis_x + fx, axis_x + fx + 3, axis_y + r + 2, by1, top, top + 8),
              box(axis_x - fx - 3, axis_x + fx + 3, by1 + CLR, by1 + CLR + 3, top, top + 8)]
    posts = []
    yc = by1 - 8.0
    for px in (axis_x - fx - 9, axis_x + fx + 9):
        post = box(px - 5, px + 5, yc - 5, yc + 5, top, top + bh)
        post = post.cut(vcyl(px, yc, 1.7, top + bh - 14, top + bh + 1))   # M4 heat-set or tap
        posts.append(post)
    mount = fuse_all([deck] + fences + posts)
    # Recess under the servo's face, leaving a rim to sit on, so bumps on the face (the
    # DS51150 has a round nub about 1 mm tall) don't hold the servo off the deck.
    ri, rd = NUB_RELIEF
    mount = mount.cut(box(axis_x - bw / 2 + ri, axis_x + bw / 2 - ri, by0 + ri, by1 - ri, top - rd, top + 1))
    for px0, px1, py0, py1 in pads:
        for hx in ((px0 + px1) / 2,):
            for hy in (py0 + 4.5, py1 - 4.5):
                mount = mount.cut(vcyl(hx, hy, 2.2, deck_z0 - 1, top + 1))
    strap = box(axis_x - fx - 15, axis_x + fx + 15, yc - 7, yc + 7, top + bh, top + bh + 6, 1.5)
    for px in (axis_x - fx - 9, axis_x + fx + 9):
        strap = strap.cut(vcyl(px, yc, 2.2, top + bh - 1, top + bh + 7))
    servo = box(axis_x - bw / 2, axis_x + bw / 2, by0, by1, top, top + bh)   # reference only
    if body_rot_deg:
        for shp in (mount, strap, servo):
            shp.rotate(V(axis_x, axis_y, 0), V(0, 0, 1), body_rot_deg)
    if not servo_up:
        mount, strap, servo = [s.mirror(V(0, 0, mid_z), V(0, 0, 1)) for s in (mount, strap, servo)]
    return mount, strap, servo


def channel_housing(pitch_x, half_y, z0, z1, servo_up=True, teeth_dir=1):
    """Printed channel the rack slides in: floor, back wall, and a closed tunnel at each end
    (roof bridged from the back wall to a front lip). The middle stays open for the pinion.
    The roofs are bridges, not overhangs, so the housing prints without supports.
    Returns the channel, its outer back face X and its servo-side face Z."""
    m = GEAR["module"]
    back = pitch_x - 1.25 * m - 10.0 - RACK_CLR
    front = pitch_x + m + RACK_CLR
    w = 3.5
    floor = z0 - RACK_CLR
    roof = z1 + RACK_CLR + BRIDGE_SAG
    face = z1 + RACK_CLR + 5.0
    base = box(back - w, front + 2.0, -half_y, half_y, floor - 5.0, floor)
    wall = box(back - w, back, -half_y, half_y, floor - 5.0, face)
    ends = [(34.0, half_y), (-half_y, -34.0)]
    lips = [box(front, front + 3.0, y0, y1, floor - 5.0, face) for y0, y1 in ends]
    roofs = [box(back - w, front + 3.0, y0, y1, roof, face) for y0, y1 in ends]
    chan = fuse_all([base, wall] + lips + roofs)
    # Relief notches where the floor meets the wall and lips: the rack's first layers
    # spread a little (elephant's foot) and would otherwise catch there.
    r = FOOT_RELIEF
    chan = chan.cut(box(back - r, back + 0.01, -half_y - 1, half_y + 1, floor - 0.01, floor + r))
    for y0, y1 in ends:
        chan = chan.cut(box(front - 0.01, front + r, y0 - 1, y1 + 1, floor - 0.01, floor + r))
    outer = back - w
    if teeth_dir < 0:
        chan = chan.mirror(V(pitch_x, 0, 0), V(1, 0, 0))
        outer = 2 * pitch_x - outer
    return chan, outer, face if servo_up else (z0 - RACK_CLR - 5.0)


def rack_envelope(pitch_x, teeth_dir=1):
    """X range of the rack's cross-section (body plus teeth). Anything on the rack outside
    it would not slide through the channel's end tunnels."""
    m = GEAR["module"]
    a, b = pitch_x - 1.25 * m - 10.0, pitch_x + m
    return (a, b) if teeth_dir > 0 else (2 * pitch_x - b, 2 * pitch_x - a)


# --- candidates ----------------------------------------------------------------------

def candidate_A(name="A", rod_guided=False):
    lk = Linkage(+1, 30.0, 54.0 if rod_guided else 90.0, arm_len=75.0, pivot_dx=15.0)
    # On the carriage the tie rod lugs travel past the pinion, so they sit further back.
    pitch_x = lk.pivot_x + (12.5 if rod_guided else 6.25)
    parts, hardware, refs = {}, [], {}
    s_need = lk.shift_for(STEER_MAX_DEG) + TRAVEL_MARGIN
    arms = {}
    for side, key in ((1, "L"), (-1, "R")):
        arm, tip = make_arm(lk, side)
        arms[key] = (arm, tip)
    parts["steering_arm_L"], parts["steering_arm_R"] = arms["L"][0], arms["R"][0]
    zc_mid = (RACK_Z[0] + RACK_Z[1]) / 2
    if not rod_guided:
        y_end = lk.pivot_y + 9.0
        rack = make_rack(pitch_x, -y_end, y_end, RACK_Z[0], RACK_Z[1], 60.0)
        # Ends: thin lug above the tie rod eye.
        for s in (1, -1):
            yy = s * lk.pivot_y
            cut_y0, cut_y1 = sorted((s * (lk.pivot_y - 18.0), s * (y_end + 1)))
            rack = rack.cut(box(pitch_x - 20, pitch_x + 5, cut_y0, cut_y1, RACK_Z[0] - 1, ARM_Z[0]))
            rack = rack.cut(box(pitch_x - 20, pitch_x + 5, cut_y0, cut_y1, ARM_Z[1], RACK_Z[1] + 1))
            rack = rack.fuse(vcyl(lk.pivot_x, yy, 8.0, ARM_Z[0], ARM_Z[1])).removeSplitter()
            rack = rack.cut(vcyl(lk.pivot_x, yy, PIN_HOLE / 2, ARM_Z[0] - 1, ARM_Z[1] + 1))
            rack = rack.cut(vcyl(lk.pivot_x, yy, 4.6, ARM_Z[1] - 3.2, ARM_Z[1] + 1))
        parts["rack"] = rack
        chan, back_x, face_z = channel_housing(pitch_x, 50.0, RACK_Z[0], RACK_Z[1])
        pads = []
        saddles, caps = rail_saddle(FRONT_RAIL, [(36.0, 54.0), (-54.0, -36.0)], RACK_Z[0] - RACK_CLR - 5.0, back_x)
        housing = fuse_all([chan] + saddles)
        for y0, y1 in ((36.0, 54.0), (-54.0, -36.0)):
            pad = box(back_x, pitch_x + 1.0, y0, y1, face_z, face_z + 5.0)
            housing = housing.fuse(pad)
            pads.append((back_x, pitch_x + 1.0, y0, y1))
        housing = housing.removeSplitter()
        deck_z = face_z + 5.0
        for x0, x1, y0, y1 in pads:
            for hy in (y0 + 4.5, y1 - 4.5):
                housing = housing.cut(vcyl((x0 + x1) / 2, hy, 1.7, deck_z - 12, deck_z + 1))
        parts["rack_housing"] = housing
        for i, c in enumerate(caps):
            parts[f"rail_clamp_cap_{i + 1}"] = c
        hardware += ["2x M4 x 35 bolts + nuts per rail clamp (4 total)", "4x M4 x 16 screws, deck to housing (tap 3.4 holes or heat-set inserts)"]
    else:
        # Rod-guided carriage.
        cy = 45.0
        car_back = pitch_x - 64.0
        car = make_rack(pitch_x, -cy, cy, RACK_Z[0], RACK_Z[1], cy)
        car = car.fuse(box(car_back, pitch_x - 2.5 - 10.0, -cy, cy, RACK_Z[0] - 3.0, RACK_Z[1] + 3.0)).removeSplitter()
        rods_x = (pitch_x - 36.0, pitch_x - 54.0)
        zc = zc_mid
        for rx in rods_x:
            car = car.cut(Part.makeCylinder(4.6, 200, V(rx, -100, zc), V(0, 1, 0)))
            car = car.cut(Part.makeCylinder(7.6, 48.4, V(rx, -24.2, zc), V(0, 1, 0)))
        for s in (1, -1):
            yy = s * lk.pivot_y
            ear = prism_xy(hull2d(circle_pts(lk.pivot_x, yy, 8.0) + [(lk.pivot_x - 8, s * (cy - 4)), (lk.pivot_x + 8, s * (cy - 4))]), ARM_Z[0], ARM_Z[1])
            car = car.fuse(ear).removeSplitter()
            car = car.cut(vcyl(lk.pivot_x, yy, PIN_HOLE / 2, ARM_Z[0] - 1, ARM_Z[1] + 1))
            car = car.cut(vcyl(lk.pivot_x, yy, 4.6, ARM_Z[1] - 3.2, ARM_Z[1] + 1))
        parts["rack_carriage"] = car
        brackets_y = [(104.0, 116.0), (-116.0, -104.0)]
        brk_front = pitch_x - 29.0      # stays behind the tie rods and their eyes at full lock
        saddles, caps = rail_saddle(FRONT_RAIL, brackets_y, RACK_Z[0] - 3.0, brk_front)
        pads = []
        face_z = RACK_Z[1] + 3.0 + 4.0
        bodies = []
        for (y0, y1), sad in zip(brackets_y, saddles):
            blk = box(car_back - 8.0, brk_front, y0, y1, RACK_Z[0] - 3.0, face_z + 5.0)
            b = fuse_all([blk, sad])
            for rx in rods_x:
                b = b.cut(Part.makeCylinder(4.1, 400, V(rx, -200, zc), V(0, 1, 0)))
                b = b.cut(vcyl(rx, (y0 + y1) / 2, 1.5, zc, face_z + 6))   # M3 set screw
            pads.append((car_back - 8.0, brk_front, y0, y1))
            bodies.append(b)
        deck_z = face_z + 5.0
        for i, b in enumerate(bodies):
            x0, x1, y0, y1 = pads[i]
            for hy in (y0 + 4.5, y1 - 4.5):
                b = b.cut(vcyl((x0 + x1) / 2, hy, 1.7, deck_z - 12, deck_z + 1))
            parts[f"rod_bracket_{'L' if i == 0 else 'R'}"] = b
        for i, c in enumerate(caps):
            parts[f"rail_clamp_cap_{i + 1}"] = c
        refs["guide_rods"] = compound([Part.makeCylinder(4.0, 232.0, V(rx, -116.0, zc), V(0, 1, 0)) for rx in rods_x])
        hardware += ["2x 8 mm smooth rod, 232 mm", "4x LM8UU linear bearings", "2x M3 set screws per bracket",
                     "2x M4 x 35 bolts + nuts per rail clamp (4 total)", "4x M4 x 16 screws, deck to brackets"]
    axis_x = pitch_x + GEAR["module"] * GEAR["teeth"] / 2
    pin, rp, hub_top = make_pinion(axis_x, 0.0, RACK_Z[0])
    parts["pinion"] = pin
    sweep = math.degrees(s_need / rp)
    mount, strap, servo = make_servo_mount(axis_x, 0.0, deck_z, sweep, pads)
    parts["servo_mount"], parts["servo_strap"] = mount, strap
    refs["servo_body"] = servo
    tie = {}
    for side, key in ((1, "L"), (-1, "R")):
        tip = arms[key][1]
        piv = (lk.pivot_x, side * lk.pivot_y)
        parts[f"tie_rod_end_{key}_arm"] = make_tie_rod_end(tip, piv)
        parts[f"tie_rod_end_{key}_rack"] = make_tie_rod_end(piv, tip)
        tie[key] = (tip, piv)
    hardware = ["2x M5 threaded rod, %.0f mm (tie rods; adjust length to toe)" % (lk.tie_len - 20.0),
                "4x M5 nuts (captive, in tie rod ends) + 4x M5 jam nuts",
                "2x M5 x 30 (arm tips) + 2x M5 x 25 (rack ends) pivot bolts, nylock nuts, washers",
                "4x M4 x 80 bolts + nylock nuts + washers, arm blocks through fork cheeks",
                "1x M3 (or M4) screw ~30 mm, pinion through horn into the spline"] + hardware
    return dict(name=name, linkage=lk, parts=parts, refs=refs, hardware=hardware, pitch_x=pitch_x,
                axis_x=axis_x, rp=rp, sweep=sweep, s_need=s_need, tie=tie, servo_up=True)


def candidate_A_tucked():
    """A with the pinion and servo between the rack and the cart's front tube. The rack
    teeth face the cart; the servo lies along the cart on a deck over the pinion and the
    rack channel, with its horn swinging toward the front tube under the deck."""
    lk = Linkage(+1, 30.0, 90.0, arm_len=75.0, pivot_dx=15.0)
    m = GEAR["module"]
    # The rack body, behind the teeth, carries the pivots. The pivot sits in the middle of the
    # rack's cross-section so its boss stays inside it and the rack slides through the tunnels.
    env_half = (1.25 * GEAR["module"] + 10.0 + GEAR["module"]) / 2      # 7.25
    pitch_x = lk.pivot_x - (env_half - GEAR["module"])                   # pivot_x - 5.25
    parts, refs = {}, {}
    arms = {}
    for side, key in ((1, "L"), (-1, "R")):
        arms[key] = make_fork_plate_arm(lk, side)
    parts["steering_arm_L"], parts["steering_arm_R"] = arms["L"][0], arms["R"][0]
    y_end = lk.pivot_y + 9.0
    rack = make_rack(pitch_x, -y_end, y_end, RACK_Z[0], RACK_Z[1], 60.0, teeth_dir=-1)
    ex0, ex1 = rack_envelope(pitch_x, -1)
    for s in (1, -1):
        yy = s * lk.pivot_y
        cut_y0, cut_y1 = sorted((s * (lk.pivot_y - 18.0), s * (y_end + 1)))
        rack = rack.cut(box(pitch_x - 5, pitch_x + 20, cut_y0, cut_y1, RACK_Z[0] - 1, ARM_Z[0]))
        rack = rack.cut(box(pitch_x - 5, pitch_x + 20, cut_y0, cut_y1, ARM_Z[1], RACK_Z[1] + 1))
        rack = rack.fuse(vcyl(lk.pivot_x, yy, env_half, ARM_Z[0], ARM_Z[1])).removeSplitter()
        rack = rack.cut(vcyl(lk.pivot_x, yy, PIN_HOLE / 2, ARM_Z[0] - 1, ARM_Z[1] + 1))
        rack = rack.cut(vcyl(lk.pivot_x, yy, 4.6, ARM_Z[1] - 3.2, ARM_Z[1] + 1))
    rack = rack.common(box(ex0, ex1, -500, 500, 0, 1000))
    parts["rack"] = rack
    chan, outer_x, face_z = channel_housing(pitch_x, 50.0, RACK_Z[0], RACK_Z[1], teeth_dir=-1)
    rp = m * GEAR["teeth"] / 2
    axis_x = pitch_x - rp
    xr = FRONT_RAIL[0]
    rr = rail_half_x(FRONT_RAIL)
    saddle_front = xr + rr + 11.0 if len(FRONT_RAIL) == 4 else xr + rr + 9.5
    ys = [(38.0, 56.0), (-56.0, -38.0)]
    zb0, zb1 = RACK_Z[0] - RACK_CLR - 5.0, face_z
    saddles, caps = rail_saddle(FRONT_RAIL, ys, zb0, saddle_front)
    # Low arms from the rail saddles forward to the channel, under the servo deck and
    # beside the pinion.
    links = [box(saddle_front - 1.0, pitch_x - m - RACK_CLR, y0, y1, zb0, zb1) for y0, y1 in ys]
    pads = []
    for y0, y1 in ys:
        pads.append((axis_x - 14.0, axis_x, y0, y1))
        yy0, yy1 = (y0, min(y1, 50.0)) if y0 > 0 else (max(y0, -50.0), y1)
        pads.append((pitch_x, outer_x, yy0, yy1))
    pad_solids = [box(x0, x1, y0, y1, face_z, face_z + 5.0) for x0, x1, y0, y1 in pads]
    housing = fuse_all([chan] + saddles + links + pad_solids)
    deck_z = face_z + 5.0
    for x0, x1, y0, y1 in pads:
        for hy in (y0 + 4.5, y1 - 4.5):
            housing = housing.cut(vcyl((x0 + x1) / 2, hy, 1.7, deck_z - 12, deck_z + 1))
    parts["rack_housing"] = housing
    for i, c in enumerate(caps):
        parts[f"rail_clamp_cap_{i + 1}"] = c
    pin, rp, _ = make_pinion(axis_x, 0.0, RACK_Z[0], horn_deg=180.0)
    parts["pinion"] = pin
    s_need = lk.shift_for(STEER_MAX_DEG) + TRAVEL_MARGIN
    sweep = math.degrees(s_need / rp)
    near = SERVO["shaft_from_end"]
    deck_world = (saddle_front + 0.5, axis_x - near + SERVO["body_l"] + 10.0, -56.0, 56.0)
    mount, strap, servo = make_servo_mount(axis_x, 0.0, deck_z, sweep, pads, body_rot_deg=-90.0,
                                           horn_c_deg=270.0, deck_world=deck_world)
    parts["servo_mount"], parts["servo_strap"] = mount, strap
    refs["servo_body"] = servo
    tie = {}
    for side, key in ((1, "L"), (-1, "R")):
        tip = arms[key][1]
        piv = (lk.pivot_x, side * lk.pivot_y)
        parts[f"tie_rod_end_{key}_arm"] = make_tie_rod_end(tip, piv)
        parts[f"tie_rod_end_{key}_rack"] = make_tie_rod_end(piv, tip)
        tie[key] = (tip, piv)
    hardware = ["2x M5 threaded rod, %.0f mm (tie rods; adjust length to toe)" % (lk.tie_len - 20.0),
                "4x M5 nuts (captive, in tie rod ends) + 4x M5 jam nuts",
                "2x M5 x 30 (arm tips) + 2x M5 x 25 (rack ends) pivot bolts, nylock nuts, washers",
                "2x axle bolts ~11 mm longer than the casters' own (8 mm in the model; match yours) + nylock nuts",
                "2x lock pivot bolts ~11 mm longer than the casters' own (6 mm in the model) + nylock nuts",
                "1x M3 (or M4) screw ~30 mm, pinion through horn into the spline",
                "2x M4 x 35 bolts + nuts per rail clamp (4 total)",
                "8x M4 x 16 screws, deck to housing (tap 3.4 holes or heat-set inserts)"]
    return dict(name="A", linkage=lk, parts=parts, refs=refs, hardware=hardware, pitch_x=pitch_x,
                axis_x=axis_x, rp=rp, sweep=sweep, s_need=s_need, tie=tie, servo_up=True, pinion_sign=1,
                fork_plate=True)


def candidate_B():
    lk = Linkage(+1, 0.0, STEM_Y, tie_rods=False, arm_len=65.0)
    AL = lk.arm_len
    pivot_mid_x = STEM_X + AL * (1 + math.cos(math.radians(STEER_MAX_DEG))) / 2
    bar_x = pivot_mid_x
    pitch_x = bar_x + 6.25
    z0, z1 = EYE_Z[0], EYE_Z[0] + 14.0                 # 198.5..212.5, under the arm tips
    parts, refs = {}, {}
    arms = {}
    for side, key in ((1, "L"), (-1, "R")):
        arm, tip = make_arm(lk, side)
        arms[key] = (arm, tip)
    parts["steering_arm_L"], parts["steering_arm_R"] = arms["L"][0], arms["R"][0]
    # Centre rack, 200 long, with lap joints at the ends.
    centre = make_rack(pitch_x, -100.0, 100.0, z0, z1, 60.0)
    for s in (1, -1):
        ya, yb = sorted((s * 78.0, s * 101.0))
        centre = centre.cut(box(pitch_x - 30, pitch_x + 5, ya, yb, z0 - 1, z0 + 6.0))
        for yy in (s * 84.0, s * 95.0):
            centre = centre.cut(vcyl(bar_x, yy, 2.2, z0 - 1, z1 + 1))
    parts["tie_bar_centre_rack"] = centre
    bw = 12.0          # narrower than the centre rack so the ends slide inside the channel
    for s, key in ((1, "L"), (-1, "R")):
        tip_y = s * STEM_Y
        y_in, y_out = s * 78.0, s * (STEM_Y + 12.0)
        ya, yb = sorted((y_in, y_out))
        ext = box(bar_x - bw / 2, bar_x + bw / 2, ya, yb, z0, z0 + 6.0)
        pad = box(STEM_X + AL * math.cos(math.radians(STEER_MAX_DEG + 4)) - 9.0, STEM_X + AL + 9.0,
                  min(tip_y - 11, tip_y + 11), max(tip_y - 11, tip_y + 11), z0, z0 + 8.0)
        ext = fuse_all([ext, pad])
        # Slot along X for the arm pin: the tip moves in X as the caster turns.
        sx0 = STEM_X + AL * math.cos(math.radians(STEER_MAX_DEG + 4)) - PIN_HOLE / 2
        sx1 = STEM_X + AL + PIN_HOLE / 2
        slot = prism_xy(hull2d(circle_pts(sx0 + PIN_HOLE / 2, tip_y, PIN_HOLE / 2 + 0.1) + circle_pts(sx1 - PIN_HOLE / 2, tip_y, PIN_HOLE / 2 + 0.1)), z0 - 1, z0 + 9)
        ext = ext.cut(slot)
        for yy in (s * 84.0, s * 95.0):
            ext = ext.cut(vcyl(bar_x, yy, 2.2, z0 - 1, z1 + 1)).cut(hex_pocket_z(bar_x, yy, 7.2, z0 - 1, z0 + 2.5))
        parts[f"tie_bar_end_{key}"] = ext
    chan, back_x, face_z = channel_housing(pitch_x, 50.0, z0, z1)
    saddles, caps = rail_saddle(FRONT_RAIL, [(36.0, 54.0), (-54.0, -36.0)], z0 - RACK_CLR - 5.0, back_x)
    housing = fuse_all([chan] + saddles)
    pads = []
    for y0, y1 in ((36.0, 54.0), (-54.0, -36.0)):
        housing = housing.fuse(box(back_x, pitch_x + 1.0, y0, y1, face_z, face_z + 5.0))
        pads.append((back_x, pitch_x + 1.0, y0, y1))
    housing = housing.removeSplitter()
    deck_z = face_z + 5.0
    for x0, x1, y0, y1 in pads:
        for hy in (y0 + 4.5, y1 - 4.5):
            housing = housing.cut(vcyl((x0 + x1) / 2, hy, 1.7, deck_z - 12, deck_z + 1))
    parts["rack_housing"] = housing
    for i, c in enumerate(caps):
        parts[f"rail_clamp_cap_{i + 1}"] = c
    axis_x = pitch_x + GEAR["module"] * GEAR["teeth"] / 2
    pin, rp, _ = make_pinion(axis_x, 0.0, z0)
    parts["pinion"] = pin
    s_need = AL * math.sin(math.radians(STEER_MAX_DEG)) + TRAVEL_MARGIN
    sweep = math.degrees(s_need / rp)
    mount, strap, servo = make_servo_mount(axis_x, 0.0, deck_z, sweep, pads)
    parts["servo_mount"], parts["servo_strap"] = mount, strap
    refs["servo_body"] = servo
    hardware = ["2x M5 x 35 pins (arm tip down through the bar slot) + nylock nuts + washers",
                "4x M4 x 80 bolts + nylock nuts + washers, arm blocks through fork cheeks",
                "4x M4 x 20 bolts + nuts, bar lap joints",
                "2x M4 x 35 bolts + nuts per rail clamp (4 total)", "4x M4 x 16 screws, deck to housing",
                "1x M3 (or M4) screw ~30 mm, pinion through horn into the spline"]
    return dict(name="B", linkage=lk, parts=parts, refs=refs, hardware=hardware, pitch_x=pitch_x, axis_x=axis_x,
                rp=rp, sweep=sweep, s_need=s_need, tie={}, servo_up=True, bar_x=bar_x, bar_z=(z0, z1))


def candidate_D():
    lk = Linkage(-1, -12.0, 90.0, arm_len=55.0, pivot_dx=-30.0)
    pitch_x = lk.pivot_x + 6.25
    parts, refs = {}, {}
    arms = {}
    for side, key in ((1, "L"), (-1, "R")):
        arm, tip = make_arm(lk, side)
        arms[key] = (arm, tip)
    parts["steering_arm_L"], parts["steering_arm_R"] = arms["L"][0], arms["R"][0]
    y_end = lk.pivot_y + 9.0
    rack = make_rack(pitch_x, -y_end, y_end, RACK_Z[0], RACK_Z[1], 60.0)
    for s in (1, -1):
        yy = s * lk.pivot_y
        cut_y0, cut_y1 = sorted((s * (lk.pivot_y - 18.0), s * (y_end + 1)))
        rack = rack.cut(box(pitch_x - 20, pitch_x + 5, cut_y0, cut_y1, RACK_Z[0] - 1, ARM_Z[0]))
        rack = rack.cut(box(pitch_x - 20, pitch_x + 5, cut_y0, cut_y1, ARM_Z[1], RACK_Z[1] + 1))
        rack = rack.fuse(vcyl(lk.pivot_x, yy, 8.0, ARM_Z[0], ARM_Z[1])).removeSplitter()
        rack = rack.cut(vcyl(lk.pivot_x, yy, PIN_HOLE / 2, ARM_Z[0] - 1, ARM_Z[1] + 1))
        rack = rack.cut(vcyl(lk.pivot_x, yy, 4.6, ARM_Z[1] - 3.2, ARM_Z[1] + 1))
    ex0, ex1 = rack_envelope(pitch_x, 1)
    rack = rack.common(box(ex0, ex1, -500, 500, 0, 1000))
    parts["rack"] = rack
    chan, back_x, face_z = channel_housing(pitch_x, 50.0, RACK_Z[0], RACK_Z[1], servo_up=False)
    # The floor fabric sits on the ladder, so the cross rail is held with zip ties, not a cap.
    saddles, _ = rail_saddle(CROSS_RAIL, [(28.0, 48.0), (-48.0, -28.0)], RACK_Z[1] + RACK_CLR, back_x, ziptie=True)
    housing = fuse_all([chan] + saddles)
    pads = []
    for y0, y1 in ((36.0, 54.0), (-54.0, -36.0)):
        housing = housing.fuse(box(back_x, pitch_x + 1.0, y0, y1, face_z - 5.0, face_z))
        pads.append((back_x, pitch_x + 1.0, y0, y1))
    housing = housing.removeSplitter()
    mid = (RACK_Z[0] + RACK_Z[1]) / 2
    deck_z_up = 2 * mid - (face_z - 5.0)       # where the deck would sit if built servo-up
    for x0, x1, y0, y1 in pads:
        for hy in (y0 + 4.5, y1 - 4.5):
            housing = housing.cut(vcyl((x0 + x1) / 2, hy, 1.7, face_z - 6.0, face_z + 7))
    parts["rack_housing"] = housing
    axis_x = pitch_x + GEAR["module"] * GEAR["teeth"] / 2
    pin, rp, _ = make_pinion(axis_x, 0.0, RACK_Z[0], servo_up=False)
    parts["pinion"] = pin
    s_need = lk.shift_for(STEER_MAX_DEG) + TRAVEL_MARGIN
    sweep = math.degrees(s_need / rp)
    mount, strap, servo = make_servo_mount(axis_x, 0.0, deck_z_up, sweep, pads, servo_up=False, mid_z=mid)
    parts["servo_mount"], parts["servo_strap"] = mount, strap
    refs["servo_body"] = servo
    tie = {}
    for side, key in ((1, "L"), (-1, "R")):
        tip = arms[key][1]
        piv = (lk.pivot_x, side * lk.pivot_y)
        parts[f"tie_rod_end_{key}_arm"] = make_tie_rod_end(tip, piv)
        parts[f"tie_rod_end_{key}_rack"] = make_tie_rod_end(piv, tip)
        tie[key] = (tip, piv)
    hardware = ["2x M5 threaded rod, %.0f mm (tie rods; adjust length to toe)" % (lk.tie_len - 20.0),
                "4x M5 nuts (captive, in tie rod ends) + 4x M5 jam nuts",
                "2x M5 x 30 (arm tips) + 2x M5 x 25 (rack ends) pivot bolts, nylock nuts, washers",
                "4x M4 x 80 bolts + nylock nuts + washers, arm blocks through fork cheeks",
                "4x heavy zip ties (4.8 mm) around the floor cross tube",
                "4x M4 x 16 screws, deck to housing",
                "1x M3 (or M4) screw ~30 mm, pinion through horn into the spline"]
    return dict(name="D", linkage=lk, parts=parts, refs=refs, hardware=hardware, pitch_x=pitch_x, axis_x=axis_x,
                rp=rp, sweep=sweep, s_need=s_need, tie=tie, servo_up=False)


# --- posing and fit check ------------------------------------------------------------

def caster_shapes(side, delta_deg):
    """Front caster (wheel, fork, lock) trailing, turned by delta, in cart coordinates."""
    trail = TRAIL
    axle = (trail, 0, -D["fork_drop"])
    tyre, rim, cap = K["make_wheel"](axle)
    pedal, tab, shoe, pin = K["make_lock"](trail)
    items = {"tyre": tyre, "rim": rim, "hubcap": cap, "fork": K["make_fork"](trail), "stem": K["make_stem"](),
             "axle": K["make_axle_hardware"](trail), "lock_pedal": pedal, "lock_tab": tab, "brake_shoe": shoe}
    out = {}
    for k, s in items.items():
        s = s.copy()
        if side < 0:
            s = mirror_y(s)
        s.Placement = Placement(V(STEM_X, side * STEM_Y, PLATE_Z), Rotation(V(0, 0, 1), 180.0 + delta_deg))
        out[k] = s
    return out


def pose(c, s):
    """Moving parts for rack shift s: arms with their casters, tie rods, rack, pinion."""
    lk = c["linkage"]
    dl, dr = lk.angles(s)
    moved = {}
    for side, key, d in ((1, "L", dl), (-1, "R", dr)):
        arm = c["parts"][f"steering_arm_{key}"].copy()
        arm.rotate(V(STEM_X, side * STEM_Y, 0), V(0, 0, 1), d)
        moved[f"steering_arm_{key}"] = arm
        for k, shp in caster_shapes(side, d).items():
            moved[f"caster_{key}_{k}"] = shp
        if lk.tie_rods:
            tip = lk.tip(side, d)
            piv = (lk.pivot_x, side * lk.pivot_y + s)
            moved[f"tie_rod_end_{key}_arm"] = make_tie_rod_end(tip, piv)
            moved[f"tie_rod_end_{key}_rack"] = make_tie_rod_end(piv, tip)
            moved[f"tie_rod_{key}"] = tie_rod_rod(tip, piv)
    for k in ("rack", "rack_carriage", "tie_bar_centre_rack", "tie_bar_end_L", "tie_bar_end_R"):
        if k in c["parts"]:
            p = c["parts"][k].copy()
            p.translate(V(0, s, 0))
            moved[k] = p
    p = c["parts"]["pinion"].copy()
    p.rotate(V(c["axis_x"], 0, 0), V(0, 0, 1), c.get("pinion_sign", -1) * math.degrees(s / c["rp"]))
    moved["pinion"] = p
    return moved, (dl, dr)


def static_parts(c):
    st = {k: v for k, v in c["parts"].items() if not (k.startswith("steering_arm") or k.startswith("tie_rod_end")
                                                     or k in ("rack", "rack_carriage", "pinion")
                                                     or k.startswith("tie_bar"))}
    st.update({f"ref_{k}": v for k, v in c["refs"].items()})
    return st


def cart_context():
    frame = K["make_frame"]()
    ctx = {f"cart_{k}": v[0] for k, v in frame.items()}
    outer, inner = K["make_liner"]()
    ctx["cart_liner"] = outer
    return ctx


# Pairs that touch by design (clearance fits), not counted as clashes.
EXPECTED = [("steering_arm_L", "caster_L_fork"), ("steering_arm_R", "caster_R_fork"),
            ("rack_housing", "cart_BaseLadder"), ("rail_clamp_cap", "cart_BaseLadder"),
            ("rod_bracket", "cart_BaseLadder"), ("tie_rod_end_L_arm", "steering_arm_L"),
            ("tie_rod_end_R_arm", "steering_arm_R"), ("tie_rod_end_L_rack", "rack"), ("tie_rod_end_R_rack", "rack"),
            ("tie_rod_end_L_rack", "rack_carriage"), ("tie_rod_end_R_rack", "rack_carriage"),
            ("tie_rod_L", "tie_rod_end_L"), ("tie_rod_R", "tie_rod_end_R"), ("pinion", "rack"),
            ("pinion", "rack_carriage"), ("pinion", "tie_bar_centre_rack"), ("rack", "rack_housing"),
            ("tie_bar_centre_rack", "rack_housing"), ("tie_bar_centre_rack", "tie_bar_end"),
            ("tie_bar_end_L", "steering_arm_L"), ("tie_bar_end_R", "steering_arm_R"),
            ("rack_carriage", "ref_guide_rods"), ("rod_bracket", "ref_guide_rods"),
            ("servo_mount", "rack_housing"), ("servo_mount", "rod_bracket"), ("servo_mount", "ref_servo_body"),
            ("servo_strap", "servo_mount"), ("servo_strap", "ref_servo_body"), ("pinion", "ref_servo_body"),
            ("rail_clamp_cap", "rack_housing"), ("rail_clamp_cap", "rod_bracket"),
            ("caster_L_", "caster_L_"), ("caster_R_", "caster_R_"), ("cart_", "cart_"),
            ("caster_L_fork", "cart_CornerBlocks"), ("caster_R_fork", "cart_CornerBlocks"),   # 1.5 mm by design
            ("caster_L_stem", "cart_CornerBlocks"), ("caster_R_stem", "cart_CornerBlocks"),
            ("steering_arm_L", "caster_L_axle"), ("steering_arm_R", "caster_R_axle")]   # bolts swapped for longer ones


def expected(a, b):
    for p, q in EXPECTED:
        if (a.startswith(p) and b.startswith(q)) or (a.startswith(q) and b.startswith(p)):
            return True
    return False


def min_gap(a, b, limit=3.0):
    ba, bb = a.BoundBox, b.BoundBox
    ba.enlarge(limit)
    if not ba.intersect(bb):
        return None
    return a.distToShape(b)[0]


def fit_check(c, ctx):
    lk = c["linkage"]
    s_max = c["s_need"]
    shifts = [0.0, s_max / 2, s_max, -s_max / 2, -s_max]
    clashes, near, angles = [], [], []
    static = dict(static_parts(c))
    static.update(ctx)
    for s in shifts:
        moved, (dl, dr) = pose(c, s)
        angles.append((round(s, 1), round(dl, 1), round(dr, 1)))
        names = list(moved) + list(static)
        shapes = dict(moved)
        shapes.update(static)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if a in static and b in static and (a.startswith("cart_") or b.startswith("cart_")) and s != 0.0:
                    continue      # static against static only needs checking once
                if expected(a, b):
                    continue
                g = min_gap(shapes[a], shapes[b])
                if g is None:
                    continue
                if g < 0.05:
                    clashes.append((round(s, 1), a, b))
                elif g < 2.0:
                    near.append((round(s, 1), a, b, round(g, 2)))
    # Gear mesh: no solid overlap between pinion and rack across the travel.
    mesh_overlap = 0.0
    rack_key = next(k for k in ("rack", "rack_carriage", "tie_bar_centre_rack") if k in c["parts"])
    for s in shifts:
        moved, _ = pose(c, s)
        mesh_overlap = max(mesh_overlap, moved["pinion"].common(moved[rack_key]).Volume)
    fork_overlap = None
    if c.get("fork_plate"):
        moved, _ = pose(c, 0.0)
        fork_overlap = round(max(moved[f"steering_arm_{k}"].common(moved[f"caster_{k}_fork"]).Volume for k in "LR"), 3)
    return dict(angles=angles, clashes=clashes, near=near, mesh_overlap=round(mesh_overlap, 3),
                arm_fork_overlap=fork_overlap)


# --- output --------------------------------------------------------------------------

def export_stl(shape, path):
    s = shape.copy()
    bb = s.BoundBox
    s.translate(V(-bb.XMin, -bb.YMin, -bb.ZMin))
    mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.03, AngularDeflection=0.15, Relative=False)
    mesh.write(path)
    return dict(solid=mesh.isSolid(), non_manifold=mesh.hasNonManifolds(), facets=mesh.CountFacets,
                size=[round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)])


FOLDERS = {"A": "A_front_rack_ackermann", "B": "B_full_width_tie_bar", "C": "C_rod_guided_rack", "D": "D_underfloor_rack"}


def main():
    builders = {"A": candidate_A_tucked, "B": candidate_B, "C": lambda: candidate_A("C", rod_guided=True), "D": candidate_D}
    jig = make_drill_jig()
    ctx = cart_context()
    report = {"cart": {"stem_x": STEM_X, "stem_y": STEM_Y, "wheelbase_stem_to_rear_axle": WHEELBASE,
                       "link_plane_z": ARM_Z, "rack_z": RACK_Z}}
    doc = App.newDocument("steering_candidates")
    for key in sorted(builders):
        if ONLY and key != ONLY:
            continue
        c = builders[key]()
        bad = [n for n, s in c["parts"].items() if not s.isValid() or s.Volume <= 0]
        folder = os.path.join(HERE, FOLDERS[key])
        os.makedirs(folder, exist_ok=True)
        stl = {}
        for n, s in sorted(c["parts"].items()):
            stl[n] = export_stl(s, os.path.join(folder, n + ".stl"))
        if c.get("fork_plate"):
            stl["fork_plate_template"] = export_stl(make_fork_plate_template(c["linkage"]),
                                                    os.path.join(folder, "fork_plate_template.stl"))
            stale = os.path.join(folder, "fork_drill_jig.stl")
            if os.path.exists(stale):
                os.remove(stale)
        else:
            stl["fork_drill_jig"] = export_stl(jig, os.path.join(folder, "fork_drill_jig.stl"))
        fit = fit_check(c, ctx)
        lk = c["linkage"]
        info = {"parts": stl, "invalid": bad, "fit": fit, "hardware": c["hardware"],
                "servo_sweep_deg": round(c["sweep"], 1), "rack_travel_mm": round(c["s_need"], 1),
                "pinion_pitch_radius": c["rp"],
                "ackermann_worst_error_deg": None if not lk.tie_rods else round(lk.ackermann_error(), 2),
                "arm_angle_deg": lk.alpha, "tie_rod_eye_to_eye": None if not lk.tie_rods else round(lk.tie_len, 1)}
        report[key] = info
        print(key, json.dumps({k: v for k, v in info.items() if k not in ("parts", "hardware")}))
        # Assembly at straight-ahead, plus the cart's frame and front casters for context.
        part = doc.addObject("App::Part", "Candidate_" + key)
        moved, _ = pose(c, 0.0)
        shapes = dict(static_parts(c))
        shapes.update(moved)
        for n, s in shapes.items():
            o = doc.addObject("Part::Feature", f"{key}_{n}")
            o.Shape = s
            part.addObject(o)
        if DUMP_DIR:
            dump_candidate(c, key)
    ctx_part = doc.addObject("App::Part", "CartContext")
    for n, s in ctx.items():
        o = doc.addObject("Part::Feature", n)
        o.Shape = s
        ctx_part.addObject(o)
    doc.recompute()
    doc.saveAs(os.path.join(HERE, "steering_candidates.FCStd"))
    with open(os.path.join(HERE, "fit_report.json"), "w") as fh:
        json.dump(report, fh, indent=1)
    print("STEERING_DONE")


def dump_candidate(c, key):
    import numpy as np
    out = os.path.join(DUMP_DIR, key)
    os.makedirs(out, exist_ok=True)
    s_show = c["s_need"] - TRAVEL_MARGIN
    for label, s in (("straight", 0.0), ("left", s_show * 0.8)):
        moved, _ = pose(c, s)
        shapes = dict(static_parts(c))
        shapes.update(moved)
        man = []
        for n, shp in shapes.items():
            v, f = shp.tessellate(0.3)
            np.savez(os.path.join(out, f"{label}__{n}.npz"), v=np.array([tuple(p) for p in v], dtype=np.float32),
                     f=np.array(f, dtype=np.int32))
            man.append(n)
        with open(os.path.join(out, f"{label}.json"), "w") as fh:
            json.dump(man, fh)


main()
