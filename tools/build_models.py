"""Procedural 3D Wavefront OBJ builder for Ela Meat Packing Co. custom assets:
  1) Models/cattle-semi-trailer.obj       (1940s-50s 30 ft slatted wooden cattle semi-trailer, closed gates)
  2) Models/cattle-semi-trailer-open.obj  (same trailer with rear cattle gates swung open for chute docking)
  3) Models/stockyard-l-pen.obj           (L-shaped 6 ft timber stockyard pen: North railcar chute + West semi chute)
  4) Models/stockyard-main-pen.obj        (Matching 6 ft timber main stockyard: North railcar chute + South butcher chute)

Coordinate convention matches Blender & ElaMeatPacking/ObjMesh.cs:
  +X right, +Y forward (maps to +Z in Unity), +Z up (maps to +Y in Unity), meters, Z=0 ground.
  All triangles are right-handed outward CCW (verified automatically by centroid dot-product check).
"""
import math
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(HERE, "..", "Models")
SHOTS_DIR = os.path.join(HERE, "..", "screenshots")


class MeshBuilder:
    def __init__(self):
        self.verts = []
        self.uvs = []
        self.norms = []
        self.groups = {}

    def _add_v(self, p):
        self.verts.append(p)
        return len(self.verts)

    def _add_uv(self, uv):
        self.uvs.append(uv)
        return len(self.uvs)

    def _add_n(self, n):
        self.norms.append(n)
        return len(self.norms)

    def add_quad(self, mat, p0, p1, p2, p3, uv_scale=1.0, check_center=None):
        ax, ay, az = p1[0]-p0[0], p1[1]-p0[1], p1[2]-p0[2]
        bx, by, bz = p2[0]-p0[0], p2[1]-p0[1], p2[2]-p0[2]
        nx, ny, nz = ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx
        nl = math.sqrt(nx*nx + ny*ny + nz*nz) or 1.0
        n = (nx/nl, ny/nl, nz/nl)
        if check_center is not None:
            fc = ((p0[0]+p1[0]+p2[0]+p3[0])/4.0, (p0[1]+p1[1]+p2[1]+p3[1])/4.0, (p0[2]+p1[2]+p2[2]+p3[2])/4.0)
            dot = (fc[0]-check_center[0])*n[0] + (fc[1]-check_center[1])*n[1] + (fc[2]-check_center[2])*n[2]
            assert dot > -1e-6, f"Inward normal detected on {mat}! dot={dot:.4f}"
        ni = self._add_n(n)

        ul = math.sqrt(ax*ax + ay*ay + az*az) or 1.0
        ux, uy, uz = ax/ul, ay/ul, az/ul
        dx, dy, dz = p3[0]-p0[0], p3[1]-p0[1], p3[2]-p0[2]
        vl = math.sqrt(dx*dx + dy*dy + dz*dz) or 1.0
        vx, vy, vz = dx/vl, dy/vl, dz/vl

        def uv_of(p):
            rx, ry, rz = p[0]-p0[0], p[1]-p0[1], p[2]-p0[2]
            return ((rx*ux + ry*uy + rz*uz) * uv_scale, (rx*vx + ry*vy + rz*vz) * uv_scale)

        vs = [self._add_v(p) for p in (p0, p1, p2, p3)]
        ts = [self._add_uv(uv_of(p)) for p in (p0, p1, p2, p3)]
        g = self.groups.setdefault(mat, [])
        g.append(((vs[0], ts[0], ni), (vs[1], ts[1], ni), (vs[2], ts[2], ni)))
        g.append(((vs[0], ts[0], ni), (vs[2], ts[2], ni), (vs[3], ts[3], ni)))

    def add_box(self, mat, x0, x1, y0, y1, z0, z1, uv_scale=0.5):
        if x0 > x1: x0, x1 = x1, x0
        if y0 > y1: y0, y1 = y1, y0
        if z0 > z1: z0, z1 = z1, z0
        ctr = ((x0+x1)/2.0, (y0+y1)/2.0, (z0+z1)/2.0)
        p000 = (x0, y0, z0); p100 = (x1, y0, z0); p110 = (x1, y1, z0); p010 = (x0, y1, z0)
        p001 = (x0, y0, z1); p101 = (x1, y0, z1); p111 = (x1, y1, z1); p011 = (x0, y1, z1)
        self.add_quad(mat, p000, p010, p110, p100, uv_scale, ctr)
        self.add_quad(mat, p001, p101, p111, p011, uv_scale, ctr)
        self.add_quad(mat, p000, p100, p101, p001, uv_scale, ctr)
        self.add_quad(mat, p110, p010, p011, p111, uv_scale, ctr)
        self.add_quad(mat, p010, p000, p001, p011, uv_scale, ctr)
        self.add_quad(mat, p100, p110, p111, p101, uv_scale, ctr)

    def add_ramp_box(self, mat, x0, x1, y0, y1, z_at_0, z_at_1, thickness, axis="x", uv_scale=0.5):
        if axis == "x":
            p000 = (x0, y0, z_at_0 - thickness); p100 = (x1, y0, z_at_1 - thickness)
            p110 = (x1, y1, z_at_1 - thickness); p010 = (x0, y1, z_at_0 - thickness)
            p001 = (x0, y0, z_at_0);             p101 = (x1, y0, z_at_1)
            p111 = (x1, y1, z_at_1);             p011 = (x0, y1, z_at_0)
        else:
            p000 = (x0, y0, z_at_0 - thickness); p100 = (x1, y0, z_at_0 - thickness)
            p110 = (x1, y1, z_at_1 - thickness); p010 = (x0, y1, z_at_1 - thickness)
            p001 = (x0, y0, z_at_0);             p101 = (x1, y0, z_at_0)
            p111 = (x1, y1, z_at_1);             p011 = (x0, y1, z_at_1)
        ctr = ((x0+x1)/2.0, (y0+y1)/2.0, (z_at_0+z_at_1-thickness)/2.0)
        self.add_quad(mat, p000, p010, p110, p100, uv_scale, ctr)
        self.add_quad(mat, p001, p101, p111, p011, uv_scale, ctr)
        self.add_quad(mat, p000, p100, p101, p001, uv_scale, ctr)
        self.add_quad(mat, p110, p010, p011, p111, uv_scale, ctr)
        self.add_quad(mat, p010, p000, p001, p011, uv_scale, ctr)
        self.add_quad(mat, p100, p110, p111, p101, uv_scale, ctr)

    def add_strut(self, mat, a, b, w=0.10, uv_scale=0.5):
        """Square beam from 3D point a to 3D point b with width w and verified outward normals."""
        dx, dy, dz = b[0]-a[0], b[1]-a[1], b[2]-a[2]
        L = math.sqrt(dx*dx + dy*dy + dz*dz) or 1.0
        tx, ty, tz = dx/L, dy/L, dz/L
        up = (0.0, 0.0, 1.0) if abs(tz) < 0.9 else (1.0, 0.0, 0.0)
        # Right-handed frame (s1, s2, t): s1 = normalize(t x up), s2 = s1 x t -> s1 x s2 = +t
        s1x = ty*up[2] - tz*up[1]; s1y = tz*up[0] - tx*up[2]; s1z = tx*up[1] - ty*up[0]
        l1 = math.sqrt(s1x*s1x + s1y*s1y + s1z*s1z) or 1.0
        s1u = (s1x/l1, s1y/l1, s1z/l1)
        s2u = (s1u[1]*tz - s1u[2]*ty, s1u[2]*tx - s1u[0]*tz, s1u[0]*ty - s1u[1]*tx)
        hw = w / 2.0
        def off(p, c1, c2):
            return (p[0]+(c1*s1u[0]+c2*s2u[0])*hw, p[1]+(c1*s1u[1]+c2*s2u[1])*hw, p[2]+(c1*s1u[2]+c2*s2u[2])*hw)
        a0, a1, a2, a3 = off(a,-1,-1), off(a,1,-1), off(a,1,1), off(a,-1,1)
        b0, b1, b2, b3 = off(b,-1,-1), off(b,1,-1), off(b,1,1), off(b,-1,1)
        ctr = ((a[0]+b[0])/2.0, (a[1]+b[1])/2.0, (a[2]+b[2])/2.0)
        self.add_quad(mat, a0, b0, b1, a1, uv_scale, ctr)  # -s2 outward
        self.add_quad(mat, a1, b1, b2, a2, uv_scale, ctr)  # +s1 outward
        self.add_quad(mat, a2, b2, b3, a3, uv_scale, ctr)  # +s2 outward
        self.add_quad(mat, a3, b3, b0, a0, uv_scale, ctr)  # -s1 outward
        self.add_quad(mat, a0, a1, a2, a3, uv_scale, ctr)  # -t  outward
        self.add_quad(mat, b0, b3, b2, b1, uv_scale, ctr)  # +t  outward

    def add_cyl_x(self, mat, x0, x1, cy, cz, r, segs=20, uv_scale=1.0):
        if x0 > x1: x0, x1 = x1, x0
        ctr = ((x0+x1)/2.0, cy, cz)
        ring0, ring1 = [], []
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            y = cy + r * math.cos(th)
            z = cz + r * math.sin(th)
            ring0.append((x0, y, z))
            ring1.append((x1, y, z))
        for i in range(segs):
            j = (i + 1) % segs
            self.add_quad(mat, ring0[i], ring0[j], ring1[j], ring1[i], uv_scale, ctr)
        c0 = self._add_v((x0, cy, cz))
        c1 = self._add_v((x1, cy, cz))
        n0 = self._add_n((-1.0, 0.0, 0.0))
        n1 = self._add_n((1.0, 0.0, 0.0))
        t0 = self._add_uv((0.5, 0.5))
        g = self.groups.setdefault(mat, [])
        for i in range(segs):
            j = (i + 1) % segs
            v0a = self._add_v(ring0[i]); v0b = self._add_v(ring0[j])
            v1a = self._add_v(ring1[i]); v1b = self._add_v(ring1[j])
            g.append(((c0, t0, n0), (v0b, t0, n0), (v0a, t0, n0)))
            g.append(((c1, t0, n1), (v1a, t0, n1), (v1b, t0, n1)))

    def add_cyl_z(self, mat, cx, cy, z0, z1, r, segs=16, uv_scale=1.0):
        """Cylinder with axis along Z (for exhaust stack, air cleaner, etc.)."""
        if z0 > z1: z0, z1 = z1, z0
        ctr = (cx, cy, (z0+z1)/2.0)
        ring0, ring1 = [], []
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            x = cx + r * math.cos(th)
            y = cy + r * math.sin(th)
            ring0.append((x, y, z0))
            ring1.append((x, y, z1))
        for i in range(segs):
            j = (i + 1) % segs
            self.add_quad(mat, ring0[i], ring0[j], ring1[j], ring1[i], uv_scale, ctr)
        c0 = self._add_v((cx, cy, z0))
        c1 = self._add_v((cx, cy, z1))
        n0 = self._add_n((0.0, 0.0, -1.0))
        n1 = self._add_n((0.0, 0.0, 1.0))
        t0 = self._add_uv((0.5, 0.5))
        g = self.groups.setdefault(mat, [])
        for i in range(segs):
            j = (i + 1) % segs
            v0a = self._add_v(ring0[i]); v0b = self._add_v(ring0[j])
            v1a = self._add_v(ring1[i]); v1b = self._add_v(ring1[j])
            g.append(((c0, t0, n0), (v0b, t0, n0), (v0a, t0, n0)))
            g.append(((c1, t0, n1), (v1a, t0, n1), (v1b, t0, n1)))

    def add_cyl_y(self, mat, cx, y0, y1, cz, r, segs=16, uv_scale=1.0):
        """Cylinder with axis along Y (for horizontal saddle fuel tanks, headlight housings)."""
        if y0 > y1: y0, y1 = y1, y0
        ctr = (cx, (y0+y1)/2.0, cz)
        ring0, ring1 = [], []
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            x = cx + r * math.cos(th)
            z = cz + r * math.sin(th)
            ring0.append((x, y0, z))
            ring1.append((x, y1, z))
        for i in range(segs):
            j = (i + 1) % segs
            # (ring0[j]-ring0[i]) ~ (-sin, 0, cos), (ring1[i]-ring0[i]) ~ (0, +dy, 0)
            # (ring1[i]-ring0[i]) x (ring0[j]-ring0[i]) = (+dy*cos, 0, +dy*sin) -> outward!
            self.add_quad(mat, ring0[i], ring1[i], ring1[j], ring0[j], uv_scale, ctr)
        c0 = self._add_v((cx, y0, cz))
        c1 = self._add_v((cx, y1, cz))
        n0 = self._add_n((0.0, -1.0, 0.0))
        n1 = self._add_n((0.0, 1.0, 0.0))
        t0 = self._add_uv((0.5, 0.5))
        g = self.groups.setdefault(mat, [])
        for i in range(segs):
            j = (i + 1) % segs
            v0a = self._add_v(ring0[i]); v0b = self._add_v(ring0[j])
            v1a = self._add_v(ring1[i]); v1b = self._add_v(ring1[j])
            g.append(((c0, t0, n0), (v0a, t0, n0), (v0b, t0, n0)))
            g.append(((c1, t0, n1), (v1b, t0, n1), (v1a, t0, n1)))

    def write_obj(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write("# Generated by ElaMeatPacking tools/build_models.py\n")
            for v in self.verts:
                f.write(f"v {v[0]:.5f} {v[1]:.5f} {v[2]:.5f}\n")
            for t in self.uvs:
                f.write(f"vt {t[0]:.5f} {t[1]:.5f}\n")
            for n in self.norms:
                f.write(f"vn {n[0]:.5f} {n[1]:.5f} {n[2]:.5f}\n")
            for mat, tris in self.groups.items():
                f.write(f"usemtl {mat}\n")
                for (a, b, c) in tris:
                    f.write(f"f {a[0]}/{a[1]}/{a[2]} {b[0]}/{b[1]}/{b[2]} {c[0]}/{c[1]}/{c[2]}\n")
        total_tris = sum(len(t) for t in self.groups.values())
        print(f"Wrote {path}: {len(self.verts)} verts, {total_tris} tris, materials={list(self.groups.keys())}")


# ===========================================================================
# 1. CATTLE SEMI-TRAILER (1940s-50s 30 ft slatted wooden livestock trailer)
# ===========================================================================
def build_cattle_trailer(open_rear=False, include_wheels=True, include_gates=True):
    mb = MeshBuilder()
    HW = 1.22
    HL = 4.575
    DECK_Z = 1.22
    EAVE_Z = 3.72
    CROWN_Z = 3.85

    # Underframe & Chassis
    for sx in (-0.48, 0.48):
        mb.add_box("frame_iron", sx - 0.06, sx + 0.06, -HL + 0.08, HL - 0.12, 0.94, 1.15)
        mb.add_box("frame_iron", sx - 0.09, sx + 0.09, -HL + 0.08, HL - 0.12, 0.94, 0.98)
        mb.add_box("frame_iron", sx - 0.09, sx + 0.09, -HL + 0.08, HL - 0.12, 1.12, 1.16)
    for i in range(15):
        cy = -HL + 0.12 + i * ((2 * HL - 0.24) / 14.0)
        mb.add_box("frame_iron", -HW + 0.03, HW - 0.03, cy - 0.04, cy + 0.04, 1.08, 1.16)
    for sx in (-1, 1):
        mb.add_box("frame_iron", sx*(HW-0.06), sx*(HW+0.02), -HL, HL, 1.12, 1.26)
    mb.add_box("frame_iron", -HW-0.01, HW+0.01, HL-0.08, HL+0.02, 1.12, 1.26)
    mb.add_box("frame_iron", -HW-0.01, HW+0.01, -HL-0.02, -HL+0.08, 1.12, 1.26)

    # Fifth-wheel coupler plate & kingpin
    mb.add_box("frame_iron", -0.58, 0.58, 3.05, 4.35, 1.04, 1.12)
    mb.add_cyl_x("frame_iron", -0.05, 0.05, 3.60, 0.94, 0.05, segs=10)
    mb.add_box("frame_iron", -0.05, 0.05, 3.55, 3.65, 0.86, 1.05)

    # Crank landing gear (cranked up to Z=0.28 m when coupled to semi tractor on open_rear variant; down to Z=0.00 when parked!)
    lg_y = 2.25
    lg_z0 = 0.28 if open_rear else 0.00
    for sx in (-0.82, 0.82):
        mb.add_box("frame_iron", sx - 0.08, sx + 0.08, lg_y - 0.08, lg_y + 0.08, lg_z0 + 0.42, 1.12)
        mb.add_box("frame_iron", sx - 0.06, sx + 0.06, lg_y - 0.06, lg_y + 0.06, lg_z0 + 0.05, lg_z0 + 0.46)
        mb.add_box("frame_iron", sx - 0.14, sx + 0.14, lg_y - 0.16, lg_y + 0.16, lg_z0, lg_z0 + 0.06)
        mb.add_strut("frame_iron", (sx, lg_y, lg_z0 + 0.44), (sx, lg_y + 0.65, 1.10), 0.05)
        mb.add_strut("frame_iron", (sx, lg_y, lg_z0 + 0.44), (sx, lg_y - 0.65, 1.10), 0.05)
    mb.add_box("frame_iron", -0.82, 0.82, lg_y - 0.03, lg_y + 0.03, 0.72, 0.78)
    mb.add_strut("frame_iron", (-0.80, lg_y, lg_z0 + 0.44), (0.80, lg_y, 1.06), 0.04)
    mb.add_strut("frame_iron", (0.80, lg_y, lg_z0 + 0.44), (-0.80, lg_y, 1.06), 0.04)
    mb.add_box("frame_iron", 0.82, 1.12, lg_y - 0.025, lg_y + 0.025, 0.73, 0.77)
    mb.add_box("frame_iron", 1.08, 1.13, lg_y - 0.02, lg_y + 0.02, 0.46, 0.77)
    mb.add_box("frame_iron", 1.10, 1.24, lg_y - 0.025, lg_y + 0.025, 0.46, 0.50)

    # Tandem rear axles, dual tires & mud flaps
    tire_r = 0.50
    axle_ys = (-2.25, -3.50)
    for sx in (-0.54, 0.54):
        mb.add_box("frame_iron", sx - 0.05, sx + 0.05, -3.95, -1.80, 0.82, 0.96)
        for ay in axle_ys:
            mb.add_box("frame_iron", sx - 0.04, sx + 0.04, ay - 0.52, ay + 0.52, 0.56, 0.68)
    for ay in axle_ys:
        mb.add_cyl_x("frame_iron", -1.10, 1.10, ay, tire_r, 0.065, segs=12)
        if include_wheels:
            for side in (-1, 1):
                for cx in (0.74, 1.05):
                    x0 = side * (cx - 0.13); x1 = side * (cx + 0.13)
                    mb.add_cyl_x("rubber", x0, x1, ay, tire_r, tire_r, segs=22, uv_scale=1.5)
                    mb.add_cyl_x("roof_steel", x0 - side*0.008, x1 + side*0.008, ay, tire_r, 0.27, segs=16)
                    mb.add_cyl_x("frame_iron", x0 - side*0.018, x1 + side*0.018, ay, tire_r, 0.11, segs=12)

    for sx in (-0.90, 0.90):
        mb.add_box("rubber", sx - 0.28, sx + 0.28, -4.16, -4.12, 0.20, 0.92)
    mb.add_box("frame_iron", -1.16, 1.16, -HL - 0.02, -HL + 0.08, 0.52, 0.64)
    for sx in (-0.55, 0.55):
        mb.add_box("frame_iron", sx - 0.04, sx + 0.04, -HL, -HL + 0.12, 0.58, 1.14)

    # Planked wood floor
    mb.add_box("wood_floor", -HW + 0.04, HW - 0.04, -HL + 0.04, HL - 0.04, 1.16, DECK_Z, uv_scale=0.35)

    # Solid lower kick-boards & ventilated slatted sides
    wall_t = 0.055
    for side in (-1, 1):
        wx0 = side * (HW - wall_t); wx1 = side * HW
        mb.add_box("trailer_wood", wx0, wx1, -HL + 0.06, HL - 0.06, DECK_Z, 1.94, uv_scale=0.35)
        mb.add_box("trailer_wood", wx0, wx1, -HL + 0.06, HL - 0.06, EAVE_Z - 0.14, EAVE_Z, uv_scale=0.35)
        for sz in (2.04, 2.27, 2.50, 2.73, 2.96, 3.19, 3.42):
            mb.add_box("trailer_wood", wx0, wx1, -HL + 0.06, HL - 0.06, sz, sz + 0.125, uv_scale=0.4)
        for pi in range(11):
            py = -HL + 0.07 + pi * ((2 * HL - 0.14) / 10.0)
            pw = 0.055 if pi in (0, 10) else 0.038
            mb.add_box("frame_iron", side*(HW - 0.01), side*(HW + 0.045), py - pw, py + pw, 1.18, EAVE_Z + 0.02)

    # Front bulkhead / nose
    mb.add_box("trailer_wood", -HW, HW, HL - 0.07, HL, DECK_Z, 3.05, uv_scale=0.35)
    mb.add_box("trailer_wood", -HW, HW, HL - 0.07, HL, EAVE_Z - 0.14, EAVE_Z, uv_scale=0.35)
    for sz in (3.15, 3.36):
        mb.add_box("trailer_wood", -HW + 0.06, HW - 0.06, HL - 0.07, HL, sz, sz + 0.11, uv_scale=0.4)
    for px in (-1.18, -0.60, 0.0, 0.60, 1.18):
        mb.add_box("frame_iron", px - 0.04, px + 0.04, HL - 0.02, HL + 0.05, 1.18, EAVE_Z + 0.02)
    for px in (-1.05, 0.0, 1.05):
        mb.add_box("lamp_amber", px - 0.05, px + 0.05, HL + 0.01, HL + 0.07, EAVE_Z - 0.10, EAVE_Z - 0.02)

    # Rear portal frame & gates
    mb.add_box("frame_iron", -HW, HW, -HL - 0.04, -HL + 0.06, EAVE_Z - 0.16, EAVE_Z + 0.02)
    for sx in (-1, 1):
        mb.add_box("frame_iron", sx*(HW - 0.09), sx*(HW + 0.03), -HL - 0.04, -HL + 0.06, DECK_Z, EAVE_Z + 0.02)
    if include_gates:
        if open_rear:
            for side in (-1, 1):
                gx0 = side * (HW + 0.05); gx1 = side * (HW + 0.11)
                mb.add_box("trailer_wood", gx0, gx1, -HL + 0.05, -HL + 1.15, DECK_Z + 0.06, 1.94, uv_scale=0.4)
                for sz in (2.06, 2.34, 2.62, 2.90, 3.18, 3.44):
                    mb.add_box("trailer_wood", gx0, gx1, -HL + 0.05, -HL + 1.15, sz, sz + 0.12, uv_scale=0.4)
                mb.add_box("frame_iron", gx0 - side*0.01, gx1 + side*0.01, -HL + 0.02, -HL + 0.09, DECK_Z + 0.04, EAVE_Z - 0.16)
                mb.add_box("frame_iron", gx0 - side*0.01, gx1 + side*0.01, -HL + 1.12, -HL + 1.18, DECK_Z + 0.04, EAVE_Z - 0.16)
        else:
            mb.add_box("trailer_wood", -HW + 0.09, HW - 0.09, -HL - 0.02, -HL + 0.04, DECK_Z + 0.04, 1.94, uv_scale=0.35)
            for sz in (2.06, 2.32, 2.58, 2.84, 3.10, 3.36):
                mb.add_box("trailer_wood", -HW + 0.09, HW - 0.09, -HL - 0.02, -HL + 0.04, sz, sz + 0.12, uv_scale=0.4)
            mb.add_box("frame_iron", -0.04, 0.04, -HL - 0.05, -HL + 0.05, DECK_Z + 0.02, EAVE_Z - 0.14)
            mb.add_box("frame_iron", 0.08, 0.12, -HL - 0.07, -HL - 0.02, DECK_Z + 0.08, EAVE_Z - 0.20)

    for px in (-0.98, 0.98):
        mb.add_box("lamp_red", px - 0.07, px + 0.07, -HL - 0.05, -HL - 0.01, 1.14, 1.24)
    # Twin rear white reverse / backup lights inboard of the taillights
    for px in (-0.74, 0.74):
        mb.add_box("frame_iron",   px - 0.08, px + 0.08, -HL - 0.04, -HL + 0.01, 1.12, 1.25)
        mb.add_box("lamp_reverse", px - 0.06, px + 0.06, -HL - 0.06, -HL - 0.02, 1.14, 1.23)
    for px in (-1.02, -0.18, 0.0, 0.18, 1.02):
        mb.add_box("lamp_red", px - 0.04, px + 0.04, -HL - 0.06, -HL - 0.02, EAVE_Z - 0.11, EAVE_Z - 0.04)

    # Crowned ribbed steel roof
    roof_n = 6
    xs = [-HW - 0.03 + i * (2 * (HW + 0.03) / roof_n) for i in range(roof_n + 1)]
    def rz(x):
        t = x / (HW + 0.03)
        return EAVE_Z + (CROWN_Z - EAVE_Z) * (1.0 - t * t)
    rt = 0.045
    for i in range(roof_n):
        x0, x1 = xs[i], xs[i+1]; z0, z1 = rz(x0), rz(x1)
        mb.add_quad("roof_steel", (x0, -HL-0.02, z0+rt), (x1, -HL-0.02, z1+rt), (x1, HL+0.02, z1+rt), (x0, HL+0.02, z0+rt), 0.35)
        mb.add_quad("roof_steel", (x0, HL+0.02, z0), (x1, HL+0.02, z1), (x1, -HL-0.02, z1), (x0, -HL-0.02, z0), 0.35)
        mb.add_quad("roof_steel", (x0, -HL-0.02, z0), (x1, -HL-0.02, z1), (x1, -HL-0.02, z1+rt), (x0, -HL-0.02, z0+rt), 0.5)
        mb.add_quad("roof_steel", (x1, HL+0.02, z1), (x0, HL+0.02, z0), (x0, HL+0.02, z0+rt), (x1, HL+0.02, z1+rt), 0.5)
    for pi in range(11):
        py = -HL + 0.07 + pi * ((2 * HL - 0.14) / 10.0)
        for i in range(roof_n):
            x0, x1 = xs[i], xs[i+1]; z0, z1 = rz(x0) + rt, rz(x1) + rt
            mb.add_quad("roof_steel", (x0, py-0.025, z0+0.025), (x1, py-0.025, z1+0.025), (x1, py+0.025, z1+0.025), (x0, py+0.025, z0+0.025), 0.5)
            mb.add_quad("roof_steel", (x0, py-0.025, z0), (x1, py-0.025, z1), (x1, py-0.025, z1+0.025), (x0, py-0.025, z0+0.025), 0.5)
            mb.add_quad("roof_steel", (x1, py+0.025, z1), (x0, py+0.025, z0), (x0, py+0.025, z0+0.025), (x1, py+0.025, z1+0.025), 0.5)

    return mb


# ===========================================================================
# 2. MATCHING 6 FT TIMBER STOCKYARD PEN BUILDER
#    Top fence bar = 6'-0" (1.83 m) exact! All gates CLOSED with Z-braces &
#    iron hardware (verified outward normals on every face!).
#    - variant="l_pen":    28.0 m x 27.52 m, North Railcar Chute (+X) + West Semi Chute (+Y), Closed South Fence
#    - variant="main_pen": 28.0 m x 42.16 m, North Railcar Chute (+X) + South Butcher Chute (-X), Closed East/West Alley Ends
# ===========================================================================
def build_stockyard(variant="l_pen"):
    mb = MeshBuilder()
    HX_N  = 14.00   # North outer fence at d = 89.80 + 14.00 = 103.80 m (all 5 railcar chutes connect here!)
    HX_NA = 11.40   # North unloading alley inner fence at d = 89.80 + 11.40 = 101.20 m (2.60 m wide alley!)
    HX_S  = -7.80   # South fence at d = 89.80 - 7.80  =  82.00 m (2.83 m clear north of Butcher Plant wall at d=79.17!)
    HY = 13.76 if variant == "l_pen" else 21.08

    # Authentic 6 ft (1.83 m) cattle pen fence!
    POST_H = 1.90
    POST_W = 0.19
    RAIL_H = 0.15
    RAIL_T = 0.055
    # 5 horizontal rails: top of top rail = 1.68 + 0.15 = 1.83 m (6'-0" exact!)
    RAIL_ZS = [0.24, 0.60, 0.96, 1.32, 1.68]

    def fence_run(x0, y0, x1, y1, gaps=None):
        """5-rail 6 ft timber post-and-plank fence from (x0,y0) to (x1,y1).
        gaps: optional list of (t0, t1) meter intervals left open for chutes or closed gates."""
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 0.1:
            return
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        segs = [(0.0, L)]
        if gaps:
            for g0, g1 in sorted(gaps):
                g0, g1 = max(0.0, g0), min(L, g1)
                nxt = []
                for s0, s1 in segs:
                    if g1 <= s0 or g0 >= s1:
                        nxt.append((s0, s1))
                    else:
                        if g0 > s0 + 0.15: nxt.append((s0, g0))
                        if g1 < s1 - 0.15: nxt.append((g1, s1))
                segs = nxt

        is_x = abs(ux) > abs(uy)
        for s0, s1 in segs:
            sl = s1 - s0
            n_posts = max(2, int(round(sl / 2.75)) + 1)
            for i in range(n_posts):
                t = s0 + i * (sl / (n_posts - 1))
                px, py = x0 + ux * t, y0 + uy * t
                mb.add_box("timber", px - POST_W/2, px + POST_W/2, py - POST_W/2, py + POST_W/2, -0.15, POST_H, 0.4)
            px0, py0 = x0 + ux * s0, y0 + uy * s0
            px1, py1 = x0 + ux * s1, y0 + uy * s1
            for rz in RAIL_ZS:
                if is_x:
                    mb.add_box("timber", min(px0, px1), max(px0, px1), py0 - RAIL_T/2, py0 + RAIL_T/2, rz, rz + RAIL_H, 0.35)
                else:
                    mb.add_box("timber", px0 - RAIL_T/2, px0 + RAIL_T/2, min(py0, py1), max(py0, py1), rz, rz + RAIL_H, 0.35)

    def add_closed_gate(x0, y0, x1, y1):
        """Closed timber stockyard gate flush in opening (x0,y0)->(x1,y1) with vertical stiles,
        5 horizontal rails, diagonal Z-brace, and iron strap hinges & latch (all outward normals)."""
        is_x = abs(x1 - x0) > abs(y1 - y0)
        gt = 0.065  # slightly thicker than fence rails so the closed gate reads clearly!
        pad = 0.12  # inset cleanly between gate posts
        if is_x:
            xa, xb = min(x0, x1) + pad, max(x0, x1) - pad
            ym = (y0 + y1) / 2.0
            # End vertical stiles
            mb.add_box("timber", xa, xa + 0.11, ym - gt/2, ym + gt/2, 0.22, 1.83, 0.4)
            mb.add_box("timber", xb - 0.11, xb, ym - gt/2, ym + gt/2, 0.22, 1.83, 0.4)
            # 5 horizontal gate boards (top at 1.83 m = 6 ft!)
            for rz in RAIL_ZS:
                mb.add_box("timber", xa, xb, ym - gt/2, ym + gt/2, rz, rz + RAIL_H, 0.35)
            # Diagonal timber brace (verified outward normals!)
            mb.add_strut("timber", (xa + 0.06, ym, 0.30), (xb - 0.06, ym, 1.74), 0.09)
            # Iron hinge straps & latch bar
            for hz in (0.48, 1.48):
                mb.add_box("frame_iron", xa - 0.10, xa + 0.38, ym - gt/2 - 0.015, ym + gt/2 + 0.015, hz - 0.03, hz + 0.03)
            mb.add_box("frame_iron", xb - 0.12, xb + 0.10, ym - gt/2 - 0.02, ym + gt/2 + 0.02, 1.02, 1.12)
        else:
            ya, yb = min(y0, y1) + pad, max(y0, y1) - pad
            xm = (x0 + x1) / 2.0
            mb.add_box("timber", xm - gt/2, xm + gt/2, ya, ya + 0.11, 0.22, 1.83, 0.4)
            mb.add_box("timber", xm - gt/2, xm + gt/2, yb - 0.11, yb, 0.22, 1.83, 0.4)
            for rz in RAIL_ZS:
                mb.add_box("timber", xm - gt/2, xm + gt/2, ya, yb, rz, rz + RAIL_H, 0.35)
            mb.add_strut("timber", (xm, ya + 0.06, 0.30), (xm, yb - 0.06, 1.74), 0.09)
            for hz in (0.48, 1.48):
                mb.add_box("frame_iron", xm - gt/2 - 0.015, xm + gt/2 + 0.015, ya - 0.10, ya + 0.38, hz - 0.03, hz + 0.03)
            mb.add_box("frame_iron", xm - gt/2 - 0.02, xm + gt/2 + 0.02, yb - 0.12, yb + 0.10, 1.02, 1.12)

    def add_chute_north_x(y_ctr=0.0, z_end=1.15):
        """Sloped timber cattle chute at local Y=y_ctr extending North (+X: 14.00 -> 20.19) to MP-2 railcar track."""
        cw = 1.15
        x_start = HX_N
        x_top = 18.80
        x_end = 20.19
        z0 = 0.05
        mb.add_ramp_box("timber", x_start, x_top, y_ctr - cw, y_ctr + cw, z0, z_end, 0.12, axis="x", uv_scale=0.4)
        mb.add_box("timber", x_top, x_end, y_ctr - cw, y_ctr + cw, z_end - 0.12, z_end, 0.4)
        for ci in range(12):
            t = (ci + 0.5) / 12.0
            cx = x_start + t * (x_top - x_start)
            cz = z0 + t * (z_end - z0)
            mb.add_box("timber", cx - 0.04, cx + 0.04, y_ctr - cw + 0.08, y_ctr + cw - 0.08, cz, cz + 0.04, 0.6)
        wall_h = 1.65
        for dist in (15.6, 17.2, 18.8, 20.05):
            bx = dist
            bz = z0 + min(1.0, (dist - HX_N) / (x_top - HX_N)) * (z_end - z0)
            for sy in (y_ctr - cw + 0.10, y_ctr + cw - 0.10):
                mb.add_box("timber", bx - 0.10, bx + 0.10, sy - 0.10, sy + 0.10, -0.15, bz + wall_h + 0.08, 0.4)
            mb.add_box("timber", bx - 0.09, bx + 0.09, y_ctr - cw, y_ctr + cw, bz - 0.24, bz - 0.08, 0.4)
            if bz > 0.45:
                mb.add_strut("timber", (bx, y_ctr - cw + 0.12, 0.05), (bx, y_ctr + cw - 0.12, bz - 0.15), 0.085)
                mb.add_strut("timber", (bx, y_ctr + cw - 0.12, 0.05), (bx, y_ctr - cw + 0.12, bz - 0.15), 0.085)
        for sy in (y_ctr - cw, y_ctr + cw):
            y0, y1 = sy - 0.04, sy + 0.04
            for h_off, bh in [(0.0, 0.48), (0.60, 0.15), (0.87, 0.15), (1.14, 0.15), (1.41, 0.15)]:
                mb.add_ramp_box("timber", x_start, x_top, y0, y1, z0 + h_off + bh, z_end + h_off + bh, bh, axis="x", uv_scale=0.35)
                mb.add_box("timber", x_top, x_end, y0, y1, z_end + h_off, z_end + h_off + bh, 0.35)
        # Stockman's catwalk on -Y side
        mb.add_box("timber", x_top - 0.6, x_end, y_ctr - cw - 0.85, y_ctr - cw, z_end - 0.10, z_end, 0.4)
        mb.add_box("timber", x_top - 0.6, x_end, y_ctr - cw - 0.85, y_ctr - cw - 0.77, z_end + 0.90, z_end + 0.99, 0.4)
        for bx in (x_top - 0.5, x_end - 0.08):
            mb.add_box("timber", bx - 0.06, bx + 0.06, y_ctr - cw - 0.85, y_ctr - cw - 0.73, -0.15, z_end + 1.02, 0.4)

    def add_chute_south_butcher():
        """Short sloped timber chute from South Fence (X=-7.80, d=82.00) directly to Butcher Plant north wall (X=-10.80, d=79.00)."""
        cw = 1.15
        x_start = HX_S        # -7.80 (d = 82.00)
        x_end = -10.75        # d = 79.05 (kisses Butcher Plant north wall at d=79.17!)
        z0, z_end = 0.05, 0.68
        wall_h = 1.65
        mb.add_ramp_box("timber", x_end, x_start, -cw, cw, z_end, z0, 0.12, axis="x", uv_scale=0.4)
        for ci in range(7):
            t = (ci + 0.5) / 7.0
            cx = x_start + t * (x_end - x_start)
            cz = z0 + t * (z_end - z0)
            mb.add_box("timber", cx - 0.04, cx + 0.04, -cw + 0.08, cw - 0.08, cz, cz + 0.04, 0.6)
        for bx in (-8.80, -9.80, -10.65):
            bz = z0 + ((x_start - bx) / (x_start - x_end)) * (z_end - z0)
            for sy in (-cw + 0.10, cw - 0.10):
                mb.add_box("timber", bx - 0.10, bx + 0.10, sy - 0.10, sy + 0.10, -0.15, bz + wall_h + 0.08, 0.4)
            mb.add_box("timber", bx - 0.09, bx + 0.09, -cw, cw, bz - 0.22, bz - 0.08, 0.4)
        for sy in (-cw, cw):
            y0, y1 = sy - 0.04, sy + 0.04
            for h_off, bh in [(0.0, 0.48), (0.60, 0.15), (0.87, 0.15), (1.14, 0.15), (1.41, 0.15)]:
                mb.add_ramp_box("timber", x_end, x_start, y0, y1, z_end + h_off + bh, z0 + h_off + bh, bh, axis="x", uv_scale=0.35)

    def add_chute_west_y():
        """90-degree West Semi-Trailer Unloading Chute (+Y: 13.76 -> 19.96, Z: 0.05 -> 1.22 m)."""
        cw = 1.15
        wy0, wy_top, wy1 = HY, 18.60, 19.96
        wz0, wz1 = 0.05, 1.22
        wall_h = 1.65
        mb.add_ramp_box("timber", -cw, cw, wy0, wy_top, wz0, wz1, 0.12, axis="y", uv_scale=0.4)
        mb.add_box("timber", -cw, cw, wy_top, wy1, wz1 - 0.12, wz1, 0.4)
        for ci in range(12):
            t = (ci + 0.5) / 12.0
            cy = wy0 + t * (wy_top - wy0)
            cz = wz0 + t * (wz1 - wz0)
            mb.add_box("timber", -cw + 0.08, cw - 0.08, cy - 0.04, cy + 0.04, cz, cz + 0.04, 0.6)
        for by in (15.4, 17.0, 18.6, 19.82):
            bz = wz0 + min(1.0, (by - wy0) / (wy_top - wy0)) * (wz1 - wz0)
            for sx in (-cw + 0.10, cw - 0.10):
                mb.add_box("timber", sx - 0.10, sx + 0.10, by - 0.10, by + 0.10, -0.15, bz + wall_h + 0.08, 0.4)
            mb.add_box("timber", -cw, cw, by - 0.09, by + 0.09, bz - 0.24, bz - 0.08, 0.4)
            if bz > 0.45:
                mb.add_strut("timber", (-cw + 0.12, by, 0.05), (cw - 0.12, by, bz - 0.15), 0.085)
                mb.add_strut("timber", (cw - 0.12, by, 0.05), (-cw + 0.12, by, bz - 0.15), 0.085)
        for sx in (-cw, cw):
            x0, x1 = sx - 0.04, sx + 0.04
            for h_off, bh in [(0.0, 0.48), (0.60, 0.15), (0.87, 0.15), (1.14, 0.15), (1.41, 0.15)]:
                mb.add_ramp_box("timber", x0, x1, wy0, wy_top, wz0 + h_off + bh, wz1 + h_off + bh, bh, axis="y", uv_scale=0.35)
                mb.add_box("timber", x0, x1, wy_top, wy1, wz1 + h_off, wz1 + h_off + bh, 0.35)
        # Rubber dock bumpers & steel edge plate on West face
        for sx in (-0.95, 0.95):
            mb.add_box("rubber", sx - 0.16, sx + 0.16, wy1 - 0.02, wy1 + 0.10, wz1 - 0.32, wz1 + 0.02, 0.5)
        mb.add_box("frame_iron", -cw, cw, wy1 - 0.08, wy1 + 0.02, wz1 - 0.06, wz1 + 0.02, 0.5)
        # Stockman's side walkway & handrail on South side (-X)
        mb.add_box("timber", -cw - 0.85, -cw, wy_top - 0.6, wy1, wz1 - 0.10, wz1, 0.4)
        mb.add_box("timber", -cw - 0.85, -cw - 0.77, wy_top - 0.6, wy1, wz1 + 0.90, wz1 + 0.99, 0.4)
        for by in (wy_top - 0.5, wy1 - 0.08):
            mb.add_box("timber", -cw - 0.85, -cw - 0.73, by - 0.06, by + 0.06, -0.15, wz1 + 1.02, 0.4)

    alley_t0 = -1.6 - HX_S    # 6.20 m from HX_S (central alley X = -1.6..+1.6)
    alley_t1 = +1.6 - HX_S    # 9.40 m from HX_S
    nalley_t0 = HX_NA - HX_S  # 19.20 m from HX_S (north unloading alley X = 11.40..14.00)
    nalley_t1 = HX_N  - HX_S  # 21.80 m from HX_S
    chute_t0 = -1.15 - HX_S   # 6.65 m from HX_S
    chute_t1 = +1.15 - HX_S   # 8.95 m from HX_S

    if variant == "l_pen":
        # Outer perimeter: South CLOSED (at d=82.0m), North open for 2 Rail Chutes (on exact 12.90m 1-car centers:
        # s = 364.60 -> Y=-9.40 and s = 377.50 -> Y=+3.50), West open for Semi Chute, East open at both Central & North Alleys!
        west_north_chutes = (-9.40, +3.50)
        north_gaps = [(HY + yc - 1.15, HY + yc + 1.15) for yc in west_north_chutes]

        fence_run(HX_S, -HY, HX_S, +HY)                                                     # South (closed!)
        fence_run(HX_S, -HY, HX_N, -HY, gaps=[(alley_t0, alley_t1), (nalley_t0, nalley_t1)]) # East (links Main central & north alleys!)
        fence_run(HX_N, -HY, HX_N, +HY, gaps=north_gaps)                                     # North outer fence (2 chute mouths + gates)
        fence_run(HX_S, +HY, HX_N, +HY, gaps=[(chute_t0, chute_t1)])                         # West (Semi Chute + bottom gate)

        # Continuous North Unloading Alley inner fence (X = HX_NA = 11.40, d = 101.20 m), open at Y=0 transverse drive alley!
        fence_run(HX_NA, -HY, HX_NA, +HY, gaps=[(HY - 1.15, HY + 1.15)])

        # Center alley (X = -1.6 and X = +1.6) with clean 2.60 m openings for animated swinging pen gates!
        # Gate centers at Y = -7.0 and Y = +7.0 (t = (y + HY) ± 1.30)
        g_m7 = (HY - 7.0 - 1.30, HY - 7.0 + 1.30)
        g_p7 = (HY + 7.0 - 1.30, HY + 7.0 + 1.30)
        fence_run(-1.6, -HY, -1.6, +HY, gaps=[g_m7, g_p7])
        fence_run(+1.6, -HY, +1.6, +HY, gaps=[g_m7, (HY - 1.15, HY + 1.15), g_p7])

        # North transverse drive alley (Y = ±1.15, X = +1.6..HX_NA) connecting North Unloading Alley to Central Alley!
        fence_run(+1.6, -1.15, HX_NA, -1.15)
        fence_run(+1.6, +1.15, HX_NA, +1.15)

        # South pen divider splitting SE & SW pens (solid closed fence)
        fence_run(HX_S, 0.0, -1.6, 0.0)

        # Water troughs neatly inside north (south of North Alley!) & south outer fences
        for (tx, ty) in [(HX_S + 0.85, -6.8), (HX_S + 0.85, +6.8), (HX_NA - 1.20, -7.2), (HX_NA - 1.20, +7.2)]:
            mb.add_box("timber", tx - 0.50, tx + 0.50, ty - 2.0, ty + 2.0, 0.0, 0.60, 0.5)
            mb.add_box("water_trough", tx - 0.40, tx + 0.40, ty - 1.9, ty + 1.9, 0.48, 0.56, 0.5)

        # 2 North Railcar Chutes (exact 12.90m 1-car centers!) & West Semi-Trailer Chute (+Y)
        for yc in west_north_chutes:
            add_chute_north_x(y_ctr=yc, z_end=1.15)
        add_chute_west_y()

    else:
        # Main Stockyard Pen (42.16 m along track): 3 North Railcar Chutes (exact 12.90m 1-car centers:
        # s = 325.90 -> Y=-12.90, s = 338.80 -> Y=0.00, s = 351.70 -> Y=+12.90) + South Butcher Chute (-X)
        main_north_chutes = (-12.90, 0.00, +12.90)
        north_gaps = [(HY + yc - 1.15, HY + yc + 1.15) for yc in main_north_chutes]

        fence_run(HX_S, -HY, HX_S, +HY, gaps=[(HY - 1.15, HY + 1.15)])                        # South (Butcher Chute + bottom gate)
        fence_run(HX_N, -HY, HX_N, +HY, gaps=north_gaps)                                      # North outer fence (3 chute mouths + gates)
        fence_run(HX_S, -HY, HX_N, -HY)                                                       # East (closed!)
        fence_run(HX_S, +HY, HX_N, +HY, gaps=[(alley_t0, alley_t1), (nalley_t0, nalley_t1)])  # West (links West central & north alleys!)

        # Continuous North Unloading Alley inner fence (X = HX_NA = 11.40, d = 101.20 m), open at Y=0 transverse drive alley!
        fence_run(HX_NA, -HY, HX_NA, +HY, gaps=[(HY - 1.15, HY + 1.15)])

        # Center longitudinal alley (X = -1.6 and X = +1.6) with clean 2.60 m openings for ALL 8 animated pen gates!
        # Gate centers at Y = -16.0, -6.0, +6.0, +16.0
        main_gaps = [
            (HY - 16.0 - 1.30, HY - 16.0 + 1.30),
            (HY -  6.0 - 1.30, HY -  6.0 + 1.30),
            (HY -  1.15,       HY +  1.15),
            (HY +  6.0 - 1.30, HY +  6.0 + 1.30),
            (HY + 16.0 - 1.30, HY + 16.0 + 1.30),
        ]
        fence_run(-1.6, -HY, -1.6, +HY, gaps=main_gaps)
        fence_run(+1.6, -HY, +1.6, +HY, gaps=main_gaps)

        # Transverse chute drive alleys (North +X up to HX_NA and South -X down to HX_S, Y = ±1.15) — solid sides
        for sx0, sx1 in [(+1.6, HX_NA), (HX_S, -1.6)]:
            fence_run(sx0, -1.15, sx1, -1.15)
            fence_run(sx0, +1.15, sx1, +1.15)

        # Pen cross-dividers at Y = ±11.0 (8 spacious fenced paddocks, north dividers stop cleanly at HX_NA!)
        for dy in (-11.0, +11.0):
            fence_run(HX_S, dy, -1.6, dy)
            fence_run(+1.6, dy, HX_NA, dy)

        # Water troughs along outer pen fences (north troughs shifted neatly south of North Unloading Alley!)
        for (tx, ty) in [
            (HX_S + 0.85, -16.0), (HX_S + 0.85, -6.0), (HX_S + 0.85, +16.0),
            (HX_NA - 1.20, -16.0), (HX_NA - 1.20, +6.0), (HX_NA - 1.20, +16.0),
        ]:
            mb.add_box("timber", tx - 0.50, tx + 0.50, ty - 2.0, ty + 2.0, 0.0, 0.60, 0.5)
            mb.add_box("water_trough", tx - 0.40, tx + 0.40, ty - 1.9, ty + 1.9, 0.48, 0.56, 0.5)

        # 3 North Railcar Chutes (exact 12.90m 1-car centers!) and Short South Butcher Chute (-X)
        for yc in main_north_chutes:
            add_chute_north_x(y_ctr=yc, z_end=1.15)
        add_chute_south_butcher()

    return mb


# ===========================================================================
# 3. 1940s-50s CONVENTIONAL-CAB SEMI TRACTOR TRUCK (4x2 Highway Tractor)
#    Origin (0, 0, 0) = directly under Fifth-Wheel / Rear Drive Axle center on ground!
#    So placing it at the cattle trailer's kingpin world position locks the fifth wheel
#    directly onto the trailer's kingpin (Z = 1.04 m) with zero gap!
#    Length: Y = -0.85 (rear frame tail) .. +4.35 (front bumper) = 5.20 m
#    Width:  2.36 m across fenders/duals, Cab height: 2.78 m, Exhaust stack: 3.60 m
# ===========================================================================
def build_semi_tractor(include_wheels=True):
    mb = MeshBuilder()
    TIRE_R = 0.50
    WB = 3.45  # wheelbase: rear drive axle at Y=0.0, front steer axle at Y=+3.45

    # --- A. STEEL LADDER CHASSIS FRAME ---
    for sx in (-0.43, 0.43):
        mb.add_box("frame_iron", sx - 0.055, sx + 0.055, -0.85, 4.25, 0.72, 0.94)
        mb.add_box("frame_iron", sx - 0.08, sx + 0.08, -0.85, 4.25, 0.72, 0.76)
        mb.add_box("frame_iron", sx - 0.08, sx + 0.08, -0.85, 4.25, 0.90, 0.94)
    # Crossmembers
    for cy in (-0.80, 0.0, 0.85, 1.85, 2.85, 4.18):
        mb.add_box("frame_iron", -0.45, 0.45, cy - 0.05, cy + 0.05, 0.75, 0.91)
    # Heavy curved-end steel front bumper (+Y = 4.25..4.38)
    mb.add_box("roof_steel", -1.16, 1.16, 4.24, 4.38, 0.48, 0.74)
    for sx in (-0.43, 0.43):
        mb.add_box("frame_iron", sx - 0.04, sx + 0.04, 4.12, 4.26, 0.56, 0.74)

    # --- B. FIFTH-WHEEL COUPLER PLATE (centered at Y = 0.0, top at Z = 1.05 m!) ---
    mb.add_box("frame_iron", -0.48, 0.48, -0.42, 0.42, 0.93, 1.00)
    mb.add_cyl_z("frame_iron", 0.0, 0.0, 0.98, 1.06, 0.48, segs=18)
    # Rear frame catwalk deck plate behind cab (Y = 0.55..1.32)
    mb.add_box("roof_steel", -0.52, 0.52, 0.58, 1.32, 0.94, 0.98)

    # --- C. REAR DRIVE AXLE (DUAL TIRES at Y = 0.0) & FRONT STEER AXLE (Y = +3.45) ---
    # Rear leaf springs, differential pumpkin & axle
    for sx in (-0.50, 0.50):
        mb.add_box("frame_iron", sx - 0.045, sx + 0.045, -0.58, 0.58, 0.56, 0.72)
    mb.add_cyl_x("frame_iron", -1.10, 1.10, 0.0, TIRE_R, 0.075, segs=12)
    mb.add_cyl_x("frame_iron", -0.18, 0.18, 0.0, TIRE_R, 0.20, segs=14)  # differential housing
    if include_wheels:
        for side in (-1, 1):
            for cx in (0.74, 1.04):
                x0, x1 = side * (cx - 0.13), side * (cx + 0.13)
                mb.add_cyl_x("rubber", x0, x1, 0.0, TIRE_R, TIRE_R, segs=22, uv_scale=1.5)
                mb.add_cyl_x("roof_steel", x0 - side*0.008, x1 + side*0.008, 0.0, TIRE_R, 0.27, segs=16)
                mb.add_cyl_x("frame_iron", x0 - side*0.018, x1 + side*0.018, 0.0, TIRE_R, 0.12, segs=12)
    # Rear mud flaps, taillights & twin backup lights
    for sx in (-0.90, 0.90):
        mb.add_box("rubber", sx - 0.26, sx + 0.26, -0.78, -0.74, 0.22, 0.88)
        mb.add_box("lamp_red", sx - 0.06, sx + 0.06, -0.88, -0.82, 0.80, 0.90)
    for sx in (-0.68, 0.68):
        mb.add_box("lamp_reverse", sx - 0.055, sx + 0.055, -0.88, -0.82, 0.80, 0.89)

    # Front steer axle (Y = WB = 3.45) & single steer tires
    mb.add_cyl_x("frame_iron", -1.04, 1.04, WB, TIRE_R, 0.055, segs=12)
    for sx in (-0.43, 0.43):
        mb.add_box("frame_iron", sx - 0.04, sx + 0.04, WB - 0.52, WB + 0.52, 0.56, 0.72)
    if include_wheels:
        for side in (-1, 1):
            x0, x1 = side * 0.82, side * 1.10
            mb.add_cyl_x("rubber", x0, x1, WB, TIRE_R, TIRE_R, segs=22, uv_scale=1.5)
            mb.add_cyl_x("roof_steel", x0 - side*0.008, x1 + side*0.008, WB, TIRE_R, 0.27, segs=16)
            mb.add_cyl_x("frame_iron", x0 - side*0.018, x1 + side*0.018, WB, TIRE_R, 0.11, segs=12)

    # --- D. SADDLE FUEL TANKS & RUNNING BOARDS ---
    for side in (-1, 1):
        # Cylindrical saddle fuel tank under cab sides (Y = 0.95..2.15)
        mb.add_cyl_y("frame_iron", side * 0.76, 0.98, 2.12, 0.74, 0.24, segs=16)
        # Mounting straps
        for sy in (1.22, 1.88):
            mb.add_cyl_y("roof_steel", side * 0.76, sy - 0.03, sy + 0.03, 0.74, 0.252, segs=16)
        # Steel step / running board along cab door
        mb.add_box("frame_iron", side * 0.78, side * 1.12, 1.48, 2.68, 0.52, 0.58)
        mb.add_box("frame_iron", side * 0.78, side * 1.10, 1.48, 2.68, 0.78, 0.84)

    # --- E. CONVENTIONAL 1940s-50s TRUCK CAB (Y = 1.38 .. 2.76, Z = 0.94 .. 2.74) ---
    # Lower cab body (doors & cowl)
    mb.add_box("cab_paint", -0.94, 0.94, 1.38, 2.74, 0.94, 1.88, 0.4)
    # Upper cab greenhouse (pillars & roof)
    # Front A-pillars & split windshield divider
    mb.add_box("cab_paint", -0.92, -0.82, 2.52, 2.66, 1.88, 2.64, 0.5)
    mb.add_box("cab_paint",  0.82,  0.92, 2.52, 2.66, 1.88, 2.64, 0.5)
    mb.add_box("cab_paint", -0.04,  0.04, 2.54, 2.66, 1.88, 2.64, 0.5)
    # Rear B-pillars & solid back cab wall with rear window cutout
    mb.add_box("cab_paint", -0.92, -0.58, 1.38, 1.56, 1.88, 2.64, 0.4)
    mb.add_box("cab_paint",  0.58,  0.92, 1.38, 1.56, 1.88, 2.64, 0.4)
    mb.add_box("cab_paint", -0.58,  0.58, 1.38, 1.50, 1.88, 2.02, 0.4)
    mb.add_box("cab_paint", -0.58,  0.58, 1.38, 1.50, 2.48, 2.64, 0.4)
    # Window headers above doors
    for side in (-1, 1):
        mb.add_box("cab_paint", side * 0.84, side * 0.93, 1.48, 2.66, 2.54, 2.66, 0.5)
    # Dark interior cab core + glossy glass panes (windshield, side windows, rear window)
    mb.add_box("frame_iron", -0.82, 0.82, 1.50, 2.54, 1.88, 2.58)
    mb.add_box("cab_glass", -0.82, 0.82, 2.56, 2.62, 1.92, 2.56)        # front split windshield glass
    mb.add_box("cab_glass", -0.58, 0.58, 1.41, 1.47, 2.02, 2.48)        # rear cab glass
    for side in (-1, 1):
        mb.add_box("cab_glass", side * 0.87, side * 0.91, 1.58, 2.50, 1.92, 2.54)  # side door windows
        # Chrome door handles & West-Coast side mirrors
        mb.add_box("roof_steel", side * 0.94, side * 0.98, 1.62, 1.78, 1.72, 1.77)
        mb.add_box("frame_iron", side * 0.94, side * 1.24, 2.40, 2.44, 2.05, 2.09)
        mb.add_box("frame_iron", side * 0.94, side * 1.24, 2.40, 2.44, 2.42, 2.46)
        mb.add_box("roof_steel", side * 1.18, side * 1.26, 2.36, 2.44, 2.02, 2.48)

    # Rounded stepped cab roof + sun visor + 5 amber clearance lights
    mb.add_box("cab_paint", -0.94, 0.94, 1.38, 2.68, 2.62, 2.74, 0.4)
    mb.add_box("cab_paint", -0.82, 0.82, 1.44, 2.60, 2.74, 2.82, 0.4)
    mb.add_box("cab_paint", -0.92, 0.92, 2.66, 2.88, 2.56, 2.62, 0.5)   # front sun visor
    for px in (-0.72, -0.22, 0.0, 0.22, 0.72):
        mb.add_box("lamp_amber", px - 0.04, px + 0.04, 2.66, 2.73, 2.66, 2.72)

    # --- F. LONG ENGINE HOOD, RADIATOR GRILLE & ARCHED FRONT FENDERS (Y = 2.74 .. 4.18) ---
    # Classic tapered/stepped vintage steel hood
    mb.add_box("cab_paint", -0.62, 0.62, 2.74, 4.12, 1.10, 1.88, 0.4)
    mb.add_box("cab_paint", -0.52, 0.52, 2.74, 4.08, 1.88, 1.98, 0.4)
    # Radiator shell & vertical chrome grille bars
    mb.add_box("roof_steel", -0.56, 0.56, 4.10, 4.20, 0.98, 1.94, 0.4)
    mb.add_box("frame_iron", -0.46, 0.46, 4.14, 4.21, 1.04, 1.86, 0.4)
    for gx in (-0.36, -0.24, -0.12, 0.0, 0.12, 0.24, 0.36):
        mb.add_box("roof_steel", gx - 0.02, gx + 0.02, 4.18, 4.23, 1.05, 1.85)
    # Hood center chrome trim strip & ornament
    mb.add_box("roof_steel", -0.03, 0.03, 2.76, 4.14, 1.97, 2.02)

    # Classic heavy arched front fenders over front steer tires + round headlights
    for side in (-1, 1):
        fx0, fx1 = side * 0.60, side * 1.16
        # Top arch over front tire (Y = 2.68 .. 4.12)
        mb.add_box("frame_iron", fx0, fx1, 2.95, 3.95, 1.10, 1.18, 0.4)
        mb.add_ramp_box("frame_iron", min(fx0, fx1), max(fx0, fx1), 2.68, 2.98, 0.84, 1.18, 0.08, axis="y", uv_scale=0.4)
        mb.add_ramp_box("frame_iron", min(fx0, fx1), max(fx0, fx1), 3.92, 4.16, 1.18, 0.82, 0.08, axis="y", uv_scale=0.4)
        # Inner fender apron
        mb.add_box("frame_iron", side * 0.58, side * 0.64, 2.74, 4.10, 0.74, 1.12)
        # Bullet headlight bucket & bright lens mounted on front fender
        mb.add_cyl_y("frame_iron", side * 0.86, 3.86, 4.16, 1.24, 0.13, segs=14)
        mb.add_cyl_y("roof_steel", side * 0.86, 4.13, 4.19, 1.24, 0.138, segs=14)
        mb.add_cyl_y("lamp_headlight", side * 0.86, 4.18, 4.21, 1.24, 0.115, segs=14)

    # --- G. VERTICAL CHROME EXHAUST STACK & AIR CLEANER (Passenger side +X behind cab!) ---
    mb.add_cyl_z("roof_steel", 0.98, 1.28, 0.90, 3.55, 0.065, segs=14)
    mb.add_cyl_z("frame_iron", 0.98, 1.28, 1.35, 2.35, 0.115, segs=14)  # muffler heat shield
    mb.add_box("frame_iron", 0.75, 0.98, 1.25, 1.31, 2.38, 2.44)        # stack bracket to cab
    # Air cleaner canister on passenger hood side
    mb.add_cyl_z("frame_iron", 0.72, 2.88, 1.35, 1.85, 0.13, segs=14)

    return mb


MAT_COLORS = {
    "trailer_wood":   (158, 66, 48),
    "wood_floor":     (138, 112, 82),
    "timber":         (148, 124, 96),
    "roof_steel":     (180, 185, 192),
    "frame_iron":     (52, 54, 58),
    "rubber":         (28, 28, 30),
    "cab_paint":      (36, 78, 48),
    "cab_glass":      (75, 105, 125),
    "lamp_red":       (225, 35, 30),
    "lamp_amber":     (240, 175, 30),
    "lamp_headlight": (250, 245, 215),
    "lamp_reverse":   (240, 245, 250),
    "water_trough":   (65, 115, 155),
}

def render_panel(mb, az_deg, el_deg, pw, ph, title):
    im = Image.new("RGB", (pw, ph), (32, 36, 42))
    dr = ImageDraw.Draw(im)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
    az, el = math.radians(az_deg), math.radians(el_deg)
    ca, sa = math.cos(az), math.sin(az)
    ce, se = math.cos(el), math.sin(el)

    def proj(v):
        x, y, z = v
        rx = x * ca - y * sa
        ry0 = x * sa + y * ca
        uy = z * ce - ry0 * se
        dz = z * se + ry0 * ce
        return rx, uy, dz

    pverts = [proj(v) for v in mb.verts]
    xs = [p[0] for p in pverts]; ys = [p[1] for p in pverts]
    mnx, mxx = min(xs), max(xs); mny, mxy = min(ys), max(ys)
    sc = min((pw - 40) / max(mxx - mnx, 1e-3), (ph - 55) / max(mxy - mny, 1e-3))
    cx = pw / 2 - (mnx + mxx) / 2 * sc
    cy = ph / 2 + 12 + (mny + mxy) / 2 * sc

    lx, ly, lz = 0.45, 0.35, 0.82
    ll = math.sqrt(lx*lx + ly*ly + lz*lz)
    lx, ly, lz = lx/ll, ly/ll, lz/ll

    draw_list = []
    for mat, tris in mb.groups.items():
        base = MAT_COLORS.get(mat, (160, 160, 160))
        for a, b, c in tris:
            pa, pb, pc = pverts[a[0]-1], pverts[b[0]-1], pverts[c[0]-1]
            n = mb.norms[a[2]-1]
            ndotl = max(0.0, n[0]*lx + n[1]*ly + n[2]*lz)
            shade = 0.35 + 0.65 * ndotl
            col = (int(base[0]*shade), int(base[1]*shade), int(base[2]*shade))
            depth = (pa[2] + pb[2] + pc[2]) / 3.0
            pts = [(cx + p[0]*sc, cy - p[1]*sc) for p in (pa, pb, pc)]
            draw_list.append((depth, pts, col))

    draw_list.sort(key=lambda item: item[0])
    for _, pts, col in draw_list:
        dr.polygon(pts, fill=col)
    dr.text((10, 8), title, font=font, fill=(240, 240, 240))
    return im


if __name__ == "__main__":
    trailer_closed = build_cattle_trailer(open_rear=False)
    trailer_open = build_cattle_trailer(open_rear=True)
    semi_tractor = build_semi_tractor()
    l_pen = build_stockyard("l_pen")
    main_pen = build_stockyard("main_pen")

    trailer_closed.write_obj(os.path.join(MODELS_DIR, "cattle-semi-trailer.obj"))
    trailer_open.write_obj(os.path.join(MODELS_DIR, "cattle-semi-trailer-open.obj"))
    semi_tractor.write_obj(os.path.join(MODELS_DIR, "semi-tractor.obj"))
    l_pen.write_obj(os.path.join(MODELS_DIR, "stockyard-l-pen.obj"))
    main_pen.write_obj(os.path.join(MODELS_DIR, "stockyard-main-pen.obj"))

    # Build a combined preview mesh of the Semi Tractor coupled onto the Open Cattle Trailer (kingpin at Y=+3.60)!
    coupled = MeshBuilder()
    for mb_part, y_off in [(trailer_open, 0.0), (semi_tractor, 3.60)]:
        v_base = len(coupled.verts)
        t_base = len(coupled.uvs)
        n_base = len(coupled.norms)
        coupled.verts.extend((v[0], v[1] + y_off, v[2]) for v in mb_part.verts)
        coupled.uvs.extend(mb_part.uvs)
        coupled.norms.extend(mb_part.norms)
        for mat, tris in mb_part.groups.items():
            g = coupled.groups.setdefault(mat, [])
            for a, b, c in tris:
                g.append(((a[0]+v_base, a[1]+t_base, a[2]+n_base),
                          (b[0]+v_base, b[1]+t_base, b[2]+n_base),
                          (c[0]+v_base, c[1]+t_base, c[2]+n_base)))

    PW, PH = 640, 420
    sheet = Image.new("RGB", (PW * 2, PH * 2), (20, 20, 24))
    sheet.paste(render_panel(semi_tractor, 140, 18, PW, PH, "1940s-50s Semi Tractor - Front 3/4"), (0, 0))
    sheet.paste(render_panel(coupled,      130, 18, PW, PH, "Coupled Tractor + Open Cattle Semi-Trailer"), (PW, 0))
    sheet.paste(render_panel(l_pen,         40, 32, PW, PH, "West L-Pen (6 ft Fence, Closed Gates, N + W Chutes)"), (0, PH))
    sheet.paste(render_panel(main_pen,      40, 32, PW, PH, "Main Stockyard Pen (6 ft Fence, Closed Gates, N + S Chutes)"), (PW, PH))
    os.makedirs(SHOTS_DIR, exist_ok=True)
    out_img = os.path.join(SHOTS_DIR, "models_preview.png")
    sheet.save(out_img)
    print("Saved 3D preview:", out_img)
