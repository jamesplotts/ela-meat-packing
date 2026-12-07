import json, math, os

BASE_MAP = "/home/jamesp/.local/share/Steam/steamapps/common/Railroader/Railroader_Data/StreamingAssets/AssetPacksCore/nc-bryson-terrain/Data/Map.json"
m = json.load(open(BASE_MAP))
g = m["graph"]
N = g["nodes"]
S = g["segments"]
O = m["objects"]

def fwd(rot):
    p, y = math.radians(rot[0]), math.radians(rot[1])
    return (math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p))

def norm(v):
    l = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / l for x in v]

def ang(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(a[i] * b[i] for i in range(3))))))

def tdir(pos, rot, t):
    v = fwd(rot)
    return v if math.dist([pos[i] + v[i] for i in range(3)], t) < math.dist([pos[i] - v[i] for i in range(3)], t) else [-x for x in v]

def bez(A, B, n=80):
    pa, pb = A["position"], B["position"]
    vec = [pb[i] - pa[i] for i in range(3)]
    mag = math.sqrt(sum(x * x for x in vec))
    v4 = norm(vec)
    v2 = tdir(pa, A["rotation"], pb)
    v3 = tdir(pb, B["rotation"], pa)
    n1 = ang(v2, v4)
    n2 = ang(v3, [-x for x in v4])
    n3 = n1 + n2
    n4 = 0.35 + 0.06 * min(1.0, max(0.0, (n3 - 45.0) / 45.0))
    c = math.cos(math.radians(n3 * 0.25))
    n7 = max(n4, 1.0 / (3.0 * c * c))
    n8 = 0.1 * (n1 - n2) / n3 if n3 > 3.0 else 0.0
    p1 = [pa[i] + v2[i] * mag * (n7 + n8) for i in range(3)]
    p2 = [pb[i] + v3[i] * mag * (n7 - n8) for i in range(3)]
    return [
        [
            sum(w * q[i] for w, q in zip([(1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3], [pa, p1, p2, pb]))
            for i in range(3)
        ]
        for u in [k / n for k in range(n + 1)]
    ]

def length(pts):
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))

def min_radius(pts):
    r = 1e9
    for i in range(1, len(pts) - 1):
        a, b, c = [(p[0], p[2]) for p in pts[i - 1 : i + 2]]
        A = math.dist(a, b)
        B = math.dist(b, c)
        C = math.dist(c, a)
        area = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2.0
        if area > 1e-9:
            r = min(r, A * B * C / (4.0 * area))
    return r

def max_grade(pts):
    mg = 0.0
    for i in range(len(pts) - 1):
        dh = math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][2] - pts[i][2])
        if dh > 1e-6:
            mg = max(mg, abs(pts[i + 1][1] - pts[i][1]) / dh)
    return mg

def sample_curve(A, B, dist_from_a, n=400):
    pts = bez(A, B, n)
    cum = 0.0
    for i in range(len(pts) - 1):
        seg_l = math.dist(pts[i], pts[i + 1])
        if cum + seg_l >= dist_from_a or i == len(pts) - 2:
            t = max(0.0, min(1.0, (dist_from_a - cum) / (seg_l or 1.0)))
            p = [pts[i][j] + t * (pts[i + 1][j] - pts[i][j]) for j in range(3)]
            dx = pts[i + 1][0] - pts[i][0]
            dy = pts[i + 1][1] - pts[i][1]
            dz = pts[i + 1][2] - pts[i][2]
            dh = math.hypot(dx, dz)
            yaw = math.degrees(math.atan2(dx, dz)) % 360.0
            pitch = -math.degrees(math.atan2(dy, dh))
            return p, [pitch, yaw, 0.0]
        cum += seg_l
    return pts[-1], B["rotation"]

def check_frog(allN, sw_id, legA_id, legB_id, n=400):
    A = bez(allN[sw_id], allN[legA_id], n)
    B = bez(allN[sw_id], allN[legB_id], n)
    G = 1.435 / 2.0
    def rails(P):
        L, R = [], []
        for i in range(len(P)):
            j = min(i + 1, len(P) - 1)
            k = max(j - 1, 0)
            dx, dz = P[j][0] - P[k][0], P[j][2] - P[k][2]
            l = math.hypot(dx, dz) or 1.0
            rx, rz = dz / l, -dx / l
            L.append((P[i][0] - rx * G, P[i][1], P[i][2] - rz * G))
            R.append((P[i][0] + rx * G, P[i][1], P[i][2] + rz * G))
        return L, R
    AL, AR = rails(A)
    BL, BR = rails(B)
    def cross(P, Q):
        for i in range(1, len(P)):
            for j in range(1, len(Q)):
                p0, p1, q0, q1 = P[i - 1], P[i], Q[j - 1], Q[j]
                d = (p1[0] - p0[0]) * (q1[2] - q0[2]) - (p1[2] - p0[2]) * (q1[0] - q0[0])
                if abs(d) < 1e-12:
                    continue
                t = ((q0[0] - p0[0]) * (q1[2] - q0[2]) - (q0[2] - p0[2]) * (q1[0] - q0[0])) / d
                u = ((q0[0] - p0[0]) * (p1[2] - p0[2]) - (q0[2] - p0[2]) * (p1[0] - p0[0])) / d
                if 0 < t <= 1 and 0 < u <= 1 and i > 2:
                    ya = p0[1] + t * (p1[1] - p0[1])
                    yb = q0[1] + u * (q1[1] - q0[1])
                    return length(A[: i + 1]), ya, yb, abs(yb - ya) * 100.0
        return None
    for name, P, Q in [("A.L x B.R", AL, BR), ("A.R x B.L", AR, BL)]:
        r = cross(P, Q)
        if r:
            return name, r
    return None, None
