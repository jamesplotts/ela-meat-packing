"""Generates seamlessly tileable PBR textures (BaseColor + Unity DXT5nm Normal Map)
for Ela Meat Packing Co. custom props (Cattle Semi-Trailer & L-Shaped Stockyard Pen)
into Textures/.
"""
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "Textures")
SIZE = 512


def periodic_noise(shape, freq_y, freq_x, rng):
    H, W = shape
    grid = rng.random((freq_y, freq_x)).astype(np.float32)
    ys = np.linspace(0, freq_y, H, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, freq_x, W, endpoint=False, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = ys - yi
    xf = xs - xi
    sy = yf * yf * yf * (yf * (yf * 6.0 - 15.0) + 10.0)
    sx = xf * xf * xf * (xf * (xf * 6.0 - 15.0) + 10.0)
    y0 = yi % freq_y
    y1 = (yi + 1) % freq_y
    x0 = xi % freq_x
    x1 = (xi + 1) % freq_x
    c00 = grid[y0[:, None], x0[None, :]]
    c10 = grid[y0[:, None], x1[None, :]]
    c01 = grid[y1[:, None], x0[None, :]]
    c11 = grid[y1[:, None], x1[None, :]]
    a = c00 + (c10 - c00) * sx[None, :]
    b = c01 + (c11 - c01) * sx[None, :]
    return a + (b - a) * sy[:, None]


def fbm(shape, octaves, rng):
    acc = np.zeros(shape, dtype=np.float32)
    wsum = 0.0
    for fy, fx, w in octaves:
        acc += periodic_noise(shape, fy, fx, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def height_to_normals(h, strength):
    dh_du = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dh_dv = (np.roll(h, 1, axis=0) - np.roll(h, -1, axis=0)) * 0.5
    nx = -dh_du * strength
    ny = -dh_dv * strength
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    return nx * inv_len, ny * inv_len, nz * inv_len


def save_normal(nx, ny, nz, path):
    nx_b = np.clip(np.rint((nx * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    ny_b = np.clip(np.rint((ny * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    ones = np.full_like(nx_b, 255)
    # Unity desktop DXT5nm: R=255, G=ny, B=255, A=nx
    dxt = np.stack([ones, ny_b, ones, nx_b], axis=-1)
    Image.fromarray(dxt, mode="RGBA").save(path, optimize=True)


def save_base(rgb_float, path):
    arr = np.clip(np.rint(rgb_float * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="RGB").save(path, optimize=True)


def gen_wood(name, base_rgb, dark_rgb, seed, plank_rows=6, strength=4.0):
    rng = np.random.default_rng(seed)
    shape = (SIZE, SIZE)
    # Strong horizontal wood grain + plank seams
    grain = fbm(shape, [(64, 8, 0.45), (128, 16, 0.35), (256, 32, 0.20)], rng)
    broad = fbm(shape, [(8, 4, 0.6), (16, 8, 0.4)], rng)
    ys = np.arange(SIZE)
    plank_h = SIZE / plank_rows
    plank_idx = np.floor(ys / plank_h).astype(np.int32)
    plank_tone = rng.uniform(0.86, 1.12, size=plank_rows).astype(np.float32)[plank_idx][:, None]
    seam_dist = np.minimum(ys % plank_h, plank_h - (ys % plank_h))
    seam = np.clip(seam_dist / 3.0, 0.0, 1.0).astype(np.float32)[:, None]

    mix = np.clip(grain * 0.65 + broad * 0.35, 0.0, 1.0)
    rgb = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    for c in range(3):
        col = dark_rgb[c] + (base_rgb[c] - dark_rgb[c]) * mix
        rgb[:, :, c] = np.clip(col * plank_tone * (0.55 + 0.45 * seam), 0.0, 1.0)

    h = (grain * 0.55 + broad * 0.20) * seam + seam * 0.25
    nx, ny, nz = height_to_normals(h, strength)
    save_base(rgb, os.path.join(OUT, f"{name}_base.png"))
    save_normal(nx, ny, nz, os.path.join(OUT, f"{name}_normal.png"))


def gen_metal(name, base_rgb, rust_rgb, seed, strength=2.4):
    rng = np.random.default_rng(seed)
    shape = (SIZE, SIZE)
    n1 = fbm(shape, [(8, 8, 0.4), (24, 24, 0.35), (64, 64, 0.25)], rng)
    n2 = fbm(shape, [(16, 4, 0.5), (64, 16, 0.5)], rng)
    rust = np.clip((n1 - 0.52) * 2.5, 0.0, 1.0)
    rgb = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    for c in range(3):
        rgb[:, :, c] = np.clip(base_rgb[c] * (0.85 + 0.28 * n2) * (1.0 - 0.55 * rust) + rust_rgb[c] * 0.55 * rust, 0.0, 1.0)
    h = n1 * 0.6 + n2 * 0.4
    nx, ny, nz = height_to_normals(h, strength)
    save_base(rgb, os.path.join(OUT, f"{name}_base.png"))
    save_normal(nx, ny, nz, os.path.join(OUT, f"{name}_normal.png"))


def gen_rubber(name, seed):
    rng = np.random.default_rng(seed)
    shape = (SIZE, SIZE)
    n = fbm(shape, [(16, 16, 0.4), (64, 64, 0.6)], rng)
    tread = 0.5 + 0.5 * np.sin(np.linspace(0, 32 * np.pi, SIZE, endpoint=False))[:, None]
    rgb = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    v = 0.09 + 0.05 * n + 0.015 * tread
    rgb[:, :, 0] = v * 1.02
    rgb[:, :, 1] = v * 0.99
    rgb[:, :, 2] = v * 0.96
    h = n * 0.4 + tread * 0.6
    nx, ny, nz = height_to_normals(h, 3.0)
    save_base(rgb, os.path.join(OUT, f"{name}_base.png"))
    save_normal(nx, ny, nz, os.path.join(OUT, f"{name}_normal.png"))


def gen_hide(name, col_a, col_b, seed, spotted=False, strength=1.8):
    rng = np.random.default_rng(seed)
    shape = (SIZE, SIZE)
    hair = fbm(shape, [(32, 64, 0.45), (64, 128, 0.35), (128, 256, 0.20)], rng)
    broad = fbm(shape, [(4, 4, 0.55), (8, 8, 0.45)], rng)
    if spotted:
        patches = fbm(shape, [(3, 3, 0.6), (6, 6, 0.4)], rng)
        mask = np.clip((patches - 0.50) * 14.0 + 0.5, 0.0, 1.0)
    else:
        mask = np.clip(broad * 0.7 + hair * 0.3, 0.0, 1.0)
    rgb = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    for c in range(3):
        base = col_a[c] * (1.0 - mask) + col_b[c] * mask
        rgb[:, :, c] = np.clip(base * (0.88 + 0.24 * hair), 0.0, 1.0)
    h = hair * 0.7 + broad * 0.3
    nx, ny, nz = height_to_normals(h, strength)
    save_base(rgb, os.path.join(OUT, f"{name}_base.png"))
    save_normal(nx, ny, nz, os.path.join(OUT, f"{name}_normal.png"))


def gen_fabric(name, base_rgb, stripe_rgb, seed, plaid=False, strength=1.5):
    rng = np.random.default_rng(seed)
    shape = (SIZE, SIZE)
    weave = fbm(shape, [(64, 64, 0.5), (128, 128, 0.5)], rng)
    wear = fbm(shape, [(6, 6, 0.6), (16, 16, 0.4)], rng)
    rgb = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    if plaid:
        t = np.linspace(0, 8 * np.pi, SIZE, endpoint=False)
        gx = (np.sin(t) > 0.35).astype(np.float32)[None, :]
        gy = (np.sin(t) > 0.35).astype(np.float32)[:, None]
        pat = np.clip(gx * 0.55 + gy * 0.55, 0.0, 1.0)
    else:
        pat = np.full(shape, 0.15, dtype=np.float32)
    for c in range(3):
        col = base_rgb[c] * (1.0 - pat) + stripe_rgb[c] * pat
        rgb[:, :, c] = np.clip(col * (0.86 + 0.18 * wear + 0.10 * weave), 0.0, 1.0)
    h = weave * 0.75 + wear * 0.25
    nx, ny, nz = height_to_normals(h, strength)
    save_base(rgb, os.path.join(OUT, f"{name}_base.png"))
    save_normal(nx, ny, nz, os.path.join(OUT, f"{name}_normal.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    # Stockyard weathered gray-brown timber planks
    gen_wood("timber", (0.48, 0.40, 0.31), (0.28, 0.23, 0.17), seed=101, plank_rows=6, strength=4.2)
    # Cattle trailer weathered red-oxide/barn-red painted timber slats
    gen_wood("trailer_wood", (0.50, 0.21, 0.15), (0.31, 0.13, 0.09), seed=202, plank_rows=8, strength=3.6)
    # Trailer interior unpainted worn oak floor
    gen_wood("wood_floor", (0.43, 0.35, 0.26), (0.24, 0.19, 0.13), seed=303, plank_rows=8, strength=4.5)
    # Galvanized / weathered sheet steel roof & rims
    gen_metal("roof_steel", (0.62, 0.64, 0.66), (0.42, 0.30, 0.22), seed=404, strength=2.2)
    # Dark weathered chassis steel & iron hardware
    gen_metal("frame_iron", (0.17, 0.17, 0.18), (0.26, 0.18, 0.13), seed=505, strength=2.6)
    # Tire rubber
    gen_rubber("rubber", seed=606)
    # 1940s-50s vintage weathered dark forest-green semi tractor cab enamel
    gen_metal("cab_paint", (0.12, 0.26, 0.16), (0.28, 0.21, 0.14), seed=707, strength=1.4)
    # Cattle hides (Hereford chestnut-red, Black Angus, Holstein spotted)
    gen_hide("cow_hereford", (0.46, 0.19, 0.09), (0.34, 0.13, 0.06), seed=801, spotted=False, strength=1.8)
    gen_hide("cow_angus",    (0.11, 0.10, 0.10), (0.19, 0.17, 0.15), seed=802, spotted=False, strength=1.8)
    gen_hide("cow_holstein", (0.86, 0.84, 0.80), (0.14, 0.12, 0.11), seed=803, spotted=True,  strength=1.8)
    # Cowboy & plant worker clothing
    gen_fabric("denim",       (0.17, 0.26, 0.40), (0.12, 0.19, 0.31), seed=901, plaid=False, strength=1.6)
    gen_fabric("shirt_plaid", (0.58, 0.18, 0.14), (0.24, 0.14, 0.10), seed=902, plaid=True,  strength=1.4)
    gen_fabric("shirt_blue",  (0.32, 0.44, 0.56), (0.25, 0.35, 0.46), seed=903, plaid=False, strength=1.4)
    gen_fabric("hat_felt",    (0.56, 0.46, 0.34), (0.42, 0.33, 0.23), seed=904, plaid=False, strength=1.8)
    print("Generated 14 PBR texture pairs in", OUT)
