"""Procedural 3D articulated part builder for Ela Meat Packing Co. live animations:
  - Articulated Cattle:   cow-body.obj, cow-head.obj, cow-leg.obj, cow-tail.obj
  - Articulated People:   person-torso.obj, person-head-cowboy.obj, person-head-worker.obj,
                          person-arm.obj, person-leg.obj
  - Animated Semi Rig:    semi-tractor-anim.obj, cattle-trailer-anim.obj,
                          cattle-trailer-gate-l.obj, cattle-trailer-gate-r.obj,
                          semi-wheel-single.obj, semi-wheel-dual.obj

Blender coords (+X right, +Y forward -> Unity +Z, +Z up -> Unity +Y), outward CCW normals verified.
"""
import math
import os
import sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_models as bm
from build_models import MeshBuilder, MODELS_DIR, SHOTS_DIR, render_panel

# Register colors for preview renderer
bm.MAT_COLORS.update({
    "cow_hereford": (128, 54, 28),
    "cow_white":    (232, 226, 214),
    "cow_muzzle":   (195, 148, 138),
    "cow_horn":     (218, 206, 178),
    "cow_hoof":     (34, 32, 30),
    "cow_eye":      (22, 20, 20),
    "shirt_plaid":  (148, 52, 42),
    "shirt_blue":   (82, 114, 145),
    "denim":        (45, 68, 105),
    "hat_felt":     (142, 116, 86),
    "leather":      (78, 50, 32),
    "skin":         (214, 172, 142),
    "hair":         (64, 46, 34),
})


def add_loft_y(mb, mat, sections, segs=10, cap_start=True, cap_end=True, uv_scale=1.0):
    """Smooth elliptical loft along Y axis.
    sections: list of (y, cx, cz, rx, rz) ordered from low Y to high Y.
    """
    rings = []
    for (y, cx, cz, rx, rz) in sections:
        ring = []
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            x = cx + rx * math.cos(th)
            z = cz + rz * math.sin(th)
            ring.append((x, y, z))
        rings.append(ring)

    # Check outward orientation on each ring segment
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        cy = 0.5 * (sections[k][0] + sections[k + 1][0])
        cx = 0.5 * (sections[k][1] + sections[k + 1][1])
        cz = 0.5 * (sections[k][2] + sections[k + 1][2])
        ctr = (cx, cy, cz)
        for i in range(segs):
            j = (i + 1) % segs
            # Normal of (r0[i], r1[i], r1[j], r0[j]):
            # a = +Y, b = +theta -> (+Y) x (+theta) points OUTWARD radially!
            mb.add_quad(mat, r0[i], r1[i], r1[j], r0[j], uv_scale, ctr)

    if cap_start:
        y, cx, cz, _, _ = sections[0]
        c = mb._add_v((cx, y, cz))
        n = mb._add_n((0.0, -1.0, 0.0))
        t = mb._add_uv((0.5, 0.5))
        g = mb.groups.setdefault(mat, [])
        r = rings[0]
        for i in range(segs):
            j = (i + 1) % segs
            va = mb._add_v(r[i]); vb = mb._add_v(r[j])
            # Looking from -Y, CCW around -Y is i -> j -> c? Check: (va-c)x(vb-c) = +Y, so reverse!
            g.append(((c, t, n), (vb, t, n), (va, t, n)))
    if cap_end:
        y, cx, cz, _, _ = sections[-1]
        c = mb._add_v((cx, y, cz))
        n = mb._add_n((0.0, 1.0, 0.0))
        t = mb._add_uv((0.5, 0.5))
        g = mb.groups.setdefault(mat, [])
        r = rings[-1]
        for i in range(segs):
            j = (i + 1) % segs
            va = mb._add_v(r[i]); vb = mb._add_v(r[j])
            g.append(((c, t, n), (va, t, n), (vb, t, n)))


def add_loft_z(mb, mat, sections, segs=10, cap_start=True, cap_end=True, uv_scale=1.0):
    """Smooth elliptical loft along Z axis.
    sections: list of (z, cx, cy, rx, ry) ordered from low Z to high Z.
    """
    rings = []
    for (z, cx, cy, rx, ry) in sections:
        ring = []
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            x = cx + rx * math.cos(th)
            y = cy + ry * math.sin(th)
            ring.append((x, y, z))
        rings.append(ring)

    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        cz = 0.5 * (sections[k][0] + sections[k + 1][0])
        cx = 0.5 * (sections[k][1] + sections[k + 1][1])
        cy = 0.5 * (sections[k][2] + sections[k + 1][2])
        ctr = (cx, cy, cz)
        for i in range(segs):
            j = (i + 1) % segs
            # (r0[i], r0[j], r1[j], r1[i]): (+theta) x (+Z) points OUTWARD radially!
            mb.add_quad(mat, r0[i], r0[j], r1[j], r1[i], uv_scale, ctr)

    if cap_start:
        z, cx, cy, _, _ = sections[0]
        c = mb._add_v((cx, cy, z))
        n = mb._add_n((0.0, 0.0, -1.0))
        t = mb._add_uv((0.5, 0.5))
        g = mb.groups.setdefault(mat, [])
        r = rings[0]
        for i in range(segs):
            j = (i + 1) % segs
            va = mb._add_v(r[i]); vb = mb._add_v(r[j])
            g.append(((c, t, n), (vb, t, n), (va, t, n)))
    if cap_end:
        z, cx, cy, _, _ = sections[-1]
        c = mb._add_v((cx, cy, z))
        n = mb._add_n((0.0, 0.0, 1.0))
        t = mb._add_uv((0.5, 0.5))
        g = mb.groups.setdefault(mat, [])
        r = rings[-1]
        for i in range(segs):
            j = (i + 1) % segs
            va = mb._add_v(r[i]); vb = mb._add_v(r[j])
            g.append(((c, t, n), (va, t, n), (vb, t, n)))


# ===========================================================================
# 1. ARTICULATED BEEF CATTLE (~1.95 m long, ~1.42 m shoulder height)
# ===========================================================================
def build_cow_body():
    """Torso with pivot at ground center (0, 0, 0); body sits at Z = 0.68..1.38 m."""
    mb = MeshBuilder()
    # Loft along Y from rump (-0.80) to brisket/chest (+0.74)
    # (y, cx, cz, rx, rz)
    sections = [
        (-0.80, 0.0, 1.12, 0.16, 0.18),   # rump rear
        (-0.68, 0.0, 1.10, 0.30, 0.30),   # haunches
        (-0.42, 0.0, 1.07, 0.35, 0.33),   # hindquarters
        (-0.05, 0.0, 1.04, 0.37, 0.36),   # deep barrel / belly
        (+0.32, 0.0, 1.07, 0.35, 0.35),   # ribcage / shoulders
        (+0.58, 0.0, 1.08, 0.30, 0.33),   # chest / withers
        (+0.72, 0.0, 1.02, 0.18, 0.22),   # brisket front
    ]
    add_loft_y(mb, "cow_hereford", sections, segs=12, uv_scale=0.8)
    # Udder / flank hint underneath rear
    add_loft_z(mb, "cow_muzzle", [
        (0.62, 0.0, -0.38, 0.09, 0.10),
        (0.72, 0.0, -0.38, 0.12, 0.13),
        (0.80, 0.0, -0.38, 0.10, 0.11),
    ], segs=8, uv_scale=1.0)
    return mb


def build_cow_head():
    """Neck + head + ears + horns. Pivot at shoulder-neck joint (0, 0, 0) -> mounted at (0, +0.58, 1.14)."""
    mb = MeshBuilder()
    # Neck + skull loft along +Y
    neck_sections = [
        (-0.08, 0.0, -0.02, 0.19, 0.23),  # neck base overlapping shoulders
        (+0.18, 0.0, +0.06, 0.16, 0.20),  # mid neck
        (+0.34, 0.0, +0.12, 0.14, 0.16),  # poll / throat
    ]
    add_loft_y(mb, "cow_hereford", neck_sections, segs=10, uv_scale=1.0)

    # White-faced head/skull tapering to muzzle
    head_sections = [
        (+0.30, 0.0, +0.13, 0.15, 0.16),  # cranium
        (+0.48, 0.0, +0.05, 0.12, 0.13),  # bridge of nose
        (+0.64, 0.0, -0.03, 0.095, 0.095),# snout
    ]
    add_loft_y(mb, "cow_white", head_sections, segs=10, uv_scale=1.0)

    # Broad pinkish-tan muzzle & nostrils
    add_loft_y(mb, "cow_muzzle", [
        (+0.62, 0.0, -0.04, 0.095, 0.090),
        (+0.70, 0.0, -0.06, 0.085, 0.075),
    ], segs=10, uv_scale=1.2)

    # Eyes
    for side in (-1, 1):
        mb.add_box("cow_eye", side * 0.11, side * 0.15, 0.40, 0.45, 0.09, 0.13)

    # Ears sticking out laterally from upper skull
    for side in (-1, 1):
        mb.add_strut("cow_hereford", (side * 0.12, 0.34, 0.18), (side * 0.29, 0.30, 0.17), 0.065)

    # Short classic beef cattle horns curving outward & slightly forward/up
    for side in (-1, 1):
        p0 = (side * 0.10, 0.33, 0.25)
        p1 = (side * 0.24, 0.36, 0.29)
        p2 = (side * 0.31, 0.44, 0.37)
        mb.add_strut("cow_horn", p0, p1, 0.050)
        mb.add_strut("cow_horn", p1, p2, 0.032)

    return mb


def build_cow_leg():
    """Single articulated leg. Pivot at hip/shoulder (0, 0, 0) -> extends down to Z = -0.82 m."""
    mb = MeshBuilder()
    add_loft_z(mb, "cow_hereford", [
        (-0.74, 0.0, 0.0, 0.055, 0.060),  # pastern above hoof
        (-0.44, 0.0, 0.0, 0.062, 0.068),  # knee / hock
        (-0.18, 0.0, 0.0, 0.095, 0.105),  # muscular upper leg
        (+0.06, 0.0, 0.0, 0.115, 0.125),  # hip socket overlap
    ], segs=8, uv_scale=1.2)
    # Dark cloven hoof resting at Z = -0.82
    add_loft_z(mb, "cow_hoof", [
        (-0.82, 0.0, +0.015, 0.062, 0.072),
        (-0.72, 0.0,  0.000, 0.056, 0.062),
    ], segs=8, uv_scale=1.5)
    return mb


def build_cow_tail():
    """Hanging tail with dark switch. Pivot at tail root (0, 0, 0) -> mounted at (0, -0.78, 1.20)."""
    mb = MeshBuilder()
    mb.add_strut("cow_hereford", (0.0, 0.0, 0.0), (0.0, -0.05, -0.48), 0.042)
    mb.add_strut("cow_hoof", (0.0, -0.05, -0.45), (0.0, -0.06, -0.64), 0.065)
    return mb


# ===========================================================================
# 2. ARTICULATED COWBOY & PLANT WORKER (~1.78 m tall)
# ===========================================================================
def build_person_torso():
    """Torso + belt + denim pelvis. Pivot at hip center (0, 0, 0), mounted at Z = 0.90 m."""
    mb = MeshBuilder()
    # Pelvis (denim)
    add_loft_z(mb, "denim", [
        (-0.04, 0.0, 0.0, 0.17, 0.12),
        (+0.09, 0.0, 0.0, 0.18, 0.125),
    ], segs=10, uv_scale=1.2)
    # Leather belt & brass buckle
    add_loft_z(mb, "leather", [
        (0.08, 0.0, 0.0, 0.186, 0.132),
        (0.13, 0.0, 0.0, 0.186, 0.132),
    ], segs=10, uv_scale=1.5)
    mb.add_box("lamp_amber", -0.035, 0.035, 0.12, 0.145, 0.082, 0.128)
    # Shirt torso (material 'shirt_plaid' - C# overrides to 'shirt_blue' for plant workers!)
    add_loft_z(mb, "shirt_plaid", [
        (0.12, 0.0, 0.0, 0.18, 0.12),
        (0.32, 0.0, 0.0, 0.21, 0.135),
        (0.50, 0.0, 0.0, 0.23, 0.135),
        (0.56, 0.0, 0.0, 0.14, 0.10),
    ], segs=10, uv_scale=1.2)
    return mb


def build_person_head(style="cowboy"):
    """Neck + head + Stetson cowboy hat OR work cap. Pivot at neck base (0, 0, 0), mounted at Z = 0.56 above hips."""
    mb = MeshBuilder()
    # Neck
    add_loft_z(mb, "skin", [
        (-0.02, 0.0, 0.0, 0.065, 0.065),
        (+0.08, 0.0, 0.0, 0.062, 0.062),
    ], segs=8)
    # Head
    add_loft_z(mb, "skin", [
        (0.06, 0.0, 0.01, 0.085, 0.095),
        (0.16, 0.0, 0.01, 0.105, 0.115),
        (0.26, 0.0, 0.00, 0.098, 0.108),
        (0.30, 0.0, 0.00, 0.065, 0.075),
    ], segs=10)
    # Nose hint + hair back
    mb.add_box("skin", -0.018, 0.018, 0.10, 0.135, 0.14, 0.19)
    mb.add_box("hair", -0.09, 0.09, -0.115, -0.05, 0.12, 0.25)

    if style == "cowboy":
        # Wide-brim Stetson cowboy hat with curled side brim & pinched crown!
        # Brim (oval wide brim, slightly curved)
        add_loft_z(mb, "hat_felt", [
            (0.245, 0.0, 0.01, 0.24, 0.27),
            (0.268, 0.0, 0.01, 0.24, 0.27),
        ], segs=14, uv_scale=1.5)
        # Curled side brim edges
        for side in (-1, 1):
            mb.add_box("hat_felt", side * 0.20, side * 0.25, -0.16, 0.18, 0.262, 0.30, 1.5)
        # Hatband
        add_loft_z(mb, "leather", [
            (0.265, 0.0, 0.01, 0.118, 0.136),
            (0.295, 0.0, 0.01, 0.116, 0.134),
        ], segs=12, uv_scale=1.5)
        # Pinched crown
        add_loft_z(mb, "hat_felt", [
            (0.290, 0.0, 0.01, 0.115, 0.132),
            (0.370, 0.0, 0.01, 0.095, 0.118),
            (0.415, 0.0, 0.01, 0.065, 0.095),
        ], segs=12, uv_scale=1.5)
    else:
        # 1940s-50s Railroad / Plant Worker Peaked Cloth Work Cap
        add_loft_z(mb, "denim", [
            (0.24, 0.0, 0.00, 0.112, 0.122),
            (0.32, 0.0, -0.01, 0.118, 0.128),
            (0.36, 0.0, -0.01, 0.090, 0.100),
        ], segs=12, uv_scale=1.5)
        # Front cap visor/bill (+Y)
        mb.add_box("frame_iron", -0.095, 0.095, 0.08, 0.20, 0.235, 0.260, 1.5)
    return mb


def build_person_arm():
    """Articulated arm (shirt sleeve + hand). Pivot at shoulder (0, 0, 0) -> down to Z = -0.58 m."""
    mb = MeshBuilder()
    add_loft_z(mb, "shirt_plaid", [
        (-0.46, 0.0, 0.0, 0.048, 0.048),
        (-0.22, 0.0, 0.0, 0.056, 0.056),
        (+0.03, 0.0, 0.0, 0.064, 0.064),
    ], segs=8, uv_scale=1.4)
    # Hand
    add_loft_z(mb, "skin", [
        (-0.58, 0.0, 0.01, 0.038, 0.046),
        (-0.46, 0.0, 0.00, 0.044, 0.044),
    ], segs=8)
    return mb


def build_person_leg():
    """Articulated denim leg + leather cowboy/work boot. Pivot at hip (0, 0, 0) -> down to Z = -0.90 m."""
    mb = MeshBuilder()
    add_loft_z(mb, "denim", [
        (-0.72, 0.0, 0.0, 0.066, 0.070),
        (-0.38, 0.0, 0.0, 0.076, 0.082),
        (+0.04, 0.0, 0.0, 0.088, 0.094),
    ], segs=8, uv_scale=1.2)
    # Boot shaft + foot (+Y toe!)
    add_loft_z(mb, "leather", [
        (-0.88, 0.0, 0.0, 0.060, 0.064),
        (-0.70, 0.0, 0.0, 0.064, 0.068),
    ], segs=8, uv_scale=1.5)
    mb.add_box("leather", -0.058, 0.058, -0.065, 0.16, -0.90, -0.82, 1.5)
    return mb


# ===========================================================================
# 3. ANIMATED SEMI TRACTOR + CATTLE TRAILER PARTS (Spinning Wheels & Swinging Gates)
# ===========================================================================
def build_wheel_single():
    """Single front steer wheel centered at (0, 0, 0), radius 0.50 m, width 0.28 m along X."""
    mb = MeshBuilder()
    r = 0.50
    mb.add_cyl_x("rubber", -0.14, 0.14, 0.0, 0.0, r, segs=22, uv_scale=1.5)
    mb.add_cyl_x("roof_steel", -0.148, 0.148, 0.0, 0.0, 0.27, segs=16)
    mb.add_cyl_x("frame_iron", -0.158, 0.158, 0.0, 0.0, 0.11, segs=12)
    # 6 lug bolts so wheel spin is unmistakably visible!
    for i in range(6):
        th = 2.0 * math.pi * i / 6.0
        ly, lz = 0.19 * math.cos(th), 0.19 * math.sin(th)
        mb.add_box("frame_iron", -0.165, 0.165, ly - 0.022, ly + 0.022, lz - 0.022, lz + 0.022)
    return mb


def build_wheel_dual():
    """Dual drive/trailer wheel pair centered at (0, 0, 0), twin tires at X = -0.15, +0.15."""
    mb = MeshBuilder()
    r = 0.50
    for cx in (-0.155, 0.155):
        mb.add_cyl_x("rubber", cx - 0.13, cx + 0.13, 0.0, 0.0, r, segs=22, uv_scale=1.5)
        mb.add_cyl_x("roof_steel", cx - 0.138, cx + 0.138, 0.0, 0.0, 0.27, segs=16)
        mb.add_cyl_x("frame_iron", cx - 0.148, cx + 0.148, 0.0, 0.0, 0.12, segs=12)
    # Visible lug bolts on outer rim faces
    for i in range(6):
        th = 2.0 * math.pi * i / 6.0
        ly, lz = 0.19 * math.cos(th), 0.19 * math.sin(th)
        mb.add_box("frame_iron", -0.305, 0.305, ly - 0.022, ly + 0.022, lz - 0.022, lz + 0.022)
    return mb


def build_trailer_gate(side):
    """Hinged rear cattle gate leaf (side = -1 left, +1 right).
    Pivot (0, 0, 0) is at the outer vertical hinge pin (X = side * 1.15, Y = -4.575, Z = 0).
    In closed position (angle 0), gate extends inward from X=0 toward -side * 1.13!
    """
    mb = MeshBuilder()
    DECK_Z = 1.22
    EAVE_Z = 3.72
    w = 1.13
    x0, x1 = (0.0, -w) if side > 0 else (0.0, w)
    if x0 > x1: x0, x1 = x1, x0
    # Lower kick-panel & slatted upper boards
    mb.add_box("trailer_wood", x0 + 0.02, x1 - 0.02, -0.03, 0.03, DECK_Z + 0.04, 1.94, uv_scale=0.35)
    for sz in (2.06, 2.32, 2.58, 2.84, 3.10, 3.36):
        mb.add_box("trailer_wood", x0 + 0.02, x1 - 0.02, -0.03, 0.03, sz, sz + 0.12, uv_scale=0.4)
    # Outer & inner vertical steel stiles + diagonal brace
    mb.add_box("frame_iron", x0, x0 + 0.05, -0.04, 0.04, DECK_Z + 0.02, EAVE_Z - 0.16)
    mb.add_box("frame_iron", x1 - 0.05, x1, -0.04, 0.04, DECK_Z + 0.02, EAVE_Z - 0.16)
    mb.add_box("frame_iron", x0, x1, -0.04, 0.04, DECK_Z + 0.02, DECK_Z + 0.07)
    mb.add_box("frame_iron", x0, x1, -0.04, 0.04, EAVE_Z - 0.21, EAVE_Z - 0.16)
    return mb


# ===========================================================================
# 4. VINTAGE 1940s-50s INDUSTRIAL TIMBER OVERHEAD YARD LIGHT POLE (8.0 m tall)
#    Gooseneck conduit arm extends +1.35 m along +Y (+Z_unity), enamel RLM shade,
#    and glowing bulb at (0, +1.35, 7.12).
# ===========================================================================
def build_yard_light_pole():
    mb = MeshBuilder()
    # Tapered creosote timber utility pole (Z = -0.25 .. 7.95 m)
    add_loft_z(mb, "timber", [
        (-0.25, 0.0, 0.0, 0.145, 0.145),
        ( 2.00, 0.0, 0.0, 0.130, 0.130),
        ( 5.00, 0.0, 0.0, 0.115, 0.115),
        ( 7.95, 0.0, 0.0, 0.098, 0.098),
    ], segs=10, uv_scale=0.45)
    # Pole cap & mounting collar + electrical junction box at eye level
    mb.add_cyl_z("frame_iron", 0.0, 0.0, 7.90, 8.02, 0.105, segs=10)
    mb.add_box("frame_iron", -0.14, 0.14, -0.14, 0.14, 7.30, 7.46)
    mb.add_box("frame_iron", -0.12, 0.12, 0.12, 0.24, 1.55, 1.98)  # switch/breaker box
    mb.add_cyl_z("frame_iron", 0.0, 0.15, 1.98, 7.36, 0.022, segs=8)  # conduit riser

    # Gooseneck iron lamp arm extending +1.35 m along +Y + diagonal brace strut
    mb.add_strut("frame_iron", (0.0, 0.10, 7.40), (0.0, 1.15, 7.62), 0.045)
    mb.add_strut("frame_iron", (0.0, 1.12, 7.62), (0.0, 1.35, 7.44), 0.042)
    mb.add_strut("frame_iron", (0.0, 0.10, 6.72), (0.0, 0.92, 7.54), 0.032)

    # Classic deep-bowl green porcelain-enamel industrial RLM reflector shade at (0, 1.35, 7.20..7.46)
    add_loft_z(mb, "cab_paint", [
        (7.20, 0.0, 1.35, 0.34, 0.34),
        (7.32, 0.0, 1.35, 0.22, 0.22),
        (7.42, 0.0, 1.35, 0.08, 0.08),
        (7.48, 0.0, 1.35, 0.06, 0.06),
    ], segs=12, uv_scale=1.0)
    # Glowing incandescent bulb peeking cleanly under the reflector rim!
    add_loft_z(mb, "lamp_yard", [
        (7.04, 0.0, 1.35, 0.055, 0.055),
        (7.11, 0.0, 1.35, 0.095, 0.095),
        (7.21, 0.0, 1.35, 0.075, 0.075),
    ], segs=10, uv_scale=1.0)
    return mb


# ===========================================================================
# 5. SMOOTH SCULPTED STETSON / CATTLEMAN COWBOY HAT (origin = brow/sweatband center)
#    32 radial segments, curved saddle brim (dips front/back, curls up on sides),
#    creased Cattleman crown with center dent, leather hatband + buckle.
# ===========================================================================
def build_cowboy_hat():
    mb = MeshBuilder()
    SEGS = 32

    def add_surface(mat, rings, uv_scale=1.5, close_top=False, top_pt=None):
        """rings: list of rings (each list of SEGS (x, y, z) points).
        Winding assumes ring index increases upward/inward so (r0[i], r0[j], r1[j], r1[i]) faces outward."""
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for i in range(SEGS):
                j = (i + 1) % SEGS
                mb.add_quad(mat, r0[i], r0[j], r1[j], r1[i], uv_scale)
        if close_top and top_pt is not None:
            r = rings[-1]
            c = mb._add_v(top_pt)
            n = mb._add_n((0.0, 0.0, 1.0))
            t = mb._add_uv((0.5, 0.5))
            g = mb.groups.setdefault(mat, [])
            for i in range(SEGS):
                j = (i + 1) % SEGS
                va = mb._add_v(r[i]); vb = mb._add_v(r[j])
                g.append(((c, t, n), (va, t, n), (vb, t, n)))

    # Helper for saddle-curved cowboy hat brim Z(r_norm, theta):
    #   theta=0 (+X right), theta=pi/2 (+Y front), theta=pi (-X left), theta=3pi/2 (-Y back)
    #   Sides (cos^2 large) curl gracefully UP; front & back (sin^2 large) dip gently DOWN!
    def brim_pt(t_rad, th, z_off=0.0):
        # Inner head oval rx=0.094, ry=0.112 -> outer brim oval rx=0.195, ry=0.225
        rx = 0.092 + t_rad * (0.195 - 0.092)
        ry = 0.110 + t_rad * (0.225 - 0.110)
        x = rx * math.cos(th)
        y = ry * math.sin(th)
        c2 = math.cos(th) ** 2
        s2 = math.sin(th) ** 2
        curl_up = 0.050 * (t_rad ** 1.7) * c2
        dip_fb  = -0.024 * (t_rad ** 1.3) * s2
        return (x, y, 0.005 + curl_up + dip_fb + z_off)

    # Top surface of brim (t goes 1.0 -> 0.0 so outward normal points UP!)
    brim_top = []
    for t_rad in (1.00, 0.78, 0.52, 0.25, 0.00):
        brim_top.append([brim_pt(t_rad, 2.0 * math.pi * i / SEGS, +0.009) for i in range(SEGS)])
    add_surface("hat_felt", brim_top, uv_scale=2.0)

    # Bottom surface of brim (t goes 0.0 -> 1.0 so outward normal points DOWN!)
    brim_bot = []
    for t_rad in (0.00, 0.25, 0.52, 0.78, 1.00):
        brim_bot.append([brim_pt(t_rad, 2.0 * math.pi * i / SEGS, -0.007) for i in range(SEGS)])
    add_surface("hat_felt", brim_bot, uv_scale=2.0)

    # Rounded outer brim lip connecting bottom edge -> top edge
    add_surface("hat_felt", [brim_bot[-1], brim_top[0]], uv_scale=3.0)

    # Leather hatband around crown base (Z = 0.006 .. 0.032)
    band_rings = []
    for z, dr in [(0.004, 0.004), (0.018, 0.005), (0.032, 0.003)]:
        band_rings.append([
            ((0.094 + dr) * math.cos(2.0 * math.pi * i / SEGS),
             (0.112 + dr) * math.sin(2.0 * math.pi * i / SEGS), z)
            for i in range(SEGS)
        ])
    add_surface("leather", band_rings, uv_scale=2.5)
    # Small brass buckle on left side of hatband
    mb.add_box("lamp_amber", -0.104, -0.094, -0.016, 0.016, 0.010, 0.026)

    # Smooth pinched Cattleman crown (Z = 0.030 .. 0.132) with center crease & subtle front side dimples!
    crown_profiles = [
        (0.030, 0.095, 0.113, 0.000, 0.000),
        (0.058, 0.092, 0.110, 0.003, 0.000),
        (0.088, 0.086, 0.104, 0.009, 0.000),
        (0.114, 0.078, 0.096, 0.012, 0.004),
        (0.130, 0.062, 0.082, 0.008, 0.012),
        (0.128, 0.036, 0.060, 0.000, 0.022),  # classic Cattleman center top crease dip!
        (0.114, 0.014, 0.038, 0.000, 0.024),
    ]
    crown_rings = []
    for (z, rx, ry, pinch, crease_drop) in crown_profiles:
        ring = []
        for i in range(SEGS):
            th = 2.0 * math.pi * i / SEGS
            # Slight front-side pinch where a cowboy grabs the hat
            front_side = max(0.0, math.sin(th)) * (math.cos(th) ** 2)
            prx = rx - pinch * front_side
            x = prx * math.cos(th)
            y = ry * math.sin(th)
            # Center longitudinal crease along Y axis (deepest at x=0!)
            center_factor = math.exp(-(x / 0.038) ** 2)
            pz = z - crease_drop * center_factor
            ring.append((x, y, pz))
        crown_rings.append(ring)
    add_surface("hat_felt", crown_rings, uv_scale=2.0, close_top=True, top_pt=(0.0, 0.0, 0.106))
    return mb


# ===========================================================================
# 6. HINGED ANIMATED 6 FT TIMBER STOCKYARD GATE LEAF
#    Pivot (0, 0, 0) = vertical hinge post! Gate leaf extends along +Y (+Z_unity)
#    from +0.10 to +(opening_width - 0.10) so rotating Unity local Y swings it cleanly!
# ===========================================================================
def build_stockyard_gate(opening_width):
    mb = MeshBuilder()
    gt = 0.065
    RAIL_H = 0.15
    RAIL_ZS = [0.24, 0.60, 0.96, 1.32, 1.68]  # top rail = 1.83 m = 6'-0" exact!
    ya = 0.10
    yb = opening_width - 0.10
    # Vertical stiles
    mb.add_box("timber", -gt/2, gt/2, ya, ya + 0.11, 0.22, 1.83, 0.4)
    mb.add_box("timber", -gt/2, gt/2, yb - 0.11, yb, 0.22, 1.83, 0.4)
    # 5 horizontal rails
    for rz in RAIL_ZS:
        mb.add_box("timber", -gt/2, gt/2, ya, yb, rz, rz + RAIL_H, 0.35)
    # Diagonal timber Z-brace (outward normals verified!)
    mb.add_strut("timber", (0.0, ya + 0.06, 0.30), (0.0, yb - 0.06, 1.74), 0.09)
    # Iron strap hinges at pivot (ya) & latch handle at free end (yb)
    for hz in (0.48, 1.48):
        mb.add_box("frame_iron", -gt/2 - 0.015, gt/2 + 0.015, 0.0, ya + 0.38, hz - 0.03, hz + 0.03)
    mb.add_box("frame_iron", -gt/2 - 0.02, gt/2 + 0.02, yb - 0.12, yb + 0.08, 1.02, 1.12)
    return mb


def merge_parts(parts):
    """Helper to assemble parts with (mb, (ox, oy, oz)) offsets for preview rendering."""
    out = MeshBuilder()
    for part, (ox, oy, oz) in parts:
        vb, tb, nb = len(out.verts), len(out.uvs), len(out.norms)
        out.verts.extend((v[0] + ox, v[1] + oy, v[2] + oz) for v in part.verts)
        out.uvs.extend(part.uvs)
        out.norms.extend(part.norms)
        for mat, tris in part.groups.items():
            g = out.groups.setdefault(mat, [])
            for a, b, c in tris:
                g.append(((a[0]+vb, a[1]+tb, a[2]+nb),
                          (b[0]+vb, b[1]+tb, b[2]+nb),
                          (c[0]+vb, c[1]+tb, c[2]+nb)))
    return out


if __name__ == "__main__":
    os.makedirs(MODELS_DIR, exist_ok=True)
    os.makedirs(SHOTS_DIR, exist_ok=True)

    cow_body = build_cow_body()
    cow_head = build_cow_head()
    cow_leg  = build_cow_leg()
    cow_tail = build_cow_tail()

    p_torso  = build_person_torso()
    p_head_c = build_person_head("cowboy")
    p_head_w = build_person_head("worker")
    p_arm    = build_person_arm()
    p_leg    = build_person_leg()

    w_single = build_wheel_single()
    w_dual   = build_wheel_dual()
    t_anim   = bm.build_semi_tractor(include_wheels=False)
    tr_anim  = bm.build_cattle_trailer(open_rear=True, include_wheels=False, include_gates=False)
    gate_l   = build_trailer_gate(-1)
    gate_r   = build_trailer_gate(+1)
    yard_pole = build_yard_light_pole()
    cowboy_hat = build_cowboy_hat()
    gate_26 = build_stockyard_gate(2.60)
    gate_23 = build_stockyard_gate(2.30)

    for fname, mesh in [
        ("cow-body.obj", cow_body),
        ("cow-head.obj", cow_head),
        ("cow-leg.obj", cow_leg),
        ("cow-tail.obj", cow_tail),
        ("person-torso.obj", p_torso),
        ("person-head-cowboy.obj", p_head_c),
        ("person-head-worker.obj", p_head_w),
        ("person-arm.obj", p_arm),
        ("person-leg.obj", p_leg),
        ("semi-wheel-single.obj", w_single),
        ("semi-wheel-dual.obj", w_dual),
        ("semi-tractor-anim.obj", t_anim),
        ("cattle-trailer-anim.obj", tr_anim),
        ("cattle-trailer-gate-l.obj", gate_l),
        ("cattle-trailer-gate-r.obj", gate_r),
        ("yard-light-pole.obj", yard_pole),
        ("cowboy-hat.obj", cowboy_hat),
        ("stockyard-gate-26.obj", gate_26),
        ("stockyard-gate-23.obj", gate_23),
    ]:
        mesh.write_obj(os.path.join(MODELS_DIR, fname))

    # Assemble visual previews of the articulated cow, cowboy, and plant worker!
    cow_full = merge_parts([
        (cow_body, (0.0, 0.0, 0.0)),
        (cow_head, (0.0, 0.56, 1.12)),
        (cow_leg,  (-0.22,  0.42, 0.82)),
        (cow_leg,  (+0.22,  0.42, 0.82)),
        (cow_leg,  (-0.23, -0.52, 0.82)),
        (cow_leg,  (+0.23, -0.52, 0.82)),
        (cow_tail, (0.0, -0.78, 1.18)),
    ])
    cowboy_full = merge_parts([
        (p_torso,  (0.0, 0.0, 0.90)),
        (p_head_c, (0.0, 0.0, 1.46)),
        (p_arm,    (-0.24, 0.0, 1.41)),
        (p_arm,    (+0.24, 0.0, 1.41)),
        (p_leg,    (-0.10, 0.0, 0.90)),
        (p_leg,    (+0.10, 0.0, 0.90)),
    ])
    worker_full = merge_parts([
        (p_torso,  (0.0, 0.0, 0.90)),
        (p_head_w, (0.0, 0.0, 1.46)),
        (p_arm,    (-0.24, 0.0, 1.41)),
        (p_arm,    (+0.24, 0.0, 1.41)),
        (p_leg,    (-0.10, 0.0, 0.90)),
        (p_leg,    (+0.10, 0.0, 0.90)),
    ])

    PW, PH = 520, 420
    sheet = Image.new("RGB", (PW * 3, PH), (20, 20, 24))
    sheet.paste(render_panel(cow_full,    130, 14, PW, PH, "Articulated Beef Cow (Hereford)"), (0, 0))
    sheet.paste(render_panel(cowboy_full, 150, 10, PW, PH, "Articulated Stockyard Cowboy"), (PW, 0))
    sheet.paste(render_panel(worker_full, 150, 10, PW, PH, "Articulated Plant Worker"), (PW * 2, 0))
    out_img = os.path.join(SHOTS_DIR, "animated_parts_preview.png")
    sheet.save(out_img)
    print("Saved preview:", out_img)
    hat_im = render_panel(cowboy_hat, 135, 22, 520, 420, "Sculpted Cattleman Stetson Cowboy Hat")
    hat_im.save(os.path.join(SHOTS_DIR, "cowboy_hat_preview.png"))
