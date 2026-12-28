"""Build one circuit: road, kerbs, verges, barriers, terrain and a JSON with spline samples and prop placements.
Run: Blender -b --factory-startup -P make_track.py -- <bowl|ridge|lantern|clover|canyon|precinct|bayou|senja|frost|heaven|hell|afterlife>"""
import bpy, json, math, os, sys
import numpy as np
from mathutils import noise, Vector

track = sys.argv[-1]
ROOT = '/Users/syabanf/Documents/works/3d-cart'
OUT = f'{ROOT}/ThunderRally/Assets/Art/Track/{track}'
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)
STEP = 4.0      # gameplay samples; meshes are swept SUB times finer
SUB = 4


def oval():
    p = [(x, -150 - 34 * math.cos(x / 210 * math.pi / 2) ** 2, 0) for x in np.linspace(-210, 210, 16)[:-1]]
    p += [(210 + 150 * math.sin(a), -150 * math.cos(a), 0) for a in np.linspace(0, math.pi, 16)[:-1]]
    p += [(x, 150, 0) for x in np.linspace(210, -210, 14)[:-1]]
    return p + [(-210 - 150 * math.sin(a), 150 * math.cos(a), 0) for a in np.linspace(0, math.pi, 16)[:-1]]


# verge: (left, right) shoulder in metres. hill: height of the far terrain, which starts hill_start metres from the road
# and is reached after rise metres. side: height of the banks that climb or drop right beside the road.
# towns: parts of the lap with level ground on both sides. lamps: samples between street lamps.
# seas: (material, height, side, edge) for clouds or lava on all of the map (side 0) or only where side * x > edge. Away from the road
# the ground then sinks to floor, with isles that rise by up to isle metres, except between the two x values of land.
# fall: metres over which the ground leaves the height of the road. kerb: its material, or None.
# boosts and ramps: (part of the lap, metres right of the centre line).
DEFAULT = dict(width=15.0, verge=(3.2, 3.2), smooth=5, start=(0, 0), hill=95, hill_start=14, rise=200, side=26, margin=300, cell=4.0, barrier='rail', towns=(), lamps=0, water=False, lake=None, seas=(), floor=0, isle=0, land=None, fall=16, kerb='Kerb')
TRACKS = dict(
    bowl=dict(pts=oval(), width=21.0, verge=(9.0, 1.6), smooth=14, start=(0, -184), hill=26, hill_start=110, rise=260, side=0, margin=420, cell=4.5,
              boosts=((.10, 4), (.22, -5), (.36, 5), (.52, 0), (.66, -5), (.80, 4), (.93, -3)), ramps=((.47, 5.5),), items=(.06, .30, .43, .60, .87)),
    ridge=dict(pts=[(0, 0, 0), (180, 0, 2), (320, 20, 6), (430, 90, 14), (450, 210, 24), (370, 300, 32), (250, 290, 36), (160, 330, 42), (150, 440, 50),
                    (240, 520, 54), (390, 530, 50), (520, 480, 40), (640, 500, 30), (760, 440, 20), (790, 300, 12), (720, 190, 8), (640, 100, 4),
                    (660, -20, 0), (600, -130, -4), (450, -170, -6), (290, -140, -2), (160, -190, 4), (0, -200, 8), (-140, -160, 8), (-200, -70, 4), (-130, -5, 1)],
               start=(60, 0), margin=380, cell=3.5,
               boosts=((.05, 3), (.20, -3), (.33, 0), (.47, 3), (.58, -3), (.72, 0), (.86, 3)), ramps=((.60, 2.5), (.775, -2.5)), items=(.08, .25, .41, .55, .69, .90)),
    lantern=dict(pts=[(0, 0, 0), (120, 0, 0), (230, 15, 2), (300, 80, 6), (285, 170, 12), (200, 205, 17), (120, 190, 21), (60, 235, 26), (80, 320, 30), (180, 350, 30),
                      (300, 330, 26), (400, 360, 22), (480, 300, 16), (470, 200, 10), (420, 110, 6), (430, 0, 2), (400, -110, 0), (290, -160, -1), (170, -120, 0),
                      (60, -150, 1), (-60, -150, 1), (-130, -80, 1), (-90, -10, 0)],
                 width=14.0, verge=(2.2, 2.2), start=(40, 0), hill=80, side=16, barrier='plank', towns=((-.07, .115), (.33, .41), (.60, .72)), lamps=8,
                 boosts=((.06, -3), (.24, 3), (.38, 0), (.52, -3), (.66, 3), (.88, 0)), ramps=((.44, 2.5), (.79, -2.5)), items=(.09, .27, .42, .57, .74, .91)),
    clover=dict(pts=[(0, 0, 0), (150, 0, 1), (290, -20, 5), (400, -90, 9), (520, -100, 5), (610, -20, 2), (600, 100, 4), (500, 160, 9), (380, 130, 13), (280, 170, 10),
                     (270, 280, 5), (350, 360, 3), (330, 460, 3), (210, 500, 6), (90, 460, 10), (50, 350, 8), (100, 250, 4), (60, 150, 1), (-60, 160, 0),
                     (-160, 220, 1), (-250, 160, 3), (-250, 50, 3), (-150, 0, 1)],
                width=16.0, start=(50, 0), hill=34, hill_start=40, rise=240, side=7, barrier='plank', towns=((-.06, .08), (.46, .54)),
                boosts=((.05, 3), (.15, -4), (.29, 4), (.42, 0), (.55, -4), (.67, 4), (.81, 0), (.93, -3)),
                ramps=((.115, -3.5), (.255, 3.5), (.375, 0), (.61, 3.5), (.86, -3.5)), items=(.08, .22, .34, .49, .64, .78, .90)),
    canyon=dict(pts=[(0, 0, 0), (250, 0, 0), (480, 10, 4), (640, 70, 12), (700, 200, 20), (640, 320, 26), (480, 350, 24), (320, 330, 16), (200, 380, 10), (180, 500, 8),
                     (280, 590, 12), (460, 600, 20), (640, 640, 26), (660, 770, 24), (540, 840, 16), (300, 830, 6), (80, 800, 0), (-80, 720, -2), (-140, 580, -2),
                     (-120, 420, 0), (-150, 260, 2), (-210, 130, 2), (-150, 20, 0)],
                width=17.0, start=(70, 0), hill=78, hill_start=12, rise=120, side=14, margin=340, cell=4.5, towns=((-.035, .05),),
                boosts=((.05, 0), (.13, 4), (.25, -4), (.38, 4), (.50, -4), (.62, 0), (.71, 4), (.82, -4), (.92, 0)),
                ramps=((.16, 3), (.445, -3), (.75, 3)), items=(.09, .22, .34, .48, .60, .78, .90)),
    precinct=dict(pts=[(x, y, 0) for x, y in ((0, 0), (140, 0), (220, 0), (250, 30), (250, 120), (280, 150), (370, 150), (400, 180), (400, 280), (370, 310), (260, 310),
                                              (230, 340), (230, 420), (200, 450), (90, 450), (60, 420), (60, 330), (30, 300), (-70, 300), (-100, 270), (-100, 170),
                                              (-130, 140), (-210, 140), (-240, 110), (-240, 30), (-210, 0), (-100, 0))],
                  verge=(3.0, 3.0), smooth=4, start=(60, 0), hill=0, side=0, margin=260, cell=8.0, barrier='wall', lamps=8,
                  boosts=((.04, 3), (.17, -3), (.29, 3), (.44, 0), (.57, -3), (.70, 3), (.84, 0), (.95, -3)), ramps=((.36, 2.5), (.64, -2.5), (.90, 0)), items=(.07, .21, .33, .47, .61, .76, .88)),
    bayou=dict(pts=[(0, 0, 1.6), (130, 0, 1.6), (230, -40, 1.7), (330, -20, 2.1), (380, 70, 2.6), (320, 150, 3), (210, 140, 2.5), (140, 190, 1.9), (170, 290, 1.7),
                    (280, 330, 1.7), (390, 300, 2.1), (480, 350, 3.4), (470, 460, 3.4), (360, 500, 2.1), (230, 470, 1.7), (110, 500, 1.7), (0, 450, 2.1), (-30, 340, 2.5),
                    (20, 240, 2.1), (-20, 140, 1.6), (-130, 130, 1.6), (-210, 70, 1.6), (-160, -10, 1.6)],
               width=14.0, verge=(2.4, 2.4), start=(50, 0), hill=22, hill_start=130, rise=180, side=0, margin=280, barrier='plank', water=True,
               boosts=((.06, 3), (.19, -3), (.32, 0), (.45, 3), (.58, -3), (.71, 3), (.86, 0)), ramps=((.27, -2.5), (.53, 2.5), (.80, -2.5)), items=(.09, .23, .37, .50, .64, .77, .91)),
    # Two parallel carriageways with a flyover between them, a U-turn at each end and a loop through the back streets.
    senja=dict(pts=[(x, y, 0) for x, y in ((-240, 0), (-120, 0), (0, 0), (120, 0), (240, 0), (330, -20), (400, 10), (415, 80), (355, 110), (290, 60), (210, 46), (100, 46), (-10, 46),
                                           (-90, 60), (-130, 120), (-90, 180), (10, 185), (70, 230), (50, 310), (-40, 335), (-150, 310), (-240, 340), (-330, 300), (-350, 200),
                                           (-300, 130), (-330, 50), (-310, 5))],
               width=16.0, verge=(2.6, 2.6), start=(-60, 0), hill=0, side=0, margin=270, cell=8.0, barrier='painted',
               boosts=((.05, 3), (.16, -3), (.27, 3), (.38, 0), (.50, -3), (.63, 3), (.77, 0), (.90, -3)), ramps=((.11, -3), (.345, 3), (.70, 0)), items=(.08, .21, .32, .45, .57, .73, .86)),
    # lake: centre x and y, radii, water level
    frost=dict(pts=[(0, 0, 3), (150, 0, 3), (280, -30, 5), (370, -10, 9), (415, 80, 15), (370, 175, 21), (260, 195, 26), (180, 260, 31), (215, 360, 35), (330, 405, 36), (455, 390, 32),
                    (550, 320, 26), (640, 260, 18), (720, 170, 10), (735, 60, 4), (700, -50, 2.6), (610, -130, 2.6), (490, -160, 3), (370, -170, 4), (250, -150, 6), (130, -180, 9),
                    (0, -190, 11), (-120, -150, 9), (-160, -60, 5), (-100, -5, 3)],
               width=13.0, verge=(1.8, 1.8), start=(50, 0), hill=150, hill_start=16, rise=210, side=17, margin=400, cell=4.5, barrier='bank', lake=(565, 45, 118, 112, 1.1), kerb=None,
               boosts=((.05, 0), (.17, 3), (.29, -3), (.41, 0), (.53, 3), (.66, -3), (.79, 3), (.92, 0)), ramps=((.23, 0), (.47, -2), (.735, 2)), items=(.09, .21, .35, .49, .61, .75, .88)),
    # A marble causeway on rock pillars above a sea of clouds.
    heaven=dict(pts=[(0, 0, 18), (160, 0, 18), (300, 30, 20), (390, 120, 24), (380, 240, 29), (280, 300, 33), (170, 270, 36), (80, 320, 38), (90, 430, 38), (200, 490, 35), (340, 500, 31),
                     (470, 440, 27), (560, 330, 23), (600, 190, 20), (590, 50, 18), (520, -70, 16), (390, -130, 14), (240, -120, 14), (110, -170, 15), (-30, -180, 17), (-130, -110, 18), (-110, -20, 18)],
                width=16.0, verge=(3.0, 3.0), start=(70, 0), margin=330, cell=4.5, barrier='balustrade', kerb='Gold', seas=(('Clouds', 2, 0, 0),), floor=-15, isle=95, fall=30,
                towns=((-.05, .06), (.42, .50), (.70, .75)),
                boosts=((.06, 0), (.17, 3), (.29, -3), (.41, 0), (.53, 3), (.65, -3), (.78, 3), (.91, 0)), ramps=((.23, 0), (.575, 2.5), (.84, -2.5)), items=(.09, .20, .33, .47, .60, .73, .87)),
    # Up and down between the cones of a lava field.
    hell=dict(pts=[(0, 0, 6), (170, 0, 5), (290, -50, 5), (410, -30, 8), (450, 80, 14), (370, 160, 20), (250, 140, 24), (160, 200, 22), (200, 310, 16), (320, 330, 11), (440, 290, 8), (560, 330, 6),
                   (590, 450, 6), (490, 540, 8), (340, 520, 13), (200, 480, 18), (80, 520, 22), (-40, 450, 20), (-30, 320, 14), (40, 220, 10), (-20, 130, 7), (-130, 110, 5), (-170, 30, 5), (-90, -10, 5)],
              width=15.0, verge=(2.6, 2.6), start=(60, 0), margin=320, cell=4.0, barrier='rocks', kerb=None, seas=(('Lava', 0, 0, 0),), floor=-5, isle=90, fall=13, towns=((-.04, .04),), lamps=8,
              boosts=((.05, 3), (.17, -3), (.30, 3), (.42, 0), (.55, -3), (.67, 3), (.79, 0), (.92, -3)), ramps=((.26, 2.5), (.50, -2.5), (.74, 0)), items=(.08, .21, .35, .47, .61, .72, .87)),
    # From the graveyard in the middle up to the clouds in the west, then down to the lava in the east.
    afterlife=dict(pts=[(0, 0, 9), (-150, 0, 11), (-290, 30, 17), (-400, 110, 24), (-420, 230, 31), (-330, 310, 35), (-210, 280, 33), (-120, 340, 27), (-60, 440, 20), (60, 470, 15), (170, 400, 11), (150, 280, 9),
                        (230, 190, 6), (360, 230, 5), (460, 330, 5), (570, 290, 5), (600, 160, 5), (520, 50, 6), (390, 30, 7), (270, -20, 8), (130, -10, 9)],
                   width=15.0, verge=(2.6, 2.6), start=(-40, 0), hill=30, hill_start=40, rise=200, side=5, margin=320, cell=4.5, barrier='wall', kerb=None, lamps=8, floor=-9, isle=70, fall=22, land=(-110, 215),
                   seas=(('Clouds', 3, -1, 110), ('Lava', 0, 1, 190)), towns=((-.05, .05), (.40, .47)),
                   boosts=((.06, 0), (.17, 3), (.29, -3), (.42, 0), (.54, 3), (.66, -3), (.78, 3), (.91, 0)), ramps=((.22, 0), (.485, 2.5), (.83, -2.5)), items=(.09, .20, .33, .46, .58, .72, .87)))

C = {**DEFAULT, **TRACKS[track]}
bowl = track == 'bowl'
WIDTH, VERGE = C['width'], C['verge']
MARGIN, CELL = C['margin'], C['cell']
pts = np.array(C['pts'], float)


def roll_smooth(a, n):
    k = np.hanning(2 * n + 3)[1:-1]
    k /= k.sum()
    pad = np.concatenate([a[-n:], a, a[:n]])
    if a.ndim == 1:
        return np.convolve(pad, k, 'valid')
    return np.stack([np.convolve(pad[:, i], k, 'valid') for i in range(a.shape[1])], 1)


def catmull(p, per=40):
    out = []
    for i in range(len(p)):
        a, b, c, d = (p[(i + k) % len(p)] for k in (-1, 0, 1, 2))
        t0, t1, t2, t3 = np.cumsum([0] + [max(np.linalg.norm(v - u), 1e-3) ** .5 for u, v in ((a, b), (b, c), (c, d))])
        for t in np.linspace(t1, t2, per, endpoint=False):
            A1 = (t1 - t) / (t1 - t0) * a + (t - t0) / (t1 - t0) * b
            A2 = (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c
            A3 = (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
            B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
            B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
            out.append((t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2)
    return np.array(out)


def resample(p, step):
    q = np.vstack([p, p[:1]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n = int(round(s[-1] / step))
    u = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(u, s, q[:, i]) for i in range(3)], 1), s[-1] / n


line, _ = resample(catmull(pts), STEP)
line = roll_smooth(line, C['smooth'])
line, DS = resample(line, STEP)
start = int(np.argmin(np.hypot(line[:, 0] - C['start'][0], line[:, 1] - C['start'][1])))
line = np.roll(line, -start, axis=0)
N = len(line)
fwd = np.roll(line, -1, 0) - np.roll(line, 1, 0)
flat = fwd[:, :2] / np.linalg.norm(fwd[:, :2], axis=1, keepdims=True)
right2 = np.stack([flat[:, 1], -flat[:, 0]], 1)
head = np.unwrap(np.arctan2(flat[:, 1], flat[:, 0]))
curv = (np.roll(head, -1) - np.roll(head, 1))
curv = roll_smooth((curv + np.pi) % (2 * np.pi) - np.pi, 4) / (2 * DS)   # positive = left turn
if bowl:
    bank = np.radians(7 + 11 * np.clip(curv * 150, 0, 1))                    # right side raised
    bank = roll_smooth(bank, 14)
    line[:, 2] += np.sin(bank) * WIDTH / 2
else:
    bank = roll_smooth(np.radians(np.clip(curv * 520, -7, 7)), 8)
right = np.concatenate([right2 * np.cos(bank)[:, None], np.sin(bank)[:, None]], 1)
fwd = fwd / np.linalg.norm(fwd, axis=1, keepdims=True)
up = np.cross(right, fwd)
up /= np.linalg.norm(up, axis=1, keepdims=True)
print('LEN', round(N * DS), 'samples', N, 'min radius', round(1 / np.abs(curv).max(), 1))

# Racing line: relax towards minimum curvature inside the road.
off = np.zeros(N)
lim = WIDTH / 2 - 2.6
for _ in range(1500):
    p = line[:, :2] + right2 * off[:, None]
    mid = (np.roll(p, 6, 0) + np.roll(p, -6, 0)) / 2
    off = np.clip(off + .35 * ((mid - p) * right2).sum(1), -lim, lim)
    if _ % 50 == 0:
        off = roll_smooth(off, 3)
if bowl:
    off = np.clip(off, -lim, lim * .6)
off = roll_smooth(off, 4)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
exports = []


def mesh(name, material, v, f, uv, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], f)
    layer = me.uv_layers.new(name='UVMap')
    loops = np.empty(len(me.loops), int)
    me.loops.foreach_get('vertex_index', loops)
    layer.data.foreach_set('uv', np.asarray(uv, 'f')[loops].ravel())
    me.materials.append(bpy.data.materials.get(material) or bpy.data.materials.new(material))
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    exports.append(o)
    return o


def refine(a):
    """Catmull-Rom between the lap samples, SUB rows per sample, closed with a copy of the first row."""
    a0, a1, a2, a3 = (np.roll(a, s, 0)[:, None] for s in (1, 0, -1, -2))
    t = np.arange(SUB)[None, :, None] / SUB
    f = .5 * (2 * a1 + (a2 - a0) * t + (2 * a0 - 5 * a1 + 4 * a2 - a3) * t ** 2 + (3 * a1 - a0 - 3 * a2 + a3) * t ** 3)
    f = f.reshape(-1, 3)
    return np.vstack([f, f[:1]])

FLINE, FRIGHT, FUP = refine(line), refine(right), refine(up)

def ribbon(name, material, profile, chunk, uvscale=(1, 1), mask=None, smooth=True, rough=0):
    """Sweep profile [(lateral, height, u)] round the lap. Split into chunks so Unity can cull them. rough: height of random lumps."""
    pr = np.array(profile)
    m = len(pr)
    rows = FLINE[:, None] + FRIGHT[:, None] * pr[None, :, 0:1] + FUP[:, None] * pr[None, :, 1:2]
    if rough:
        rows[..., 2] += np.array([[rough * noise.fractal(Vector(p) * .45, .8, 2, 4) for p in r] for r in rows[:-1]] + [[0] * m])
        rows[-1] = rows[0]
    uvs = np.stack(np.broadcast_arrays(pr[None, :, 2] * uvscale[0], (np.arange(len(FLINE)) * DS / SUB * uvscale[1])[:, None]), -1)
    for c in range(0, N, chunk):
        e = min(c + chunk, N)
        r = slice(c * SUB, e * SUB + 1)
        f = [(a * m + b, a * m + b + 1, (a + 1) * m + b + 1, (a + 1) * m + b)
             for a in range((e - c) * SUB) if mask is None or mask[c + a // SUB] for b in range(m - 1)]
        if f:
            mesh(f'{name}_{c // chunk:02d}', material, rows[r].reshape(-1, 3), f, uvs[r].reshape(-1, 2), smooth)

def rounded(p, r, n=5):
    """Replaces each inner corner of a 2D outline with an arc-like curve of n points."""
    p = [np.array(q, float) for q in p]
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        k = min(r, np.linalg.norm(a - b) / 2.1, np.linalg.norm(c - b) / 2.1)
        s, e = b + (a - b) / np.linalg.norm(a - b) * k, b + (c - b) / np.linalg.norm(c - b) * k
        out += [(1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e for t in np.linspace(0, 1, n)]
    return out + [p[-1]]

W = WIDTH / 2
CH = 40
flat3 = np.concatenate([flat, np.zeros((N, 1))], 1)
# Every cross-section runs left to right, which gives upward-facing normals.
ribbon('Road', 'Road', [(x, 0, x) for x in np.linspace(-W, W, 17)], CH)
corner = np.abs(curv) > (1 / 400 if bowl else 1 / 120)
corner = roll_smooth(corner.astype(float), 6) > .25
KW, KH = (1.1, .06) if bowl else (1.3, .09)
hump = [(KW * u, KH * math.sin(math.pi * u) ** .7 - .02 * (1 - u) + .015 * u, u) for u in np.linspace(0, 1, 11)]      # outer edge first
if C['kerb']:
    ribbon('KerbL', C['kerb'], [(-W - KW + x, h, u) for x, h, u in hump], CH, (1, .25), corner)
if C['kerb'] and not bowl:
    ribbon('KerbR', C['kerb'], [(W + KW - x, h, 1 - u) for x, h, u in reversed(hump)], CH, (1, .25), corner)
L, R = W + VERGE[0], W + VERGE[1]
ribbon('VergeL', 'Verge', [(-L - 5, -3.5, -5), (-L - 1.2, -.05, -1.2), (-L, -.03, 0), (-W + .02, -.03, VERGE[0])], CH, (.25, .25))
ribbon('VergeR', 'Apron' if bowl else 'Verge', [(W - .02, -.03, 0), (R, -.03, VERGE[1]), (R + 1.2, -.05, VERGE[1] + 1.2), (R + 5, -3.5, VERGE[1] + 5)], CH, (.25, .25))


def wall(name, side, at, height, material='Concrete'):
    b, t = .32, .12
    p = [(-b, 0), (-b, .1), (-t - .05, .34), (-t, height), (t, height), (t + .05, .34), (b, .1), (b, 0)]
    p = rounded(p, .05)
    d = np.concatenate([[0], np.cumsum([math.dist(p[i], p[i + 1]) for i in range(len(p) - 1)])])
    ribbon(name, material, [(side * at + x, h - .03, u) for (x, h), u in zip(p, d)], CH, (.5, .5))


if bowl:
    wall('WallR', 1, R, 1.15)
    wall('WallL', -1, L, .9)
    ribbon('FenceR', 'Fence', [(R + .05, 1.1, 0), (R + .05, 4.6, 3.5), (R - .7, 5.4, 4.6)], CH, (1, 1))
elif C['barrier'] == 'wall':
    wall('WallR', 1, R, .95)
    wall('WallL', -1, L, .95)
elif C['barrier'] == 'painted':
    wall('WallR', 1, R, .62, 'KerbBlack')
    wall('WallL', -1, L, .62, 'KerbBlack')
elif C['barrier'] in ('bank', 'rocks'):       # ploughed snow, or lava pushed aside
    for tag, s, at in (('L', -1, L), ('R', 1, R)):
        p = rounded([(0, -.05), (.35, .5), (1.0, .95), (2.0, .85), (3.2, .3), (5.0, -.9)], .6)
        ribbon(f'WallBank{tag}', 'Verge' if C['barrier'] == 'bank' else 'Cliff', [(s * (at + x), h, x) for x, h in (p if s > 0 else p[::-1])], CH, rough=.42)
elif C['barrier'] == 'balustrade':       # the balusters between these two stone rails are props
    for tag, s, at in (('L', -1, L), ('R', 1, R)):
        for part, low, high, b in (('Foot', -.1, .16, .2), ('Top', .92, 1.1, .19)):
            p = rounded([(-b, low), (-b, high), (b, high), (b, low), (-b, low)], .04, 4)
            ribbon(f'Rail{part}{tag}', 'Marble', [(s * at + x, h, k * .06) for k, (x, h) in enumerate(p)], CH, (1, .25))
else:
    post = 'Rail' if C['barrier'] == 'rail' else 'Timber'
    for tag, s, at in (('L', -1, L), ('R', 1, R)):
        if post == 'Rail':
            beam = [(.035 * (1 - math.cos(4 * math.pi * u)), .42 + .36 * u, u) for u in np.linspace(0, 1, 21)]
            ribbon(f'Rail{tag}', 'Rail', [(s * (at - x), h, u) for x, h, u in beam], CH, (1, .25))
        else:
            for k, h in enumerate((.28, .66)):
                plank = rounded([(.045, 0), (.045, .22), (-.02, .22), (-.02, 0), (.045, 0)], .015, 4)
                ribbon(f'RailPlank{k}{tag}', 'Timber', [(s * (at - x), h + y, .1 + k * .3 + y) for x, y in plank], CH, (1, .3))
        for c in range(0, N, CH):      # round posts behind the beam
            v, f, uv = [], [], []
            for i in range(c, min(c + CH, N)):
                o = len(v)
                for h in (-.6, .74, .76):
                    r = .05 if h > .75 else .065
                    v += [line[i] + right[i] * (s * (at + .07) + r * math.cos(q)) + flat3[i] * r * math.sin(q) + up[i] * h for q in np.linspace(0, 2 * math.pi, 14, endpoint=False)]
                    uv += [(q / 14, h) for q in range(14)]
                f += [(o + 14 * k + q, o + 14 * k + (q + 1) % 14, o + 14 * (k + 1) + (q + 1) % 14, o + 14 * (k + 1) + q) for k in (0, 1) for q in range(14)]
                f.append(tuple(range(o + 28, o + 42)))
            mesh(f'RailPost{tag}_{c // CH:02d}', post, v, f, uv)

# Terrain: follows the road near the track, then rises into noise hills.
lo, hi = line.min(0) - MARGIN, line.max(0) + MARGIN
gx, gy = np.arange(lo[0], hi[0] + CELL, CELL), np.arange(lo[1], hi[1] + CELL, CELL)
X, Y = np.meshgrid(gx, gy)
P = np.stack([X.ravel(), Y.ravel()], 1)
near, dist = np.empty(len(P), int), np.empty(len(P))
base_far = np.empty(len(P))
for c in range(0, len(P), 2000):
    d = np.hypot(P[c:c + 2000, None, 0] - line[None, :, 0], P[c:c + 2000, None, 1] - line[None, :, 1])
    near[c:c + 2000], dist[c:c + 2000] = d.argmin(1), d.min(1)
    w = 1 / (d + 20) ** 3
    base_far[c:c + 2000] = (w * line[None, :, 2]).sum(1) / w.sum(1)
lat = ((P - line[near, :2]) * right2[near]).sum(1)
edge = np.where(lat > 0, R, L)
road_z = line[near, 2] + np.clip(lat, -L, R) * np.tan(bank[near])
level = np.zeros(N)                                # extra flat ground beside the road, for buildings
for a, b in C['towns']:
    level[np.arange(int(a * N), int(b * N)) % N] = 26
level = roll_smooth(level, 10)
dist = dist - level[near] * (dist > edge)
t = np.clip((dist - edge - 2) / C['fall'], 0, 1)
t = t * t * (3 - 2 * t)
n = np.array([noise.fractal(Vector((x * .0042, y * .0042, 3.1)), 1.0, 2.0, 8) for x, y in P])
fine = np.array([noise.fractal(Vector((x * .03, y * .03, 9.0)), .8, 2.0, 5) for x, y in P])
rise = np.clip((dist - edge - C['hill_start']) / C['rise'], 0, 1.6)
hills = C['hill'] * rise ** 1.25 * (.55 + .75 * n) + fine * 2.2 * np.clip(rise * 6, 0, 1)
if C['side']:   # one side climbs, the other drops, so parts of the lap run along a cliff
    hills += C['side'] * np.clip((dist - edge - 5) / 34, 0, 1) * np.clip(n * 2.2, -1, 1)
if track == 'canyon':  # flat shelves with steep steps between them
    step = 17 * (1 + .25 * fine)
    k = np.maximum(hills, 0) / step
    hills = np.where(hills > 0, step * (np.floor(k) + np.clip((k % 1 - .62) / .3, 0, 1) ** 1.5) + hills * .12, hills)
if track in ('precinct', 'senja'):
    hills = hills * 0
if C['lake']:
    cx, cy, rx, ry, LEVEL = C['lake']
    shore = np.hypot((P[:, 0] - cx) / rx, (P[:, 1] - cy) / ry) + .1 * n
    hills *= np.clip((shore - 1.0) / .9, 0, 1)
if C['water']:         # shallow water at height 0 with low islands
    base_far = -1.5 + 2.6 * np.clip(n + .1, -.4, .8) + fine * .5
if C['seas']:
    sunk = C['floor'] + C['isle'] * np.clip(n - .1, 0, 1) ** 1.2 * np.clip((dist - edge - 24) / 70, 0, 1) + fine * 3
    a, b = C['land'] or (0, 0)
    k = np.clip(np.minimum(P[:, 0] - a, b - P[:, 0]) / 70, 0, 1) if C['land'] else np.zeros(len(P))
    base_far, hills = sunk * (1 - k) + (base_far + hills) * k, 0
Z = (road_z - .75) * (1 - t) + (base_far + hills - .75) * t
if bowl:
    inside = lat < 0
    Z = np.where(inside, np.minimum(Z, road_z - .75) * (1 - t) + (-1.0 + .5 * fine) * t, Z)
if C['lake']:
    k = np.clip((1.16 - shore) / .3, 0, 1)
    k = k * k * (3 - 2 * k) * np.clip((dist - edge - 3) / 9, 0, 1)
    Z = Z * (1 - k) + (LEVEL - 3) * k
NY, NX = X.shape
TC = 68


def ground(x, y):
    i, j = (x - gx[0]) / CELL, (y - gy[0]) / CELL
    a, b = int(np.clip(i, 0, NX - 2)), int(np.clip(j, 0, NY - 2))
    u, v = i - a, j - b
    z = Z.reshape(NY, NX)
    return float((z[b, a] * (1 - u) + z[b, a + 1] * u) * (1 - v) + (z[b + 1, a] * (1 - u) + z[b + 1, a + 1] * u) * v)


ZG = Z.reshape(NY, NX)
grid_n = np.stack([-np.gradient(ZG, CELL, axis=1), -np.gradient(ZG, CELL, axis=0), np.ones_like(ZG)], -1)
grid_n /= np.linalg.norm(grid_n, axis=-1, keepdims=True)
for r in range(0, NY - 1, TC):
    for c in range(0, NX - 1, TC):
        r2, c2 = min(r + TC, NY - 1), min(c + TC, NX - 1)
        sub = np.stack([X[r:r2 + 1, c:c2 + 1], Y[r:r2 + 1, c:c2 + 1], ZG[r:r2 + 1, c:c2 + 1]], -1)
        w = c2 - c + 1
        f = [(a * w + b, a * w + b + 1, (a + 1) * w + b + 1, (a + 1) * w + b) for a in range(r2 - r) for b in range(c2 - c)]
        o = mesh(f'Terrain_{r // TC:02d}_{c // TC:02d}', 'Terrain', sub.reshape(-1, 3), f, sub[..., :2].reshape(-1, 2) / 4)
        o.data.normals_split_custom_set_from_vertices(grid_n[r:r2 + 1, c:c2 + 1].reshape(-1, 3).tolist())

if C['water']:
    wx, wy = np.linspace(gx[0] + 2, gx[-1] - 2, 13), np.linspace(gy[0] + 2, gy[-1] - 2, 13)
    mesh('Water', 'Water', [(x, y, 0) for y in wy for x in wx], [(a * 13 + b, a * 13 + b + 1, (a + 1) * 13 + b + 1, (a + 1) * 13 + b) for a in range(12) for b in range(12)],
         [(x / 4, y / 4) for y in wy for x in wx])

for material, height, side, border in C['seas']:
    # Runs on far past the map, where the fog takes over. u: height above the ground, which the shaders fade or glow by at the shore.
    cell, far = 10 if material == 'Clouds' else 6, np.array([60, 160, 400, 900, 1900])
    sx, sy = (np.concatenate([g[0] - far[::-1], np.arange(g[0], g[-1], cell), g[-1] + far]) for g in (gx, gy))
    GX, GY = np.meshgrid(sx, sy)
    i, j = np.clip((GX - gx[0]) / CELL, 0, NX - 1.001), np.clip((GY - gy[0]) / CELL, 0, NY - 1.001)
    a, b, u, v = i.astype(int), j.astype(int), i % 1, j % 1
    under = (ZG[b, a] * (1 - u) + ZG[b, a + 1] * u) * (1 - v) + (ZG[b + 1, a] * (1 - u) + ZG[b + 1, a + 1] * u) * v
    beyond = (GX < gx[0]) | (GX > gx[-1]) | (GY < gy[0]) | (GY > gy[-1])
    under = np.where(beyond, height - 20, under)
    top = np.full(GX.shape, float(height))
    if material == 'Clouds':
        billow = lambda size, seed: np.array([[1 - abs(noise.noise(Vector((x / size, y / size, seed)))) * 2 for x in sx] for y in sy])
        top += 7 * billow(95, 2.0) ** 2 + 5 * billow(38, 7.0) - 4
    depth = top - under
    if side:
        depth = np.minimum(depth, np.where(beyond, side * GX - side * sum(C['land']) / 2 + 12, side * GX - border) / 6)
    w = len(sx)
    f = [(q * w + p, q * w + p + 1, (q + 1) * w + p + 1, (q + 1) * w + p) for q in range(len(sy) - 1) for p in range(w - 1) if depth[q:q + 2, p:p + 2].max() > -1]
    v = np.stack([GX, GY, top], -1).reshape(-1, 3)
    used, index = np.unique(np.array(f), return_inverse=True)
    mesh(f'Sea{material}', material, v[used], index.reshape(-1, 4).tolist(), np.stack([depth, depth * 0], -1).reshape(-1, 2)[used])

if C['lake']:
    a, r = np.meshgrid(np.linspace(0, 2 * math.pi, 49), np.linspace(0, 1.3, 9))
    v = np.stack([cx + rx * r * np.cos(a), cy + ry * r * np.sin(a), np.full(r.shape, LEVEL)], -1).reshape(-1, 3)
    mesh('Lake', 'Ice', v, [(j * 49 + i, (j + 1) * 49 + i, (j + 1) * 49 + i + 1, j * 49 + i + 1) for j in range(8) for i in range(48)], v[:, :2] / 4)


def prism(name, material, outline, a, b, e1, e2):
    """Extrudes a closed counter-clockwise outline from a to b with hard edges and both ends capped."""
    a, b, e1, e2 = (np.array(q, float) for q in (a, b, e1, e2))
    rim = np.array([e1 * x + e2 * y for x, y in outline])
    k, along = len(rim), np.linalg.norm(b - a)
    v, f, uv, u = [], [], [], 0
    for i in range(k):
        p, q = rim[i], rim[(i + 1) % k]
        w = np.linalg.norm(q - p)
        f.append((len(v), len(v) + 1, len(v) + 2, len(v) + 3))
        v += [a + p, a + q, b + q, b + p]
        uv += [(0, u * .3), (0, (u + w) * .3), (along * .3, (u + w) * .3), (along * .3, u * .3)]
        u += w
    for end, order in ((a, range(k - 1, -1, -1)), (b, range(k))):
        f.append(tuple(range(len(v), len(v) + k)))
        v += [end + rim[i] for i in order]
        uv += [(outline[i][0] * .3, outline[i][1] * .3) for i in order]
    mesh(name, material, v, f, uv, False)


# Everything below is written in Unity space: Blender (x, y, z) becomes (-x, z, -y).
U = lambda p: [round(float(-p[0]), 3), round(float(p[2]), 3), round(float(-p[1]), 3)]
place = []


def prop(kind, pos, facing, scale=1.0, **kw):
    place.append(dict(kind=kind, pos=U(pos), fwd=U(facing), up=U(kw.pop('up', (0, 0, 1))), scale=round(float(scale), 3), variant=int(kw.pop('variant', 0))))


def beside(i, lateral, h=0.0):
    i %= N
    return line[i] + np.append(right2[i], 0) * lateral + np.array([0, 0, h])


def on_ground(p):
    return np.array([p[0], p[1], ground(p[0], p[1])])


R3 = lambda i: np.append(right2[i % N], 0)


# Scenery helpers for the character tracks. Footprints are (width, depth) with the front facing the road.
HOUSES = [(11.5, 13.2), (11.8, 10.6), (22.7, 19.8), (12.1, 10.7), (11.9, 8.6), (15.7, 13.1), (11.2, 11.3)]
BLOCKS = [(10, 18.1), (8.2, 14.8), (11.4, 20.5), (29.2, 21.6), (31.2, 31.2), (37.8, 15)]
taken = []


def footprint(p, face, size):
    f = np.array(face[:2], float) / np.hypot(*face[:2])
    side = np.array([f[1], -f[0]])
    return np.array([p[:2] + side * a * size[0] / 2 + f * b * size[1] / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def fits(q):
    """True when the footprint clears the road, the map edge and everything placed before."""
    rim = np.concatenate([q, (q + np.roll(q, 1, 0)) / 2, [q.mean(0)]])
    if np.hypot(rim[:, None, 0] - line[None, :, 0], rim[:, None, 1] - line[None, :, 1]).min() < max(L, R) + 1.0:
        return False
    if (q.min(0) < (gx[0] + 6, gy[0] + 6)).any() or (q.max(0) > (gx[-1] - 6, gy[-1] - 6)).any():
        return False
    mid, reach = q.mean(0), math.dist(q[0], q[2]) / 2
    for o in taken:
        apart = math.dist(o.mean(0), mid) > math.dist(o[0], o[2]) / 2 + reach
        if apart:
            continue
        for poly in (q, o):
            for e in np.roll(poly, -1, 0) - poly:
                axis = np.array([-e[1], e[0]])
                a, b = q @ axis, o @ axis
                apart |= bool(a.max() <= b.min() or b.max() <= a.min())
        if not apart:
            return False
    return True


def build(kind, variant, size, i, side, setback, turn=0.0, scale=1.0, drop=0.0, z=None):
    """Places one prop beside sample i with its front to the road. Returns whether it fitted."""
    a = math.radians(turn)
    f = -R3(i) * side
    face = (f[0] * math.cos(a) - f[1] * math.sin(a), f[0] * math.sin(a) + f[1] * math.cos(a), 0)
    size = np.array(size) * scale
    p = beside(i, side * ((R if side > 0 else L) + setback + size[1] / 2))
    q = footprint(p, face, size)
    if not fits(q):
        return False
    taken.append(q)
    p[2] = (min(ground(*c) for c in q) if z is None else z) - drop
    prop(kind, p, face, scale, variant=variant)
    return True


def street(plots, a, b, setback, gap, sides=(-1, 1)):
    """Rows of buildings between two points of the lap. plots: (kind, variant, size)."""
    for side in sides:
        i, last = a * N, -1
        while i < b * N:
            order = [int(v) for v in rng.permutation(len(plots)) if v != last or len(plots) == 1]
            j = int(i)
            v = next((v for v in order if build(*plots[v], j + int(plots[v][2][0] / 2 / DS), side, setback)), None)
            i += (plots[v][2][0] + gap) / DS if v is not None else 1
            last = v if v is not None else last


def skyline(plots, far):
    """Towers on a loose grid wherever the road is at least far metres away. plots: (kind, variants, size)."""
    for x in np.arange(gx[0] + 30, gx[-1] - 30, 84):
        for y in np.arange(gy[0] + 30, gy[-1] - 30, 84):
            kind, variants, size = plots[rng.integers(len(plots))]
            p = np.array([x + rng.uniform(-7, 7), y + rng.uniform(-7, 7), -.8])
            face = ((0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0))[rng.integers(4)]
            q = footprint(p, face, size)
            if np.hypot(line[:, 0] - x, line[:, 1] - y).min() > far and fits(q):
                taken.append(q)
                prop(kind, p, face, rng.uniform(.8, 1.25), variant=rng.integers(variants))


def landmark(kind, size, i, side, setback, variant=0, **kw):
    """Moves outward from the road until the prop fits."""
    for extra in range(0, 90, 3):
        if build(kind, variant, size, i, side, setback + extra, **kw):
            return
    print('NO ROOM', kind, i)


def scatter(kind, variants, want, start, spread, scale, sink, slope=(0, .75), clump=.0, height=None):
    made = tries = 0
    while made < want and tries < want * 25:
        tries += 1
        i, s = int(rng.integers(N)), rng.choice((-1, 1))
        k = rng.uniform(*scale)
        p = beside(i, s * (max(L, R) + start + rng.exponential(spread)))[:2]
        a = rng.random() * 2 * math.pi
        face = (math.cos(a), math.sin(a), 0)
        if noise.noise(Vector((p[0] * .012, p[1] * .012, 5))) < clump - .25 + rng.random() * .3 or not fits(footprint(p, face, (2.4 * k, 2.4 * k))):
            continue
        e, z = 3, ground(*p)
        steep = math.hypot(ground(p[0] + e, p[1]) - ground(p[0] - e, p[1]), ground(p[0], p[1] + e) - ground(p[0], p[1] - e)) / (2 * e)
        if not slope[0] <= steep <= slope[1] or height and not height[0] < z < height[1]:
            continue
        prop(kind, (p[0], p[1], z - sink * k), face, k, variant=rng.integers(variants))
        made += 1
    print('SCATTER', kind, made)


def corners(boards=48):
    """Arrow boards on tight corners and sponsor boards on the straights."""
    k = 0
    for i in range(30, N - 12, 5):
        if abs(curv[i]) > 1 / 90:
            s = 1 if curv[i] > 0 else -1
            prop('Chevron', beside(i, s * ((R if s > 0 else L) + .9)), -np.append(flat[i], 0), 1.0, variant=int(curv[i] < 0))
        elif boards and i % boards < 5:
            s = 1 if k % 2 else -1
            build('Billboard', k % 6, (9, 2), i, s, 3, turn=-52 * s, drop=-.6)
            k += 1


def lamps(kind, reach):
    """Matches the pools of light painted by the road shader: every C['lamps'] samples, on alternating sides."""
    for k in range(1, N // C['lamps']):
        s = 1 if k % 2 else -1
        i = k * C['lamps']
        prop(kind, beside(i, s * ((R if s > 0 else L) + reach), -.1), -R3(i) * s)


prop('Gantry', beside(3, 0, -np.sin(bank[3]) * W), flat[3].tolist() + [0], (L + R + 1) / 30)
if bowl:
    for k, i in enumerate(range(-42, 48, 7)):
        p = beside(i, R + 13); p[2] = line[i % N][2] + np.sin(bank[i % N]) * W - .8
        prop('Grandstand', p, -R3(i), 1.0, variant=k % 3)
    back = int(N * .5)
    for k, i in enumerate(range(back - 21, back + 22, 7)):
        p = beside(i, R + 13); p[2] = line[i % N][2] + np.sin(bank[i % N]) * W - .8
        prop('Grandstand', p, -R3(i), 1.0, variant=k % 3)
    for k, i in enumerate(range(-24, 30, 9)):
        prop('PitGarage', on_ground(beside(i, -W - 46)), R3(i), 1.0, variant=k)
    for i in range(0, N, 22):
        prop('LightTower', on_ground(beside(i, -W - 17)), R3(i))
    prop('BigScreen', on_ground(beside(14, -W - 34)), -np.append(flat[14], 0) * .5 + R3(14))
    prop('BigScreen', on_ground(beside(back, -W - 30)), R3(back))
    for k, i in enumerate(range(60, N - 40, 9)):
        prop('Billboard', beside(i, R + 3.2, np.sin(bank[i]) * W + .6), -R3(i), 1.0, variant=k % 6)
elif track == 'ridge':
    for k, i in enumerate((-16, -9, 9, 16)):
        prop('Grandstand', on_ground(beside(i, R + 15)) + [0, 0, .4], -R3(i), 1.0, variant=k % 3)
    prop('BigScreen', on_ground(beside(26, -L - 12)), -np.append(flat[26], 0) + R3(26) * .6)
    k = 0
    for i in range(30, N - 20, 6):
        if abs(curv[i]) > 1 / 110:
            s = 1 if curv[i] > 0 else -1
            prop('Chevron', beside(i, s * (R + 1.0) if s > 0 else -(L + 1.0)), -np.append(flat[i], 0), 1.0, variant=0 if curv[i] > 0 else 1)
        elif i % 36 == 0:
            s = 1 if k % 2 else -1
            prop('Billboard', on_ground(beside(i, s * (R + 5))) + [0, 0, 1.0], -np.append(flat[i], 0) * .8 - R3(i) * s * .6, 1.0, variant=k % 6)
            k += 1
    for i in range(0, N, 1):   # gallery over the fast downhill section
        if int(N * .505) <= i < int(N * .505) + 18:
            prop('Gallery', beside(i, 0, -.1), np.append(flat[i], 0), 1.0, variant=i % 2, up=(0, 0, 1))

elif track == 'lantern':
    for f in (.155, .455, .56, .83):
        prop('Torii', beside(int(N * f), 0, -.4), np.append(flat[int(N * f)], 0))
    landmark('Pagoda', (24.6, 28.8), int(N * .10), 1, 14, drop=.4)
    landmark('Pagoda', (24.6, 28.8), int(N * .47), -1, 12, scale=1.15, drop=1)
    for a, b in C['towns']:
        street([('JpHouse', v, size) for v, size in enumerate(HOUSES)], a, b, 2.2, 1.0)
    lamps('JpLamp', .7)
    for k, i in enumerate(range(12, N, 26)):
        build('JpSign', k % 2, (1.6, 1.2), i, 1 if k % 2 else -1, .9)
        build('JpPole', 0, (1.4, 1.4), i + 9, -1 if k % 2 else 1, 1.2)
    corners(0)
    scatter('MapleTree', 1, 620, 3, 26, (.75, 1.35), .1)
    scatter('Tree', 6, 700, 45, 60, (.8, 1.3), .15)
    scatter('Rock', 6, 90, 3, 40, (.6, 2.2), .3, (.2, 2))
elif track == 'clover':
    for k, i in enumerate((-15, -8, 8)):
        build('Grandstand', k % 3, (27, 13), i, 1, 7)
    for f, s, turn in ((.03, -1, 90), (.20, 1, 25), (.49, -1, 90), (.52, 1, 0), (.74, -1, 60)):
        landmark('Barn', (14.8, 24.7), int(N * f), s, 8, turn=turn)
        landmark('Tractor', (3.6, 5.8), int(N * f) + 6, s, 6, turn=turn + 70)
    for f, s in ((.07, -1), (.13, 1), (.31, -1), (.40, 1), (.58, 1), (.69, -1), (.80, 1), (.90, -1)):
        landmark('Windmill', (11.4, 11.4), int(N * f), s, 9)
    for f, s in ((.10, 1), (.35, -1), (.63, -1), (.84, 1)):        # carrot patches in planted rows
        for row in range(4):
            for col in range(7):
                build('Carrot', 0, (2.6, 2.6), int(N * f) + col * 2, s, 5 + row * 6, turn=rng.uniform(0, 360), scale=rng.uniform(.75, 1.25))
    corners()
    for i in range(20, N - 10, 3):
        if abs(curv[i]) > 1 / 150:
            build('HayBale', 0, (3.7, 2.0), i, 1 if curv[i] > 0 else -1, 1.6, turn=90)
    scatter('HayBale', 1, 130, 14, 45, (.9, 1.1), .05, (0, .25))
    scatter('Oak', 3, 520, 9, 60, (.7, 1.25), .15, clump=.12)
    scatter('Rock', 6, 60, 5, 60, (.4, 1.3), .3)
elif track == 'canyon':
    for k, i in enumerate((-15, -8, 8)):
        build('Grandstand', k % 3, (27, 13), i, 1, 7)
    for k, (i, s) in enumerate(((10, -1), (17, 1), (18, -1), (26, 1))):
        landmark('Saloon', (16, 13.1), i, s, 5, scale=(1, .9)[k % 2], drop=.2)
    for i, s in ((3, -1), (33, -1), (33, 1)):
        landmark('Cabin', (6.5, 7.7), i, s, 5)
    for f in (.215, .40, .565, .68, .845):
        i = int(N * f)
        prop('Arch', beside(i, 0, -1.5), np.append(flat[i], 0), 1.08)
    for k in range(46):
        landmark('Spire', (15, 15), int(rng.integers(40, N - 25)), (-1, 1)[k % 2], 6 + rng.exponential(30), variant=k % 3, scale=rng.uniform(.7, 1.25), drop=1.5, turn=rng.uniform(0, 360))
    corners()
    scatter('Cactus', 2, 620, 2, 38, (.6, 1.25), .05, (0, .5), -.1)
    scatter('Boulder', 3, 520, 1.5, 30, (.5, 2.6), .1, (0, 1.6), -.15)
elif track == 'precinct':
    lamps('StreetLamp', .8)
    for k, i in enumerate(range(16, N - 10, 31)):
        build('PoliceCar', 0, (6.2, 2.6), i, 1 if k % 2 else -1, .8, turn=90 + (18 if k % 3 else -160))
    street([('Block', v, size) for v, size in enumerate(BLOCKS)], 0, 1, 4.6, .3)
    skyline([('Tower', 6, (50, 50))], 48)
    for f in (.12, .52, .74):
        prop('BigScreen', beside(int(N * f), 0, 9), -np.append(flat[int(N * f)], 0), .9)
    corners(0)
elif track == 'bayou':
    for k, f in enumerate((.03, .11, .30, .36, .48, .62, .74, .90)):
        landmark(('Shack', 'Cabin')[k % 2], ((12.4, 7.5), (6.5, 7.7))[k % 2], int(N * f), (-1, 1)[k // 2 % 2], 4, z=.15)
    for k in range(34):
        landmark('Boat', (5.9, 2.3), int(rng.integers(N)), (-1, 1)[k % 2], 7 + rng.exponential(9), turn=rng.uniform(0, 360), z=.0)
    corners()
    scatter('Cypress', 2, 760, 4, 38, (.7, 1.2), .3, (0, .8), -.12)
    scatter('Rock', 6, 60, 2, 40, (.4, 1.2), .3)
elif track == 'senja':
    MID, DECK, HALF = 23.0, 9.6, 6.2                   # flyover: line it follows, height of the road on it, half its width
    ends = gx[0] + 4, gx[-1] - 4
    deck = [(-HALF, 0), (-HALF, -.5), (-HALF + 2.6, -1.5), (HALF - 2.6, -1.5), (HALF, -.5), (HALF, 0), (HALF, .95), (HALF - .28, .95), (HALF - .4, 0), (-HALF + .4, 0), (-HALF + .28, .95), (-HALF, .95)]
    head_ = [(-4.4, 0), (-4.4, -.55), (-1.3, -2.3), (1.3, -2.3), (4.4, -.55), (4.4, 0)]
    post_ = [(math.cos(q) * 1.15, math.sin(q) * .85) for q in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
    for k, x in enumerate(np.arange(ends[0], ends[1] - 32, 32)):
        prism(f'FlyoverDeck_{k:02d}', 'Concrete', deck, (x, MID, DECK), (x + 31.94, MID, DECK), (0, 1, 0), (0, 0, 1))
        if np.hypot(line[:, 0] - x, line[:, 1] - MID).min() > R + 1.6:
            prism(f'FlyoverHead_{k:02d}', 'Concrete', head_, (x - 1.1, MID, DECK - 1.5), (x + 1.1, MID, DECK - 1.5), (0, 1, 0), (0, 0, 1))
            prism(f'FlyoverPier_{k:02d}', 'Concrete', post_, (x, MID, -1), (x, MID, DECK - 3.7), (0, 1, 0), (-1, 0, 0))
    under = np.array([(ends[0], MID - HALF), (ends[1], MID - HALF), (ends[1], MID + HALF), (ends[0], MID + HALF)])
    median = (np.abs(line[:, 1] - MID) < 26) & (line[:, 0] > -85) & (line[:, 0] < 262)
    avenue = median | (np.abs(line[:, 1]) < 8) & (line[:, 0] > -290) & (line[:, 0] < 290)
    for i in range(20, N - 6, 34):
        prop('RoadSign', beside(i, 0), -np.append(flat[i], 0), (WIDTH + 2 * VERGE[0] + 2.4) / 22.8, variant=i // 34 % 2)
    for k, i in enumerate(np.flatnonzero(avenue)[6::27]):
        build('Halte', 0, (4.6, 2.0), i, 1, .7)
    taken.append(under)
    for i in range(0, N, 1):
        if median[i] and i % 3 != 2:                 # flowers on the median, right behind the painted kerb
            p = beside(i, -(L + 1.25))
            prop('Hedge', p, right2[i].tolist() + [0], rng.uniform(1.2, 1.4))
    shops = [('Kios', 0, (27.7, 7)), ('Warung', 0, (5.8, 9.6)), ('Warung', 0, (5.8, 9.6))]
    back = ~avenue
    poles = [i for i in range(4, N, 8) if back[i] and back[(i + 8) % N]]
    for i in poles:
        prop('JpPole', beside(i, -(L + .9), -.1), flat[i].tolist() + [0], .68)
        taken.append(footprint(beside(i, -(L + .9)), flat[i], (.6, .6)))
    for i in poles:                                  # three sagging wires to the next pole
        if i + 8 not in poles:
            continue
        a, b = beside(i, -(L + .9)), beside(i + 8, -(L + .9))
        for w in (-.75, 0, .75):
            p = [a + R3(i) * w + (b + R3(i + 8) * w - a - R3(i) * w) * t + np.array([0, 0, 9.3 - 3.2 * t * (1 - t)]) for t in np.linspace(0, 1, 13)]
            v = [q + d for q in p for d in (np.array([0, 0, .035]), R3(i) * .03 - [0, 0, .02], R3(i) * -.03 - [0, 0, .02])]
            mesh(f'Cable_{i}_{w}', 'Cable', v, [(j * 3 + s, j * 3 + (s + 1) % 3, j * 3 + 3 + (s + 1) % 3, j * 3 + 3 + s) for j in range(12) for s in range(3)], [(0, 0)] * len(v))
    runs = np.flatnonzero(back & ~np.roll(back, 1)), np.flatnonzero(back & ~np.roll(back, -1))
    for a in runs[0]:
        b = next((e for e in runs[1] if e >= a), N - 1)
        street(shops, a / N, b / N, 2.0, 1.4)
    street([('Flats', 0, (49, 22.4)), ('Offices', 0, (66, 32))], 0, 1, 15, 9, (1,))
    for k, f in enumerate((.12, .33, .55, .8)):
        landmark('Crane', (14, 14), int(N * f), 1, 42, turn=rng.uniform(0, 360))
    skyline([('Tower', 6, (50, 50)), ('Tower', 6, (50, 50)), ('Offices', 1, (66, 32)), ('Flats', 1, (49, 22.4))], 62)
    corners(44)
    for i in range(3, N, 4):
        if median[i]:
            prop('Jacaranda', beside(i, -(L + 3.1), -.1), (math.cos(i), math.sin(i), 0), rng.uniform(.5, .62))
        build('Jacaranda', 0, (1.6, 1.6), i + 1, 1, 2.6 if avenue[i] else 11, scale=rng.uniform(.75, 1.05), turn=rng.uniform(0, 360))
    scatter('Jacaranda', 1, 260, 14, 60, (.8, 1.3), .1)
elif track == 'frost':
    for k, i in enumerate((-15, -8, 8)):
        build('Grandstand', k % 3, (27, 13), i, 1, 9)
    for f, s in ((.06, -1), (.31, 1), (.52, 1), (.68, 1), (.85, -1)):
        landmark('Cabin', (6.5, 7.7), int(N * f), s, 9, drop=.3)
    for i in range(3, N, 5):
        for s in (-1, 1):
            prop('SnowPole', beside(i, s * ((R if s > 0 else L) + .5)), flat[i].tolist() + [0])
    corners(40)
    dry = (LEVEL + .9, 400)
    scatter('Boulder', 3, 190, 7, 34, (.7, 3.2), .25, (0, 1.6), -.15, dry)
    scatter('Rock', 6, 150, 7, 45, (.8, 2.8), .3, (.1, 2), 0, dry)
    scatter('Spruce', 3, 3000, 6, 48, (.62, 1.35), .25, (0, .95), -.12, dry)

elif track == 'heaven':
    prop('HeavenGate', beside(9, 0, -.3), -np.append(flat[9], 0))
    half = int(N * .46)
    prop('HeavenGate', beside(half, 0, -.3), -np.append(flat[half], 0))
    for f, s in ((.03, -1), (.03, 1), (-.03, -1), (.44, 1), (.48, -1), (.725, 1)):
        landmark('Temple', (20, 26), int(N * f), s, 7, drop=.2)
    for f, s in ((-.012, 1), (.46, -1), (.71, -1)):
        landmark('Fountain', (9, 9), int(N * f), s, 6)
    for a, b in C['towns']:
        for i in range(int(a * N), int(b * N), 4):
            for s in (-1, 1):
                build('Column', 0, (2, 2), i, s, 1.6)
    k = 0
    for i in range(24, N - 8, 9):                    # statues watch the outside of the bends
        s = -1 if curv[i] > 0 else 1
        k += build(('Gilded', 'Angel', 'Guardian')[k % 3], 0, (3.4, 3.4), i, s, 1.2, z=line[i][2] - .5)
    for q in range(len(FLINE) - 1):
        for s, at in ((-1, L), (1, R)):
            prop('Baluster', FLINE[q] + FRIGHT[q] * s * at + FUP[q] * .14, FRIGHT[q] * [1, 1, 0])
    corners(0)
    scatter('Jacaranda', 1, 560, 3, 26, (.55, 1.1), .1, (0, .9), 0, (3, 400))
    scatter('Rock', 6, 260, 5, 50, (.8, 3), .3, (.3, 3), 0, (-4, 400))
elif track == 'hell':
    prop('HellGate', beside(9, 0, -.3), -np.append(flat[9], 0))
    lamps('Brazier', .9)
    for k, f in enumerate((.03, .13, .24, .33, .45, .57, .69, .81, .91)):
        landmark('Demon', (6, 6), int(N * f), (-1, 1)[k % 2], 3, turn=(-25, 25)[k % 2], z=line[int(N * f)][2] - .6)
    for f, s in ((.09, 1), (.38, -1), (.63, 1), (.86, -1)):
        landmark('GoatSkull', (18, 10), int(N * f), s, 5, drop=1)
    for f in (.19, .53, .77):
        i = int(N * f)
        prop('Arch', beside(i, 0, -1.5), np.append(flat[i], 0), 1.05)
    for k in range(60):
        landmark('Spire', (15, 15), int(rng.integers(26, N - 12)), (-1, 1)[k % 2], 6 + rng.exponential(34), variant=k % 3, scale=rng.uniform(.6, 1.3), drop=2.5, turn=rng.uniform(0, 360))
    corners(0)
    scatter('LavaRock', 2, 420, 1.5, 26, (.5, 2.0), .1, (0, 1.6), -.15, (.4, 400))
    scatter('Boulder', 3, 520, 1.5, 40, (.5, 3.0), .2, (0, 2), -.15, (-1, 400))
    scatter('BareTree', 2, 260, 3, 36, (.6, 1.2), .2, (0, .8), 0, (1.5, 400))
elif track == 'afterlife':
    west, east = line[:, 0] < -190, line[:, 0] > 260
    mid = ~(west | east)
    for k in (int(np.flatnonzero(west)[4]), int(np.flatnonzero(west)[-12])):
        prop('HeavenGate', beside(k, 0, -.3), -np.append(flat[k], 0))
    k = int(np.flatnonzero(east)[4])
    prop('HellGate', beside(k, 0, -.3), -np.append(flat[k], 0))
    lamps('SoulLamp', .8)
    for f, s in ((-.02, 1), (.43, -1)):
        landmark('Sphinx', (9, 20), int(N * f), s, 6, drop=.3)
    for part, kinds, gap in ((west, (('Angel', 3.4), ('Column', 2), ('Gilded', 3.4), ('Column', 2), ('Guardian', 3.4), ('Column', 2)), 5), (east, (('Demon', 6), ('Brazier', 2), ('GoatSkull', 18), ('Brazier', 2)), 9)):
        for k, i in enumerate(np.flatnonzero(part)[8::gap]):
            kind, size = kinds[k % len(kinds)]
            build(kind, 0, (size, min(size, 10)), i, (-1, 1)[k % 2], 2, z=line[i][2] - .5)
    for i in np.flatnonzero(mid):                    # rows of graves that face the road, some of them leaning
        for s in (-1, 1):
            for row in range(4):
                if rng.random() < .55:
                    build('Grave', int(rng.integers(5)), (1.8, 1.4), int(i), s, 2.4 + row * 4.2 + rng.uniform(-.5, .5), turn=rng.uniform(-14, 14), scale=rng.uniform(.8, 1.15), drop=.05)
    for k in range(20):
        i = int(rng.choice(np.flatnonzero(east)))
        landmark('Spire', (15, 15), i, (-1, 1)[k % 2], 7 + rng.exponential(30), variant=k % 3, scale=rng.uniform(.6, 1.2), drop=2.5, turn=rng.uniform(0, 360))
    corners(0)
    scatter('BareTree', 2, 620, 5, 42, (.7, 1.35), .2, (0, .8), 0, (1.5, 400))
    scatter('Boulder', 3, 260, 3, 40, (.5, 2.4), .2, (0, 2), 0, (-1, 400))

boosts, ramps = ([(int(N * f), o) for f, o in C[k]] for k in ('boosts', 'ramps'))
items = [int(N * f) for f in C['items']]
for i, o in ramps:
    p = line[i] + right[i] * o
    prop('Ramp', p, fwd[i], 1.0, up=up[i])

# Trees and rocks by rejection sampling on the terrain.
want, tries, made = (520, 170) if bowl else (2100, 260), 0, [0, 0]
while track in ('bowl', 'ridge') and (made[0] < want[0] or made[1] < want[1]) and tries < 60000:
    tries += 1
    i = int(rng.integers(N))
    s = rng.choice((-1, 1))
    if bowl and s < 0:
        continue
    d = (55 if bowl else 7) + rng.exponential(70 if bowl else 42)
    p = beside(i, s * ((R if s > 0 else L) + d))
    if np.hypot(line[:, 0] - p[0], line[:, 1] - p[1]).min() < max(L, R) + (40 if bowl else 5):
        continue
    if not bowl and (i < 24 or i > N - 24) and s > 0 and d < 34:
        continue
    if not (gx[0] + 8 < p[0] < gx[-1] - 8 and gy[0] + 8 < p[1] < gy[-1] - 8):
        continue
    if noise.noise(Vector((p[0] * .012, p[1] * .012, 5))) < -.25 + rng.random() * .3:
        continue
    q = on_ground(p)
    e = 3
    slope = math.hypot(ground(p[0] + e, p[1]) - ground(p[0] - e, p[1]), ground(p[0], p[1] + e) - ground(p[0], p[1] - e)) / (2 * e)
    a = rng.random() * 2 * math.pi
    if slope < .75 and made[0] < want[0]:
        prop('Tree', q - [0, 0, .15], (math.cos(a), math.sin(a), 0), rng.uniform(.8, 1.35), variant=rng.integers(6)); made[0] += 1
    elif slope >= .55 and made[1] < want[1] or (made[1] < want[1] and rng.random() < .08):
        prop('Rock', q - [0, 0, .3], (math.cos(a), math.sin(a), 0), rng.uniform(.6, 2.6), variant=rng.integers(6)); made[1] += 1

data = dict(name=track, step=DS, lamps=C['lamps'], width=WIDTH, left=L, right=R, count=N,
            pos=[c for p in line for c in U(p)], rightv=[c for p in right for c in U(p)], upv=[c for p in up for c in U(p)],
            line=[round(float(o), 3) for o in off], curv=[round(float(c), 5) for c in curv],
            boosts=[dict(i=i, o=o) for i, o in boosts], items=items, props=place)
json.dump(data, open(f'{OUT}/{track}_data.json', 'w'))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=f'{OUT}/{track}.fbx', use_selection=True, object_types={'MESH'}, bake_space_transform=True, mesh_smooth_type='OFF', path_mode='STRIP', bake_anim=False)
bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/BlenderSource/track_{track}.blend', compress=True)
print('DONE', track, 'objects', len(exports), 'tris', sum(len(q.vertices) - 2 for o in exports for q in o.data.polygons), 'props', len(place), 'trees', made)

# Overview render
scene.render.engine = 'BLENDER_WORKBENCH'
colors = dict(Road=(.12, .12, .13, 1), Kerb=(.8, .1, .1, 1), Verge=(.3, .4, .15, 1), Apron=(.3, .3, .32, 1), Terrain=(.25, .38, .15, 1), Concrete=(.7, .7, .7, 1), Rail=(.8, .8, .85, 1), Fence=(.5, .5, .5, 1), Timber=(.4, .28, .16, 1), Water=(.1, .25, .3, 1), Ice=(.6, .8, .95, 1), KerbBlack=(.2, .2, .2, 1), Cable=(.02, .02, .02, 1), Clouds=(.9, .92, 1, 1), Lava=(1, .35, .05, 1), Marble=(.85, .8, .7, 1), Gold=(.9, .65, .2, 1), Cliff=(.3, .28, .28, 1))
for m in bpy.data.materials:
    m.diffuse_color = colors.get(m.name, (1, 0, 1, 1))
scene.display.shading.light, scene.display.shading.color_type, scene.display.shading.show_cavity = 'STUDIO', 'MATERIAL', True
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); scene.collection.objects.link(cam); scene.camera = cam
cam.data.clip_end = 5000; cam.data.lens = 35
c = line.mean(0)
for tag, off_v in (('top', (0, -900, 900)), ('drive', None)):
    if off_v:
        cam.location = Vector(c) + Vector(off_v); aim = Vector(c)
    else:
        i = 8 if bowl else int(N * .30)
        cam.location = Vector(line[i]) + Vector((0, 0, 4)); aim = Vector(line[(i + 14) % N])
    cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.render.filepath = f'/private/tmp/claude-501/s/276685958384/scratchpad/shots/{track}_{tag}.png'
    bpy.ops.render.render(write_still=True)
