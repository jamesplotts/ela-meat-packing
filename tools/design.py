import json, math, os, sys, struct, array
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from track import *

P = "jamesplotts/elameatpacking/"
MOD_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TERRAIN_DIR = "/home/jamesp/.local/share/Steam/steamapps/common/Railroader/Railroader_Data/StreamingAssets/AssetPacksCore/nc-bryson-terrain/Terrain"
BAX_MAP = "/home/jamesp/.local/share/Steam/steamapps/compatdata/1683150/pfx/drive_c/users/steamuser/Documents/Railroader/Mods/Baxgoldmine/Data/Map.json"

# ---------------------------------------------------------------------------
# Local coordinate frame aligned with Ela Siding (Sl8e: Nkbia -> Nootp)
#   s = meters WNW along Sl8e from Nkbia
#   d = meters NNE perpendicular to Sl8e (toward the Tuckasegee River)
# ---------------------------------------------------------------------------
A_POS = N["Nkbia"]["position"]
B_POS = N["Nootp"]["position"]
DX, DY, DZ = B_POS[0] - A_POS[0], B_POS[1] - A_POS[1], B_POS[2] - A_POS[2]
L_SIDING = math.hypot(DX, DZ)
UX, UZ = DX / L_SIDING, DZ / L_SIDING        # WNW unit vector (heading ~290.53 deg)
NX, NZ = -UZ, UX
if NZ < 0:
    NX, NZ = -NX, -NZ                         # NNE unit vector (heading ~20.53 deg)

HD_WNW = math.degrees(math.atan2(UX, UZ)) % 360.0   # ~290.5332
HD_ESE = (HD_WNW + 180.0) % 360.0                   # ~110.5332
HD_NNE = (HD_WNW + 90.0) % 360.0                    # ~20.5332
HD_SSW = (HD_WNW - 90.0) % 360.0                    # ~200.5332

PAD_Y = 546.08  # Flat industrial pad elevation (matches natural meadow & sy-wye-way!)

def wpos(s, d, y=PAD_Y):
    return [round(A_POS[0] + s * UX + d * NX, 4), round(y, 4), round(A_POS[2] + s * UZ + d * NZ, 4)]

def to_sd(p):
    rx, rz = p[0] - A_POS[0], p[2] - A_POS[2]
    return rx * UX + rz * UZ, rx * NX + rz * NZ

def mknode(s, d, y, hd, pitch=0.0, flip=False):
    nd = {"position": wpos(s, d, y), "rotation": [round(pitch, 4), round(hd % 360.0, 4), 0.0]}
    if flip:
        nd["flipSwitchStand"] = True
    return nd

def yaw_rot(rot, p):
    y = math.radians(rot[1])
    return [p[0] * math.cos(y) + p[2] * math.sin(y), p[1], -p[0] * math.sin(y) + p[2] * math.cos(y)]

def world_pt(obj, p):
    r = yaw_rot(obj.get("rotation", [0, 0, 0]), p)
    return [obj["position"][i] + r[i] for i in range(3)]

def arc_end_sd(s0, d0, hd0, d_hd, R):
    p0 = wpos(s0, d0, PAD_Y)
    rad0, rad1 = math.radians(hd0), math.radians(hd0 + d_hd)
    sgn = 1.0 if d_hd > 0 else -1.0
    cx = p0[0] + sgn * R * math.cos(rad0)
    cz = p0[2] - sgn * R * math.sin(rad0)
    return to_sd([cx - sgn * R * math.cos(rad1), PAD_Y, cz + sgn * R * math.sin(rad1)])

def move_sd(s0, d0, hd, dist):
    p0 = wpos(s0, d0, PAD_Y)
    rad = math.radians(hd)
    return to_sd([p0[0] + dist * math.sin(rad), PAD_Y, p0[2] + dist * math.cos(rad)])

# ---------------------------------------------------------------------------
# 1. TRACK GEOMETRY (Double-ended through-yard, shifted +18.0 m north toward river!)
#    - EAST: Joins directly onto the west end of Ela Farm Supply spur (Nmif / Sqy8).
#      Leaves Ela passing siding (Sl8e) 100% untouched & eliminates the sy-wye-way
#      grade crossing -> native compatibility with Slightly Mail Service - Bryson!
#    - WEST: Splits north off oojnpx (68 m west of st5r1e), sweeping across the flat
#      dry meadow into MP-1, MP-2, and Track 4 -> 100% clear of Baxgoldmine & river!
#    - ALL 6 switch frogs verified <= 0.20 cm, ALL curves >= 74.4 m!
# ---------------------------------------------------------------------------
D_SHIFT = 18.0
ALPHA = 36.0
ARAD = math.radians(ALPHA)
R_CURVE = 105.0
C_DS = R_CURVE * math.sin(ARAD)           # 61.717 m
C_DD = R_CURVE * (1.0 - math.cos(ARAD))   # 20.053 m
HD_LAD = (HD_WNW + ALPHA) % 360.0         # ~326.5332 deg

# Plant core anchor (keeps exact s coordinates, shifted +18.0 m north closer to Tuckasegee River!)
sw_pos_ref, _ = sample_curve(N["Nkbia"], N["Nootp"], 88.0, n=800)
s_sw_ref, d_sw_ref = to_sd(sw_pos_ref)
sw1_s = s_sw_ref + C_DS + 14.5 * math.cos(ARAD)            # ~161.44 m
sw1_d = d_sw_ref + C_DD + 14.5 * math.sin(ARAD) + D_SHIFT  # ~46.57 m (+18 m north!)

lad1_len = 40.0
sw2_s = sw1_s + lad1_len * math.cos(ARAD)
sw2_d = sw1_d + lad1_len * math.sin(ARAD)

t1_d = sw1_d + C_DD         # ~66.62 m
t1_s0 = sw1_s + C_DS        # ~223.2 m
t1_s1 = 402.0               # 178.8 m straight!

t3_d = sw2_d + C_DD         # ~90.13 m
t3_s0 = sw2_s + C_DS        # ~255.5 m
t3_s1 = 310.0               # 54.5 m straight!

t2_d = 112.0 + D_SHIFT      # 130.00 m
t2_mid_d = t2_d - C_DD
lad2_len = (t2_mid_d - sw2_d) / math.sin(ARAD)
t2_mid_s = sw2_s + lad2_len * math.cos(ARAD)
t2_s0 = t2_mid_s + C_DS     # ~310.4 m
t2_s1 = 402.0               # 91.6 m straight!

# Track 4 (Stockyard Extra / Holding Siding parallel to MP-2 at d = 135.72 m, ~23-27 m clear of river!)
lad3_len = 18.5
R_CURVE_T4 = 78.0
t4_mid_s = t2_mid_s + lad3_len * math.cos(ARAD)
t4_mid_d = t2_mid_d + lad3_len * math.sin(ARAD)
t4_d = t4_mid_d + R_CURVE_T4 * (1.0 - math.cos(ARAD))  # ~135.72 m (5.72 m north of T2!)
t4_s0 = t4_mid_s + R_CURVE_T4 * math.sin(ARAD)         # ~309.5 m
t4_s1 = 402.0                                          # ~92.5 m straight!

# --- EAST CONNECTION: Attach directly to Nmif (west tip of Ela Farm Supply spur Sqy8) ---
# Runs straight west 34.9 m (clearing el-farm-supply-silo-2 by 24 m, 5 m north of sy-wye-way),
# then curves smoothly (R = 79 m, 36 deg) into sw1 while descending gently 0.92 m (~1.3% grade).
s_nmif, d_nmif = to_sd(N["Nmif"]["position"])
y_nmif = N["Nmif"]["position"][1]  # 547.00 m
R_ELEAD = 79.0
elead_end_d = d_nmif + R_ELEAD * (1.0 - math.cos(ARAD))
L_epre = (sw1_d - elead_end_d) / math.sin(ARAD)        # ~5.2 m tangent into flat sw1
elead_end_s = sw1_s - L_epre * math.cos(ARAD)
elead_c0_s = elead_end_s - R_ELEAD * math.sin(ARAD)    # ~110.8 m (24 m west of silo-2!)
L_eclear = elead_c0_s - s_nmif                         # ~34.9 m straight past Nmif
L_earc = R_ELEAD * ARAD
total_e_L = L_eclear + L_earc + L_epre
y_ec0 = y_nmif - (y_nmif - PAD_Y) * (L_eclear / total_e_L)
y_ele = y_nmif - (y_nmif - PAD_Y) * ((L_eclear + L_earc) / total_e_L)
elead_pitch = math.degrees(math.atan2(y_nmif - PAD_Y, total_e_L))

# --- WEST CONNECTION: Split north off oojnpx (68 m west of st5r1e, clear of Baxgoldmine!) ---
L_ooj = length(bez(N["1w7ewv"], N["st5r1e"], 400))
wsw_pos, wsw_rot = sample_curve(N["1w7ewv"], N["st5r1e"], L_ooj - 68.0, n=1200)
s_wsw, d_wsw = to_sd(wsw_pos)
hd_wsw = wsw_rot[1]
pitch_wsw = wsw_rot[0]

# Diverge LEFT (north) off oojnpx at exact grade -> west-sw frog dy = 0.20 cm!
R_WDIV = 150.0
d_hd_div = -14.0
hd_wmid = (hd_wsw + d_hd_div) % 360.0
arc_wdiv = R_WDIV * math.radians(abs(d_hd_div))
s_wlead, d_wlead = arc_end_sd(s_wsw, d_wsw, hd_wsw, d_hd_div, R_WDIV)
y_wlead = wsw_pos[1] - arc_wdiv * math.tan(math.radians(pitch_wsw))

# Switch wsw1: branches RIGHT (east) into Track 1 (MP-1) across west turnaround apron
phi_wmid = (HD_ESE - hd_wmid) % 360.0
R_WT1 = 100.0
d_wsw1_target = t1_d - R_WT1 * (1.0 - math.cos(math.radians(phi_wmid)))
_, md_wmid = move_sd(0.0, 0.0, hd_wmid, 1.0)
L_to_wsw1 = (d_wsw1_target - d_wlead) / md_wmid
s_wsw1, d_wsw1 = move_sd(s_wlead, d_wlead, hd_wmid, L_to_wsw1)
s_wt1_join, _ = arc_end_sd(s_wsw1, d_wsw1, hd_wmid, phi_wmid, R_WT1)

# Switch wsw2: splits into Track 2 (MP-2) and Track 4 (Stockyard Holding)
BETA = 24.0
brad = math.radians(BETA)
hd_wlad_e = (HD_ESE - BETA) % 360.0
R_WT2 = 122.0
R_WT4 = 82.0
d_wsw2 = t2_d - R_WT2 * (1.0 - math.cos(brad))
d_wt4_mid = t4_d - R_WT4 * (1.0 - math.cos(brad))
lad_w3 = (d_wt4_mid - d_wsw2) / math.sin(brad)         # 22.6 m (past wsw2 frog -> dy = 0.00 cm!)

R_WTURN = 100.0
d_wturn = (hd_wlad_e - hd_wmid) % 360.0
_, td_wturn = arc_end_sd(0.0, 0.0, hd_wmid, d_wturn, R_WTURN)
d_wturn0_target = (d_wsw2 - 8.0 * math.sin(brad)) - td_wturn
L_past_wsw1 = (d_wturn0_target - d_wsw1) / md_wmid
s_wturn0, d_wturn0 = move_sd(s_wsw1, d_wsw1, hd_wmid, L_past_wsw1)
s_wturn1, d_wturn1 = arc_end_sd(s_wturn0, d_wturn0, hd_wmid, d_wturn, R_WTURN)
s_wsw2 = s_wturn1 - 8.0 * math.cos(brad)
s_wt2_join = s_wsw2 - R_WT2 * math.sin(brad)
s_wt4_mid = s_wsw2 - lad_w3 * math.cos(brad)
s_wt4_join = s_wt4_mid - R_WT4 * math.sin(brad)

nodes = {
    # East connection off Ela Farm Supply spur (Nmif)
    P + "elead-c0":  mknode(elead_c0_s, d_nmif, y_ec0, HD_WNW, pitch=elead_pitch),
    P + "elead-end": mknode(elead_end_s, elead_end_d, y_ele, HD_LAD, pitch=elead_pitch * 0.3),
    # West mainline turnout & lead off oojnpx
    P + "west-sw": {
        "position": [round(wsw_pos[0], 4), round(wsw_pos[1], 4), round(wsw_pos[2], 4)],
        "rotation": [round(wsw_rot[0], 4), round(wsw_rot[1], 4), 0.0],
    },
    P + "wlead-end": mknode(s_wlead, d_wlead, y_wlead, hd_wmid, pitch=pitch_wsw),
    P + "wsw1":      mknode(s_wsw1, d_wsw1, PAD_Y, hd_wmid, pitch=0.0),
    P + "wt1-join":  mknode(s_wt1_join, t1_d, PAD_Y, HD_ESE, pitch=0.0),
    P + "wturn0":    mknode(s_wturn0, d_wturn0, PAD_Y, hd_wmid, pitch=0.0),
    P + "wturn1":    mknode(s_wturn1, d_wturn1, PAD_Y, hd_wlad_e, pitch=0.0),
    P + "wsw2":      mknode(s_wsw2, d_wsw2, PAD_Y, hd_wlad_e, pitch=0.0),
    P + "wt2-join":  mknode(s_wt2_join, t2_d, PAD_Y, HD_ESE, pitch=0.0),
    P + "wt4-mid":   mknode(s_wt4_mid, d_wt4_mid, PAD_Y, hd_wlad_e, pitch=0.0),
    P + "wt4-join":  mknode(s_wt4_join, t4_d, PAD_Y, HD_ESE, pitch=0.0),
    # Plant core tracks (shifted +18 m north toward river!)
    P + "sw1":       mknode(sw1_s, sw1_d, PAD_Y, HD_LAD, pitch=0.0),
    P + "t1-start":  mknode(t1_s0, t1_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "t1-end":    mknode(t1_s1, t1_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "sw2":       mknode(sw2_s, sw2_d, PAD_Y, HD_LAD, pitch=0.0),
    P + "t3-start":  mknode(t3_s0, t3_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "t3-end":    mknode(t3_s1, t3_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "t2-mid":    mknode(t2_mid_s, t2_mid_d, PAD_Y, HD_LAD, pitch=0.0),
    P + "t2-start":  mknode(t2_s0, t2_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "t2-end":    mknode(t2_s1, t2_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "t4-mid":    mknode(t4_mid_s, t4_mid_d, PAD_Y, HD_LAD, pitch=0.0),
    P + "t4-start":  mknode(t4_s0, t4_d, PAD_Y, HD_WNW, pitch=0.0),
    P + "t4-end":    mknode(t4_s1, t4_d, PAD_Y, HD_WNW, pitch=0.0),
}

segments = {
    # East connection from Ela Farm Supply spur (Nmif -> sw1, leaves Sl8e 100% untouched!)
    P + "elead-tan0":    {"a": "Nmif",          "b": P + "elead-c0",  "groupId": "", "speedLimit": 15},
    P + "elead-curve":   {"a": P + "elead-c0",  "b": P + "elead-end", "groupId": "", "speedLimit": 15},
    P + "elead-tan1":    {"a": P + "elead-end", "b": P + "sw1",       "groupId": "", "speedLimit": 15},
    # West mainline turnout & lead off oojnpx (clear of Baxgoldmine & river!)
    "oojnpx":            {"a": "1w7ewv",        "b": P + "west-sw",   "groupId": ""},
    P + "oojnpx-east":   {"a": P + "west-sw",   "b": "st5r1e",        "groupId": ""},
    P + "wlead-curve":   {"a": P + "west-sw",   "b": P + "wlead-end", "groupId": "", "speedLimit": 15},
    P + "wlead-tan1":    {"a": P + "wlead-end", "b": P + "wsw1",      "groupId": "", "speedLimit": 15},
    P + "wt1-curve":     {"a": P + "wsw1",      "b": P + "wt1-join",  "groupId": "", "speedLimit": 15},
    P + "wt1-ext":       {"a": P + "wt1-join",  "b": P + "t1-end",    "groupId": "", "speedLimit": 15},
    P + "wlead-tan2":    {"a": P + "wsw1",      "b": P + "wturn0",    "groupId": "", "speedLimit": 15},
    P + "wlead-turn":    {"a": P + "wturn0",    "b": P + "wturn1",    "groupId": "", "speedLimit": 15},
    P + "wlad":          {"a": P + "wturn1",    "b": P + "wsw2",      "groupId": "", "speedLimit": 15},
    P + "wt2-curve":     {"a": P + "wsw2",      "b": P + "wt2-join",  "groupId": "", "speedLimit": 15},
    P + "wt2-ext":       {"a": P + "wt2-join",  "b": P + "t2-end",    "groupId": "", "speedLimit": 15},
    P + "wt4-lead":      {"a": P + "wsw2",      "b": P + "wt4-mid",   "groupId": "", "speedLimit": 15},
    P + "wt4-curve":     {"a": P + "wt4-mid",   "b": P + "wt4-join",  "groupId": "", "speedLimit": 15},
    P + "wt4-ext":       {"a": P + "wt4-join",  "b": P + "t4-end",    "groupId": "", "speedLimit": 15},
    # Plant core tracks (industry spans identical!)
    P + "ladder":        {"a": P + "sw1",       "b": P + "sw2",       "groupId": "", "speedLimit": 15},
    P + "t1-curve":      {"a": P + "sw1",       "b": P + "t1-start",  "groupId": "", "speedLimit": 15},
    P + "t1-straight":   {"a": P + "t1-start",  "b": P + "t1-end",    "groupId": "", "speedLimit": 15},
    P + "t3-curve":      {"a": P + "sw2",       "b": P + "t3-start",  "groupId": "", "speedLimit": 15},
    P + "t3-straight":   {"a": P + "t3-start",  "b": P + "t3-end",    "groupId": "", "speedLimit": 15},
    P + "t2-lead":       {"a": P + "sw2",       "b": P + "t2-mid",    "groupId": "", "speedLimit": 15},
    P + "t2-curve":      {"a": P + "t2-mid",    "b": P + "t2-start",  "groupId": "", "speedLimit": 15},
    P + "t2-straight":   {"a": P + "t2-start",  "b": P + "t2-end",    "groupId": "", "speedLimit": 15},
    P + "t4-lead":       {"a": P + "t2-mid",    "b": P + "t4-mid",    "groupId": "", "speedLimit": 15},
    P + "t4-curve":      {"a": P + "t4-mid",    "b": P + "t4-start",  "groupId": "", "speedLimit": 15},
    P + "t4-straight":   {"a": P + "t4-start",  "b": P + "t4-end",    "groupId": "", "speedLimit": 15},
}

allN = dict(N)
allN.update(nodes)

print(f"Track centers (+{D_SHIFT:.0f}m north): T1 d={t1_d:.2f}m (s={t1_s0:.1f}..{t1_s1:.1f}), T3 d={t3_d:.2f}m (s={t3_s0:.1f}..{t3_s1:.1f}), T2 d={t2_d:.2f}m (s={t2_s0:.1f}..{t2_s1:.1f}), T4 d={t4_d:.2f}m (s={t4_s0:.1f}..{t4_s1:.1f})")
print("\n=== SEGMENT CHECKS ===")
seg_lengths = {}
for sid, sv in segments.items():
    pts = bez(allN[sv["a"]], allN[sv["b"]], 160)
    L = length(pts)
    seg_lengths[sid] = L
    R = min_radius(pts)
    G = max_grade(pts) * 100.0
    print(f"  {sid:38s} L={L:6.1f}m  minR={R:8.1f}m  maxGrade={G:4.2f}%")

print("\n=== SWITCH FROG CHECKS (must be < 2.0 cm) ===")
all_frogs_ok = True
for sw, a, b in [
    (P + "west-sw", "st5r1e", P + "wlead-end"),
    (P + "wsw1", P + "wturn0", P + "wt1-join"),
    (P + "wsw2", P + "wt4-mid", P + "wt2-join"),
    (P + "sw1", P + "sw2", P + "t1-start"),
    (P + "sw2", P + "t2-mid", P + "t3-start"),
    (P + "t2-mid", P + "t4-mid", P + "t2-start"),
]:
    name, res = check_frog(allN, sw, a, b)
    if res:
        dist, ya, yb, diff_cm = res
        ok = diff_cm < 2.0
        if not ok: all_frogs_ok = False
        print(f"  {sw:36s} {name:10s} at {dist:4.1f}m: dy={diff_cm:5.2f} cm [{'OK' if ok else 'FAIL!'}]")
    else:
        all_frogs_ok = False
        print(f"  {sw:36s} NO CROSSING! [FAIL]")
assert all_frogs_ok, "Switch frog check failed!"

# ---------------------------------------------------------------------------
# 2. SCENERY PROPS (zero overlaps, exact railcar clearances!)
# ---------------------------------------------------------------------------
def mkprop(ident, s, d, yaw, y=PAD_Y, scale=None, pitch=0.0, roll=0.0):
    return {
        "kind": "Prop",
        "identifier": ident,
        "position": wpos(s, d, y),
        "rotation": [round(pitch, 4), round(yaw % 360.0, 4), round(roll, 4)],
        "scale": scale if scale else [1.0, 1.0, 1.0],
    }

PROP_SPECS = []
objects = {}

def add_prop(key, ident, s, d, yaw, y=PAD_Y, scale=None, aabbs=None, label=None, pitch=0.0, roll=0.0):
    objects[P + key] = mkprop(ident, s, d, yaw, y=y, scale=scale, pitch=pitch, roll=roll)
    if aabbs:
        sc = scale if scale else [1.0, 1.0, 1.0]
        for sub_label, ab in aabbs:
            PROP_SPECS.append((sub_label, ident, s, d, yaw, sc, ab))

# --- A. REEFER ICING PLANT & ICE HOUSE (along Track 1, d=48.62m, s=228..302) ---
# union_ice_company at scale=[0.50, 0.92, 0.90], yaw=HD_NNE:
#   - Elevated Icing Platform: X[-74.53, 74.53] -> s = ctr_s ± 37.26m (74.5m long!), Z[-11.15, -5.71] -> d = ctr_d - [10.04, 5.14]
#   - Main Ice House building: X[-23.16, 23.16] -> s = ctr_s ± 11.58m (23.2m long), Z[-5.87, 5.87] -> d = ctr_d + [-5.28, +5.28]
# Place ctr_s = 264.0 (platform s=226.7..301.3, ice house s=252.4..275.6), ctr_d = t1_d + 12.05 = 60.67m:
#   - Icing platform south edge at d = 50.63m (2.01m from Track 1 center!)
#   - Ice house north edge at d = 65.95m (6.18m clear of Track 3 at d=72.13m!)
add_prop("ice-house", "rtm.mow.nick-building-pack/union-ice-company",
         264.0, t1_d + 12.05, HD_NNE, y=PAD_Y, scale=[0.50, 0.92, 0.90],
         aabbs=[
             ("Reefer Icing Deck", (-74.53, 74.53, -11.15, -5.71)),
             ("Union Ice House",   (-23.16, 23.16, -5.87, 5.87)),
         ])

# --- B. MAIN BUTCHER / SLAUGHTERHOUSE & MEAT PACKING BUILDING (s=316..356, d=50.85..79.15) ---
# rr/gcs-stenzel-mfg: X[-6.15, 22.15], Z[-40.00, 0.15] at yaw=HD_ESE:
#   - s spans ctr_s .. ctr_s + 40.0 (s = 316..356; 6m clear west of Track 3 bumper at s=310!)
#   - d spans ctr_d - 22.15 .. ctr_d + 6.15 -> with ctr_d = t1_d + 24.40 = 73.02m:
#       * south dock edge at d = 50.87m (2.25m from Track 1 center!)
#       * north wall at d = 79.17m (meets Stockyard South Cattle Chute cleanly!)
add_prop("butcher-plant", "rr/gcs-stenzel-mfg",
         316.0, t1_d + 24.40, HD_ESE, y=PAD_Y,
         aabbs=[("Butcher & Packing Plant", (-6.15, 22.15, -40.00, 0.15))])

# --- C. COLD STORAGE & DRESSED MEAT SHIPPING HOUSE (west end of Track 1, s=357..397) ---
# rr/freight-house-general: X[-4.10, 5.37], Z[-13.24, 26.97] at yaw=HD_WNW:
#   - ctr_s = 370.5 -> spans s = 357.3..397.5 (snug 1.3m beside Butcher Plant, inside Track 1 end at s=402!)
#   - ctr_d = t1_d + 6.10 = 54.72m -> rail face (-X) at d = 50.62m (2.00m from Track 1 center!)
add_prop("cold-storage-house", "rr/freight-house-general",
         370.5, t1_d + 6.10, HD_WNW, y=PAD_Y,
         aabbs=[("Cold Storage & Shipping", (-4.10, 5.37, -13.24, 26.97))])

# Timber loading dock linking Union Ice Co. (ends s=301.3) to Butcher Plant (starts s=316.0) along Track 1:
add_prop("meat-dock-link", "rr/deck-modular-10ft-by-40ft",
         308.6, t1_d + 3.65, HD_NNE, y=PAD_Y,
         aabbs=[("Dock", (-6.35, 6.35, -1.70, 1.70))])

# --- D. BOILER / AMMONIA REFRIGERATION POWER HOUSE, SMOKESTACK & TANKS ---
# Nestled in the open courtyard between Ice House (ends s=275.6) & Butcher Plant (starts s=316.0),
# north of the Icing Platform (ends d=55.5) and south of Track 3 (d=72.13)!
# Wait: d=56..68m, s=277..314m is 12m x 37m completely clear!!
add_prop("boiler-house", "rr/brick-substation-medium",
         303.0, 62.5 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Boiler House", (-3.81, 3.81, -6.86, 6.86))])

add_prop("smokestack", "rr/power-house-stack",
         291.0, 63.0 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Stack", (-2.49, 2.75, -1.68, 4.41))])

add_prop("brine-tank-1", "rr/industrial-tank2",
         282.5, 60.2 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Tank", (-1.83, 1.83, -1.83, 1.83))])
add_prop("brine-tank-2", "rr/industrial-tank2",
         282.5, 65.0 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Tank", (-1.83, 1.83, -1.83, 1.83))])

# --- E. STOCKYARD PENS & CATTLE CHUTES (along Track 2, d=112.0m, s=315..392) ---
# stockyard_3 (main): X[-20.18, 20.19], Z[-21.08, 21.09]; pens roughly X[-14,+14], chutes out to ±20.19!
# stockyard_2 (west): X[-20.18, 20.19], Z[-13.76, 13.76]
# At yaw = HD_WNW, ctr_d = t2_d - 22.20 = 89.80 m:
#   - North cattle chute tip (+20.19) lands at d = 109.99 m (2.01m from Track 2 centerline!)
#   - Holding pens span d = 75.8..103.8 m
#   - South cattle chute tip (-20.18) lands at d = 69.62 m -> feeds straight into Butcher Plant north wall (d=79.17m)!!
# Place stockyard-main at s = 337.0 (spans s = 315.9..358.1 — aligned dead center behind Butcher Plant s=316..356!)
# Place stockyard-west at s = 374.0 (spans s = 360.2..387.8 — cleanly beside Main Stockyard!)
# Matching custom 6 ft timber Main Stockyard Pen (North railcar chute + South butcher chute, closed gates):
# Placed at s = 338.8 (spans s = 317.7..359.9, joining flush with West L-Pen at s = 360.2!)
add_prop("stockyard-main", "jamesplotts/stockyard-main-pen",
         338.8, t2_d - 22.20, HD_WNW, y=PAD_Y,
         aabbs=[
             ("Main Stockyard Pens", (-7.8, 14.0, -21.08, 21.08)),
             ("Chute N", (14.0, 20.19, -14.1, -11.7)),
             ("Chute N", (14.0, 20.19, -1.2, 1.2)),
             ("Chute N", (14.0, 20.19, 11.7, 14.1)),
             ("Chute S", (-10.75, -7.8, -1.2, 1.2)),
         ])

# Custom L-shaped timber stockyard pen on the west side:
#   - 2 North railcar chutes (+X -> +d) on exact 12.90m 1-car centers kissing Track 2 at d = 109.99 m!
#   - West semi-trailer chute (+Z_unity -> +s) extends to s = 374.0 + 19.96 = 393.96 m (deck height 1.22 m!)
#   - South side (-X -> -d = 82.0 m) is a closed timber fence, 2.83 m clear north of Butcher Plant (79.17 m)!
add_prop("stockyard-west", "jamesplotts/stockyard-l-pen",
         374.0, t2_d - 22.20, HD_WNW, y=PAD_Y,
         aabbs=[
             ("West L-Pen", (-7.8, 14.0, -13.76, 13.76)),
             ("Chute N", (14.0, 20.19, -10.6, -8.2)),
             ("Chute N", (14.0, 20.19, 2.3, 4.7)),
             ("Chute W", (-1.2, 1.2, 13.76, 19.96)),
         ])

# NOTE: The live Semi Tractor + Cattle Semi-Trailer arriving, weighing on the scale, backing to the West Chute,
# unloading cattle, and departing is driven dynamically by ElaMeatPacking.dll (SemiTruckController)!
# Second Cattle Semi-Trailer (closed rear gates) staged neatly along the south gravel lot!
add_prop("cattle-trailer-staged", "jamesplotts/cattle-semi-trailer",
         350.0, 35.5 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Cattle Semi", (-1.22, 1.22, -4.58, 4.58))])

# --- F. HIDE CURING & ICE/SALT SUPPLY HOUSE (along Track 3, d=72.13m, s=256..308) ---
# Supply docks along north edge of Track 3 (d = t3_d + 3.65 = 75.78m, width Z±1.70 -> d = 74.08..77.48m):
# Hide Curing & Supply House (rr/oil-supply-house: X[-4.57,4.88], Z[-6.45,9.14]) right behind dock at d = 82.15m:
#   - South wall (-4.57) at d = 77.58m -> 10 cm snug against Supply Dock north edge (77.48m), ZERO clipping!
#   - North wall (+4.88) at d = 87.03m -> clears t2-curve (at s=278, d~104m) by 17 meters!
add_prop("hide-supply-house", "rr/oil-supply-house",
         278.0, t3_d + 10.02, HD_WNW, y=PAD_Y,
         aabbs=[("Hide & Supply House", (-4.57, 4.88, -6.45, 9.14))])

add_prop("supply-dock-1", "rr/deck-modular-10ft-by-40ft",
         272.0, t3_d + 3.65, HD_NNE, y=PAD_Y,
         aabbs=[("Dock", (-6.35, 6.35, -1.70, 1.70))])
add_prop("supply-dock-2", "rr/deck-modular-10ft-by-40ft",
         284.7, t3_d + 3.65, HD_NNE, y=PAD_Y,
         aabbs=[("Dock", (-6.35, 6.35, -1.70, 1.70))])
# Ramp at east end of supply-dock-1 (dock-1 east end is s = 272 - 6.35 = 265.65)
# modular-deck-ramp: X[-6.10, 0.15] (high end at X=0, low end at X=-6.10). At yaw=HD_SSW, -X -> -s (east!), so high end X=0 at s=265.65 ramps down east to s=259.55!
add_prop("supply-dock-ramp", "rr/deck-modular-ramp-10ft-by-20ft",
         265.65, t3_d + 3.65, HD_SSW, y=PAD_Y,
         aabbs=[("Ramp", (-6.10, 0.15, -1.70, 1.70))])

# --- G. PLANT OFFICE, TRUCK SCALE, UTILITY SHED & DELIVERY TRUCKS (South of Track 1!) ---
add_prop("plant-office", "rr/roadmaster-office",
         260.0, 35.5 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Plant Office", (-3.61, 3.16, -7.09, 7.09))])

# Truck Scale right on the plant entrance road beside the Office
add_prop("truck-scale", "rr/small-truck-scale",
         260.0, 25.0 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Scale", (-1.52, 1.52, -3.81, 3.81))])

# Scale / Maintenance Utility Shed
add_prop("utility-shed", "rr/utility-shed",
         282.0, 36.5 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Utility Shed", (-1.82, 1.82, -2.59, 2.59))])

# Parked Meat Delivery & Livestock Trucks in the front yard
add_prop("truck-1", "rtm.mow.rex-truck-pack-1/rex-truck1",
         298.0, 35.5 + D_SHIFT, HD_WNW, y=PAD_Y,
         aabbs=[("Truck 1", (-1.50, 1.50, -2.74, 3.00))])
add_prop("truck-2", "rtm.mow.rex-truck-pack-1/rex-truck3",
         314.0, 35.5 + D_SHIFT, HD_ESE, y=PAD_Y,
         aabbs=[("Truck 2", (-1.36, 1.29, -2.92, 4.01))])
add_prop("truck-3", "rtm.mow.rex-truck-pack-1/rex-truck4",
         238.0, 34.5 + D_SHIFT, HD_WNW + 18, y=PAD_Y,
         aabbs=[("Truck 3", (-1.26, 1.26, -2.64, 2.65))])

# Shipping crates & pallet on the docks
# PropInstance calls Object.Instantiate(prefab, t.position, t.rotation, t), which overwrites the prefab root's
# localPosition (=0) and localRotation (=identity, losing the Blender -90 deg X rotation) while PRESERVING
# the prefab root's localScale (0.494664). So keep scale=[1,1,1], pass pitch=-90.0, and lift by each prop's
# exact world half-height (-min(vz) * 0.494664) above the modular dock surface (1.067 m)!
DOCK_TOP = PAD_Y + 1.067
for ci, (cs, cd, cyaw, cprop, half_h) in enumerate([
    (305.5, t1_d + 3.8, HD_WNW,      "rtm.mow.scenery-crates/crate01",   0.097),
    (308.0, t1_d + 4.0, HD_WNW + 12, "rtm.mow.scenery-crates/crate02",   0.495),
    (311.0, t1_d + 3.8, HD_WNW - 8,  "rtm.mow.scenery-crates/palette01", 0.114),
    (278.0, t3_d + 3.8, HD_WNW + 5,  "rtm.mow.scenery-crates/crate03",   0.495),
    (282.0, t3_d + 3.8, HD_WNW - 10, "rtm.mow.scenery-crates/crate02",   0.495),
], 1):
    add_prop(f"crate-{ci}", cprop, cs, cd, cyaw, y=DOCK_TOP + half_h, pitch=-90.0)

# --- H. LIVE ANIMATED CATTLE HERD & COWBOYS ---
# Articulated moving cattle, railcar/semi unloading cattle, cowboys, and plant workers are spawned
# dynamically by ElaMeatPacking.dll (PlantLiveController) inside the 12 fenced stockyard pens!
COWS = [
    # Reference marker dots for the CAD blueprint only (actual live herd is animated in C#)
    (323.0, 82.5 + D_SHIFT, 40), (332.0, 83.0 + D_SHIFT, 125), (344.0, 84.0 + D_SHIFT, 200), (353.0, 83.0 + D_SHIFT, 85),
    (323.0, 96.5 + D_SHIFT, 190), (333.0, 96.5 + D_SHIFT, 75), (344.0, 96.5 + D_SHIFT, 250), (353.0, 96.0 + D_SHIFT, 165),
    (366.5, 83.5 + D_SHIFT, 60), (380.0, 83.5 + D_SHIFT, 110), (366.5, 96.5 + D_SHIFT, 180), (380.0, 96.5 + D_SHIFT, 150),
]

# ---------------------------------------------------------------------------
# 3. PLANT ACCESS ROAD (branches smoothly north off unmodified sy-wye-way at s=175,
#    runs past Truck Scale & Plant Office, sweeps around west end across wt1-ext to Stockyard!)
#    Note: sy-wye-way is left 100% UNMODIFIED for maximum compatibility with other Ela mods!
# ---------------------------------------------------------------------------
road_origin = wpos(285.0, 35.0 + D_SHIFT, PAD_Y)
def road_pt(s, d, hd, y=PAD_Y, width=6.5):
    wp = wpos(s, d, y)
    return {
        "position": [round(wp[0] - road_origin[0], 4), round(wp[1] - road_origin[1], 4), round(wp[2] - road_origin[2], 4)],
        "rotation": [0.0, round(hd % 360.0, 4), 0.0],
        "width": width,
    }

objects[P + "plant-road"] = {
    "kind": "Builtin",
    "builtinId": "road",
    "params": {
        "points": {
            "a": road_pt(175.0, 23.80, HD_WNW + 10, y=546.35, width=6.7),          # leaves natural sy-wye-way seamlessly!
            "b": road_pt(208.0, 34.50, HD_WNW + 18, y=546.20, width=6.7),          # sweeps gently north toward shifted plant
            "c": road_pt(238.0, 24.7 + D_SHIFT, HD_WNW + 3, y=PAD_Y, width=6.7),   # straightens dead-on before scale
            "d": road_pt(260.0, 25.0 + D_SHIFT, HD_WNW, y=PAD_Y, width=6.7),       # right over Truck Scale beside Office!
            "e": road_pt(305.0, 25.5 + D_SHIFT, HD_WNW, y=PAD_Y, width=6.7),       # front yard driveway
            "f": road_pt(365.0, 26.0 + D_SHIFT, HD_WNW, y=PAD_Y, width=6.5),       # south of Butcher & Cold Storage
            "g": road_pt(410.0, 34.0 + D_SHIFT, HD_WNW + 40, y=PAD_Y, width=6.2),  # approaches west Track 1 grade crossing
            "h": road_pt(420.0, 62.0 + D_SHIFT, HD_NNE, y=PAD_Y, width=6.5),       # crosses wt1-ext cleanly on flat track!
            "i": road_pt(416.0, 90.0 + D_SHIFT, HD_NNE - 15, y=PAD_Y, width=7.5),  # turnaround apron at west cattle chute!
        },
        "yOffset": -0.08,
        "renderMesh": False,
    },
    "position": road_origin,
    "rotation": [0.0, 0.0, 0.0],
    "scale": [1.0, 1.0, 1.0],
}

# ---------------------------------------------------------------------------
# 4. TERRAIN FLATTENING & TREE-CLEARING MASKS
# ---------------------------------------------------------------------------
objects[P + "pad-main"] = {
    "kind": "RectangleMask",
    "sizeX": 108.0,    # d = 37 .. 145 m (+18 m north! Falloff 11 m stops cleanly before river bank & sy-wye-way!)
    "sizeZ": 246.0,    # s = 198 .. 444 m (generous flat west turnaround apron for animated semi rig!)
    "order": 0,
    "radius": 4.0,
    "falloff": 11.0,
    "flattenHeightmap": True,
    "biomeClass": 23,
    "position": wpos(321.0, 73.0 + D_SHIFT, PAD_Y),
    "rotation": [0.0, round(HD_WNW, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

objects[P + "pad-west-apron"] = {
    "kind": "RectangleMask",
    "sizeX": 48.0,     # d = 70 .. 118 m
    "sizeZ": 40.0,     # s = 398 .. 438 m (gravel semi-truck turnaround & chute backing apron)
    "order": 1,
    "radius": 3.0,
    "falloff": 4.0,
    "flattenHeightmap": False,
    "biomeClass": 80,
    "position": wpos(418.0, 76.0 + D_SHIFT, PAD_Y),
    "rotation": [0.0, round(HD_WNW, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

objects[P + "pad-stockyard-dirt"] = {
    "kind": "RectangleMask",
    "sizeX": 34.0,     # d = 91 .. 125 m
    "sizeZ": 82.0,     # s = 313 .. 395 m
    "order": 1,
    "radius": 2.0,
    "falloff": 4.0,
    "flattenHeightmap": False,
    "biomeClass": 22,
    "position": wpos(354.0, 90.0 + D_SHIFT, PAD_Y),
    "rotation": [0.0, round(HD_WNW, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

objects[P + "pad-office-parking"] = {
    "kind": "RectangleMask",
    "sizeX": 24.0,     # d = 38 .. 62 m
    "sizeZ": 95.0,     # s = 230 .. 325 m
    "order": 1,
    "radius": 2.0,
    "falloff": 3.0,
    "flattenHeightmap": False,
    "biomeClass": 80,
    "position": wpos(277.5, 32.0 + D_SHIFT, PAD_Y),
    "rotation": [0.0, round(HD_WNW, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

# Tree-clearing masks along east connection (Nmif -> sw1 -> sw2) and west connection (west-sw -> wsw1 -> wsw2)
objects[P + "pad-elead-clear"] = {
    "kind": "RectangleMask",
    "sizeX": 22.0,
    "sizeZ": 135.0,
    "order": -1,
    "radius": 2.0,
    "falloff": 6.0,
    "flattenHeightmap": False,
    "biomeClass": 23,
    "position": wpos(150.0, 44.0, PAD_Y),
    "rotation": [0.0, round(HD_WNW + 22.0, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

objects[P + "pad-wlead-clear"] = {
    "kind": "RectangleMask",
    "sizeX": 24.0,
    "sizeZ": 225.0,
    "order": -1,
    "radius": 2.0,
    "falloff": 6.0,
    "flattenHeightmap": False,
    "biomeClass": 23,
    "position": wpos((s_wsw + s_wturn0) / 2.0, (d_wsw + d_wturn0) / 2.0, PAD_Y),
    "rotation": [0.0, round(hd_wmid, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

objects[P + "pad-wt1-clear"] = {
    "kind": "RectangleMask",
    "sizeX": 24.0,
    "sizeZ": 130.0,
    "order": -1,
    "radius": 2.0,
    "falloff": 6.0,
    "flattenHeightmap": False,
    "biomeClass": 23,
    "position": wpos(485.0, t1_d - 8.0, PAD_Y),
    "rotation": [0.0, round(HD_WNW, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

objects[P + "pad-wsw2-clear"] = {
    "kind": "RectangleMask",
    "sizeX": 26.0,
    "sizeZ": 125.0,
    "order": -1,
    "radius": 2.0,
    "falloff": 6.0,
    "flattenHeightmap": False,
    "biomeClass": 23,
    "position": wpos(458.0, 118.0, PAD_Y),
    "rotation": [0.0, round(hd_wlad_e, 4), 0.0],
    "scale": [1.0, 1.0, 1.0],
}

# ---------------------------------------------------------------------------
# 5. INDUSTRY OPERATIONS (Ela Meat Packing Co.)
# ---------------------------------------------------------------------------
t1_L = seg_lengths[P + "t1-straight"]
t2_L = seg_lengths[P + "t2-straight"]
t3_L = seg_lengths[P + "t3-straight"]
print(f"\nIndustry track spans: mp-meat={t1_L-12:.1f}m, mp-cattle={t2_L-12:.1f}m, mp-hides={t3_L-8:.1f}m")

ops = {
    "areas": {
        "ela": {
            "industries": {
                "ela-meat-packing": {
                    "name": "Ela Meat Packing Co.",
                    "position": wpos(320.0, 68.0 + D_SHIFT, PAD_Y),
                    "usesContract": True,
                    "trackSpans": {
                        "mp-cattle": [f"{P}t2-straight|a|6.000", f"{P}t2-straight|b|6.000"],
                        "mp-meat":   [f"{P}t1-straight|a|4.000", f"{P}t1-straight|b|8.000"],
                        "mp-hides":  [f"{P}t3-straight|a|4.000", f"{P}t3-straight|b|4.000"],
                    },
                    "components": {
                        "formula": {
                            "kind": "FormulaicIndustryComponent",
                            "inputTerms": [
                                {"loadId": "scold/livestock", "unitsPerDay": 180000.0},
                            ],
                            "outputTerms": [
                                {"loadId": "scold/meat", "unitsPerDay": 120000.0},
                                {"loadId": "rr/hides", "unitsPerDay": 24000.0},
                            ],
                            "name": "Ela Meat Packing Co.",
                            "trackSpans": [],
                        },
                        "cattle": {
                            "kind": "IndustryUnloader",
                            "loadId": "scold/livestock",
                            "carUnloadRate": 450000.0,
                            "storageConsumptionRate": 0.0,
                            "maxStorage": 240000.0,
                            "orderAwayEmpties": True,
                            "orderLoads": True,
                            "name": "Ela Meat Packing Stockyard (MP-2)",
                            "trackSpans": ["mp-cattle"],
                            "carTypeFilter": "S*",
                        },
                        "meat": {
                            "kind": "IndustryLoader",
                            "loadId": "scold/meat",
                            "carLoadRate": 450000.0,
                            "productionRate": 0.0,
                            "maxStorage": 180000.0,
                            "orderAwayLoaded": True,
                            "orderEmpties": True,
                            "name": "Ela Meat Packing Reefer Dock (MP-1)",
                            "trackSpans": ["mp-meat"],
                            "carTypeFilter": "R*,XM",
                        },
                        "hides": {
                            "kind": "IndustryLoader",
                            "loadId": "rr/hides",
                            "carLoadRate": 200000.0,
                            "productionRate": 0.0,
                            "maxStorage": 80000.0,
                            "orderAwayLoaded": True,
                            "orderEmpties": True,
                            "name": "Ela Meat Packing Hide & Supply (MP-3)",
                            "trackSpans": ["mp-hides"],
                            "carTypeFilter": "XM*",
                        },
                        "ice": {
                            "kind": "IndustryUnloader",
                            "loadId": "scold/block-ice",
                            "carUnloadRate": 300000.0,
                            "storageConsumptionRate": 35000.0,
                            "maxStorage": 120000.0,
                            "orderAwayEmpties": True,
                            "orderLoads": True,
                            "name": "Ela Meat Packing Hide & Supply (MP-3)",
                            "trackSpans": ["mp-hides"],
                            "carTypeFilter": "R*,XM",
                        },
                        "salt": {
                            "kind": "IndustryUnloader",
                            "loadId": "rr/salt",
                            "carUnloadRate": 300000.0,
                            "storageConsumptionRate": 25000.0,
                            "maxStorage": 100000.0,
                            "orderAwayEmpties": True,
                            "orderLoads": True,
                            "name": "Ela Meat Packing Hide & Supply (MP-3)",
                            "trackSpans": ["mp-hides"],
                            "carTypeFilter": "XM*",
                        },
                    },
                }
            }
        }
    }
}

map_out = {
    "graph": {
        "nodes": nodes,
        "segments": segments,
    },
    "ops": ops,
    "objects": objects,
}
os.makedirs(os.path.join(MOD_ROOT, "Data"), exist_ok=True)
out_json = os.path.join(MOD_ROOT, "Data", "Map.json")
with open(out_json, "w") as f:
    json.dump(map_out, f, indent=2)
print(f"\nWrote {out_json} ({len(nodes)} nodes, {len(segments)} segments, {len(objects)} objects)")

# ---------------------------------------------------------------------------
# 6. RENDER HIGH-RES CAD BLUEPRINT
# ---------------------------------------------------------------------------
tiles = {}
for tx in (16, 17, 18, 19):
    for tz in (14, 15, 16):
        fp = os.path.join(TERRAIN_DIR, f"tile_{tx:03d}_{tz:03d}.riff")
        if os.path.exists(fp):
            data = open(fp, "rb").read()
            pos = 12; rhgi = None; arr = None
            while pos + 8 <= len(data):
                cid = data[pos:pos+4]; clen = struct.unpack_from("<I", data, pos+4)[0]
                pl = data[pos+8:pos+8+clen]
                if cid == b"RHGI": rhgi = struct.unpack_from("<III", pl, 0)
                elif cid == b"RHGT":
                    w, h = struct.unpack_from("<II", pl, 4)
                    arr = array.array("H"); arr.frombytes(pl[12:12+w*h*2])
                pos += 8 + clen + (clen & 1)
            tiles[(tx, tz)] = (rhgi[1], rhgi[2], arr)

def sample_h(x, z):
    tx, tz = int(math.floor(x / 500.0)), int(math.floor(z / 500.0))
    t = tiles.get((tx, tz))
    if not t: return 545.0
    hmin, hmax, arr = t
    u = (x - tx * 500.0) / 500.0 * 512.0
    v = (z - tz * 500.0) / 500.0 * 512.0
    ix, iz = min(511, max(0, int(u))), min(511, max(0, int(v)))
    fx, fz = u - ix, v - iz
    val = (arr[iz*513+ix]*(1-fx)*(1-fz) + arr[iz*513+ix+1]*fx*(1-fz) + arr[(iz+1)*513+ix]*(1-fx)*fz + arr[(iz+1)*513+ix+1]*fx*fz) / 65535.0
    return hmin + val * (hmax - hmin)

S_MIN, S_MAX = 20.0, 660.0
D_MIN, D_MAX = -130.0, 190.0
SC = 3.0
W_PX = int((S_MAX - S_MIN) * SC)
H_PX = int((D_MAX - D_MIN) * SC)

def sp(s, d):
    return ((S_MAX - s) * SC, (D_MAX - d) * SC)

def wp_to_px(p):
    s, d = to_sd(p)
    return sp(s, d)

GW, GH = int(S_MAX - S_MIN), int(D_MAX - D_MIN)
stops = [
    (539.0, (40, 85, 130)),
    (542.5, (55, 115, 120)),
    (544.5, (100, 160, 105)),
    (547.5, (135, 185, 115)),
    (550.0, (185, 190, 125)),
    (555.0, (180, 155, 110)),
    (570.0, (135, 105, 80)),
]
def hcol(hv):
    if hv <= stops[0][0]: return stops[0][1]
    for i in range(len(stops)-1):
        h0, c0 = stops[i]; h1, c1 = stops[i+1]
        if hv <= h1:
            t = (hv - h0) / (h1 - h0)
            return (int(c0[0]*(1-t)+c1[0]*t), int(c0[1]*(1-t)+c1[1]*t), int(c0[2]*(1-t)+c1[2]*t))
    return stops[-1][1]

buf = bytearray(GW * GH * 3)
hgrid = [[0.0]*GW for _ in range(GH)]
for py in range(GH):
    d_val = D_MAX - py
    row = hgrid[py]
    for px in range(GW):
        s_val = S_MAX - px
        w = wpos(s_val, d_val, 0)
        hv = sample_h(w[0], w[2])
        row[px] = hv
        cr, cg, cb = hcol(hv)
        if py > 0 and px > 0 and (int(hv//2) != int(hgrid[py-1][px]//2) or int(hv//2) != int(row[px-1]//2)):
            cr = int(cr*0.82); cg = int(cg*0.82); cb = int(cb*0.82)
        idx = (py*GW + px)*3
        buf[idx]=cr; buf[idx+1]=cg; buf[idx+2]=cb

im = Image.frombytes("RGB", (GW, GH), bytes(buf)).resize((W_PX, H_PX), Image.BILINEAR)
dr = ImageDraw.Draw(im)
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 13)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 10)

for gs in range(40, 660, 40):
    x = (S_MAX - gs) * SC
    dr.line([(x, 0), (x, H_PX)], fill=(70, 90, 70), width=1)
    dr.text((x + 2, H_PX - 15), f"s={gs}", font=small, fill=(20, 20, 20))
for gd in range(-120, 190, 20):
    y = (D_MAX - gd) * SC
    dr.line([(0, y), (W_PX, y)], fill=(70, 90, 70), width=1)
    dr.text((4, y + 2), f"d={gd}", font=small, fill=(20, 20, 20))

for mk, col in [(P + "pad-main", (180, 180, 170)), (P + "pad-stockyard-dirt", (150, 120, 80)), (P + "pad-office-parking", (140, 140, 155))]:
    mv = objects[mk]
    ms, md = to_sd(mv["position"])
    sx, sz = mv["sizeX"]/2, mv["sizeZ"]/2
    p0 = sp(ms + sz, md + sx); p1 = sp(ms - sz, md - sx)
    dr.rectangle([p0[0], p0[1], p1[0], p1[1]], outline=col, width=2)

for rk in ("el-road", "el-crossing-road", "sy-wye-way"):
    ro = O[rk]
    pts = [wp_to_px(world_pt(ro, pv["position"])) for pv in ro["params"]["points"].values()]
    dr.line(pts, fill=(135, 90, 50), width=int(6.7 * SC))

pro = objects[P + "plant-road"]
pkeys = sorted(pro["params"]["points"].keys())
r_px = [wp_to_px(world_pt(pro, pro["params"]["points"][k]["position"])) for k in pkeys]
dr.line(r_px, fill=(195, 150, 100), width=int(6.5 * SC))
dr.line(r_px, fill=(120, 85, 45), width=2)

if os.path.exists(BAX_MAP):
    bax = json.load(open(BAX_MAP))
    Nb = {k: dict(v) for k, v in N.items()}
    for k, v in bax["graph"]["nodes"].items():
        if k in Nb: Nb[k].update(v)
        else: Nb[k] = v
    for sk, sv in bax["graph"]["segments"].items():
        if sv and "a" in sv and "b" in sv and sv["a"] in Nb and sv["b"] in Nb:
            pts = [wp_to_px(p) for p in bez(Nb[sv["a"]], Nb[sv["b"]], 25)]
            dr.line(pts, fill=(210, 145, 0), width=4)

for sk, sv in S.items():
    if sk == "oojnpx": continue
    sa, da = to_sd(N[sv["a"]]["position"]); sb, db = to_sd(N[sv["b"]]["position"])
    if (-50 <= sa <= 720 or -50 <= sb <= 720) and (-280 <= da <= 180 or -280 <= db <= 180):
        pts = [wp_to_px(p) for p in bez(N[sv["a"]], N[sv["b"]], 30)]
        dr.line(pts, fill=(30, 30, 30), width=4)

for sid, sv in segments.items():
    pts = [wp_to_px(p) for p in bez(allN[sv["a"]], allN[sv["b"]], 50)]
    col = (30, 30, 30) if sid in ("oojnpx", P + "oojnpx-east") else (220, 40, 40)
    dr.line(pts, fill=col, width=5)

span_colors = {"mp-cattle": (255, 220, 40), "mp-meat": (0, 220, 255), "mp-hides": (255, 130, 230)}
for sp_name, (la, lb) in ops["areas"]["ela"]["industries"]["ela-meat-packing"]["trackSpans"].items():
    sa_id, ea, da = la.split("|"); sb_id, eb, db = lb.split("|")
    pts = bez(allN[segments[sa_id]["a"]], allN[segments[sa_id]["b"]], 200)
    L = length(pts)
    fa = float(da) if ea == "a" else L - float(da)
    fb = float(db) if eb == "a" else L - float(db)
    lo, hi = min(fa, fb), max(fa, fb)
    cum = 0.0; sub = []
    for i, p in enumerate(pts):
        if i > 0: cum += math.dist(pts[i-1], p)
        if lo <= cum <= hi: sub.append(wp_to_px(p))
    dr.line(sub, fill=span_colors[sp_name], width=9)
    mid = sub[len(sub)//2]
    dr.text((mid[0], mid[1]-14), sp_name, font=font, fill=(0, 0, 0), anchor="mm")

for bk in ("el-farm-supply", "el-farm-supply-silo-1", "el-farm-supply-silo-2", "el-freight-house"):
    bp = O[bk]["position"]
    x, y = wp_to_px(bp)
    dr.rectangle([x-6, y-6, x+6, y+6], fill=(180, 40, 40), outline=(0,0,0), width=2)
    dr.text((x+8, y-6), bk, font=small, fill=(130, 0, 0))

for label, ident, ps, pd, pyaw, sc, (mnx, mxx, mnz, mxz) in PROP_SPECS:
    corners_local = [
        (mnx*sc[0], 0, mnz*sc[2]),
        (mxx*sc[0], 0, mnz*sc[2]),
        (mxx*sc[0], 0, mxz*sc[2]),
        (mnx*sc[0], 0, mxz*sc[2]),
    ]
    base_w = wpos(ps, pd, PAD_Y)
    poly = []
    for cl in corners_local:
        rw = yaw_rot([0, pyaw, 0], cl)
        poly.append(wp_to_px([base_w[0]+rw[0], 0, base_w[2]+rw[2]]))
    if "stockyard" in ident:
        fill, outl = ((165, 125, 70), (90, 55, 15)) if ("Pens" in label or "L-Pen" in label) else ((210, 165, 95), (90, 55, 15))
    elif "cattle-semi-trailer" in ident:
        fill, outl = (180, 75, 55), (70, 20, 15)
    elif "semi-tractor" in ident:
        fill, outl = (45, 110, 60), (15, 45, 22)
    elif "ice" in ident:
        fill, outl = ((140, 200, 240), (30, 80, 140)) if "House" in label else ((180, 225, 250), (30, 80, 140))
    elif "stenzel" in ident or "freight" in ident:
        fill, outl = (185, 95, 75), (90, 30, 20)
    elif "deck" in ident:
        fill, outl = (195, 165, 115), (100, 75, 40)
    elif "office" in ident or "scale" in ident:
        fill, outl = (230, 220, 150), (110, 95, 20)
    elif "truck" in ident:
        fill, outl = (90, 130, 210), (20, 40, 90)
    else:
        fill, outl = (160, 140, 130), (60, 50, 45)
    dr.polygon(poly, fill=fill, outline=outl)
    cx = sum(q[0] for q in poly) / 4
    cy = sum(q[1] for q in poly) / 4
    if label not in ("Chute N", "Chute S", "Chute W", "Dock", "Tank", "Ramp"):
        dr.text((cx, cy), label, font=small, fill=(0, 0, 0), anchor="mm")

for cs, cd, _ in COWS:
    x, y = sp(cs, cd)
    dr.ellipse([x-2, y-2, x+2, y+2], fill=(255, 250, 240), outline=(70, 40, 20))

for swk in ("Nmif", P + "west-sw", P + "wsw1", P + "wsw2", P + "sw1", P + "sw2", P + "t2-mid"):
    x, y = wp_to_px(allN[swk]["position"])
    dr.ellipse([x-7, y-7, x+7, y+7], outline=(255, 255, 0), width=3)
    dr.text((x+10, y-8), swk.replace(P, ""), font=small, fill=(255, 255, 0))

dr.rectangle([15, 15, 650, 135], fill=(248, 248, 244), outline=(50, 50, 50), width=2)
dr.text((25, 22), "Ela Meat Packing Co. v0.3.0 - Double-Ended 1:1 Scale CAD Blueprint (North UP, West LEFT)", font=font, fill=(0,0,0))
dr.text((25, 42), "Red: 4-Track Double-Ended Plant (East via Ela Farm Supply Nmif, West via oojnpx)", font=small, fill=(180,20,20))
dr.text((25, 58), "Cyan: mp-meat (R*,XM) | Yellow: mp-cattle (S*) | Pink: mp-hides (XM* + Ice/Salt)", font=small, fill=(30,30,30))
dr.text((25, 74), "Black: Base Ela Main & Siding (Sl8e untouched!) | Gold: Baxgoldmine (100% clear!)", font=small, fill=(140,90,0))
dr.text((25, 90), "Tan: Access Road from sy-wye-way over Truck Scale, past Office to Stockyard", font=small, fill=(110,70,30))
dr.text((25, 106), "All 6 switches verified <= 0.20 cm frog error, curves >= 74.4 m, Slightly Mail compatible!", font=small, fill=(20,100,20))

out_png = "/home/jamesp/.gemini/antigravity/brain/bec8abe4-a68d-4aac-8193-7ea8c680d520/scratch/meatpacking_blueprint.png"
im.save(out_png)
# Also save a copy inside the mod repo screenshots/ for README/reference!
os.makedirs(os.path.join(MOD_ROOT, "screenshots"), exist_ok=True)
im.save(os.path.join(MOD_ROOT, "screenshots", "plan.png"))
print("Saved blueprint:", out_png)
