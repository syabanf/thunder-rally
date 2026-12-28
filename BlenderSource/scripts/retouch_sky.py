"""Removes the power lines and pylons from Poly Haven's spruit_sunrise sky. Usage: retouch_sky.py in.hdr out.hdr"""
import subprocess, sys
import numpy as np

W, H = 4096, 2048
X0, X1, HORIZON = 2560, 3920, 968      # area crossed by the lines, down to the tree tops

raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-f", "rawvideo", "-pix_fmt", "gbrpf32le", "-"])
g, b, r = np.frombuffer(raw, np.float32).reshape(3, H, W)
sky = np.stack([r, g, b], -1).copy()

# Wide median on a quarter-size copy: lines and lattice are thin, the sky behind them is smooth.
pad = 400
area = sky[:HORIZON + 40, X0 - pad:X1 + 160]
small = area[: area.shape[0] // 4 * 4, : area.shape[1] // 4 * 4]
small = small.reshape(small.shape[0] // 4, 4, small.shape[1] // 4, 4, 3).mean((1, 3))
k = 24
wide = np.pad(small, ((0, 0), (k, k), (0, 0)), mode="edge")
med = np.percentile(np.lib.stride_tricks.sliding_window_view(wide, 2 * k + 1, axis=1), 62, axis=-1)
for axis in (0, 1):
    for _ in range(3):
        p = np.pad(med, [(4, 4) if a == axis else (0, 0) for a in range(3)], mode="edge")
        c = np.cumsum(np.insert(p, 0, 0, axis=axis), axis=axis)
        med = (np.take(c, range(9, c.shape[axis]), axis) - np.take(c, range(0, c.shape[axis] - 9), axis)) / 9
h, w = med.shape[:2]
yy = np.clip((np.arange(HORIZON) + .5) / 4 - .5, 0, h - 1.001)
xx = np.clip((np.arange(X1 - X0) + pad + .5) / 4 - .5, 0, w - 1.001)
y0, x0 = yy.astype(int), xx.astype(int)
fy, fx = (yy - y0)[:, None, None], (xx - x0)[None, :, None]
up = (med[y0][:, x0] * (1 - fx) + med[y0][:, x0 + 1] * fx) * (1 - fy) + (med[y0 + 1][:, x0] * (1 - fx) + med[y0 + 1][:, x0 + 1] * fx) * fy

cols, rows = np.arange(X1 - X0), np.arange(HORIZON)
mask = np.clip(np.minimum(cols / 160, (X1 - X0 - cols) / 60), 0, 1)[None, :] * np.clip((HORIZON - rows) / 24, 0, 1)[:, None]
sky[:HORIZON, X0:X1] = sky[:HORIZON, X0:X1] * (1 - mask[..., None]) + up * mask[..., None]

m = sky.max(-1)
frac, e = np.frexp(np.maximum(m, 1e-9))
out = np.zeros((H, W, 4), np.uint8)
out[..., :3] = np.clip(sky * (frac * 256 / np.maximum(m, 1e-9))[..., None], 0, 255)
out[..., 3] = e + 128
with open(sys.argv[2], "wb") as f:
    f.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n" % (H, W) + out.tobytes())
