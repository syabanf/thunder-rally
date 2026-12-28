"""Trackside props, modelled here, plus pines from the Sketchfab pack. Front of each prop faces -Y (Unity +Z)."""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Matrix, Vector, noise
ROOT = '/Users/syabanf/Documents/works/3d-cart'
OUT = f'{ROOT}/ThunderRally/Assets/Art/Track/Props'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
rng = np.random.default_rng(3)
RED, BLUE, GOLD, WHITE, GREEN, PURPLE, ORANGE, DARK, GREY, LIGHT, SLATE, SKIN1, SKIN2, SKIN3, MAROON, STEEL = range(16)


class Builder:
    def __init__(self, name):
        self.name, self.bm = name, bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.mats = []

    def mat(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def tint(self, f, color):
        """Points a face at one palette swatch."""
        r, c = divmod(color, 4)
        for l in f.loops:
            l[self.uv].uv = (c / 4 + .125, r / 4 + .125)

    def quad(self, pts, material='Palette', color=GREY, uvs=None):
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        f.material_index = self.mat(material)
        r, c = divmod(color, 4)
        for k, l in enumerate(f.loops):
            l[self.uv].uv = uvs[k] if uvs else (c / 4 + .125, r / 4 + .125)
        return f

    def box(self, c, s, color=GREY, material='Palette', rot=0.0, scale_uv=.5):
        """Box with rounded edges."""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1)
        bmesh.ops.scale(t, vec=s, verts=t.verts)
        bmesh.ops.bevel(t, geom=t.edges[:], offset=min(.05, min(s) * .22), segments=3, profile=.5, affect='EDGES')
        t.normal_update()
        idx, (r0, c0), turn = self.mat(material), divmod(color, 4), Matrix.Rotation(rot, 3, 'Z')
        new = {v: self.bm.verts.new(Vector(c) + turn @ v.co) for v in t.verts}
        for g in t.faces:
            f = self.bm.faces.new([new[v] for v in g.verts])
            f.material_index, f.smooth = idx, True
            n = [abs(k) for k in g.normal]
            i, j = [(1, 2), (0, 2), (0, 1)][n.index(max(n))]
            for l, v in zip(f.loops, g.verts):
                l[self.uv].uv = (c0 / 4 + .125, r0 / 4 + .125) if material == 'Palette' else ((v.co[i] + s[i] / 2) * scale_uv, (v.co[j] + s[j] / 2) * scale_uv)
        t.free()

    def beam(self, a, b, r=.06, color=STEEL, n=14, material='Palette'):
        """Round tube."""
        a, b = Vector(a), Vector(b)
        z = (b - a).normalized()
        x = z.orthogonal().normalized() * r
        y = z.cross(x)
        ring = [x * math.cos(k * 2 * math.pi / n) + y * math.sin(k * 2 * math.pi / n) for k in range(n)]
        lo, hi = ([self.bm.verts.new(p + q) for q in ring] for p in (a, b))
        idx = self.mat(material)
        for f in [self.bm.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k])) for k in range(n)] + [self.bm.faces.new(hi), self.bm.faces.new(lo[::-1])]:
            f.material_index, f.smooth = idx, len(f.verts) == 4
            self.tint(f, color)

    def ball(self, c, r, color):
        t = bmesh.new()
        bmesh.ops.create_uvsphere(t, u_segments=20, v_segments=12, radius=r)
        idx = self.mat('Palette')
        new = {v: self.bm.verts.new(Vector(c) + v.co) for v in t.verts}
        for g in t.faces:
            f = self.bm.faces.new([new[v] for v in g.verts])
            f.material_index, f.smooth = idx, True
            self.tint(f, color)
        t.free()

    def done(self):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        o = bpy.data.objects.new(self.name, me)
        scene.collection.objects.link(o)
        return o


def truss(b, a, c, size, n, color=STEEL):
    a, c = Vector(a), Vector(c)
    d = (c - a).normalized()
    u = Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((1, 0, 0))
    v = d.cross(u)
    corners = [(u * i + v * j) * size / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for q in corners:
        b.beam(a + q, c + q, .05, color)
    for k in range(n):
        p, q = a.lerp(c, k / n), a.lerp(c, (k + 1) / n)
        for m in range(4):
            b.beam(p + corners[m], q + corners[(m + 1) % 4], .028, color, 8)


def pill(b, base, rings, color, rot=0.0, n=10):
    """Smooth lathe: rings of (height, rx, ry, y offset), closed at the top."""
    key = np.array(rings, float)
    fine = np.linspace(0, len(key) - 1, len(key) * 2 - 1)
    lo = np.clip(fine.astype(int), 0, len(key) - 2)
    t = (fine - lo)[:, None]
    rings = key[lo] * (1 - t) + key[lo + 1] * t
    rings[1:-1:2, 1:3] *= 1.06      # in-between rings bulge, which rounds the profile
    idx = b.mat('Palette')
    ca, sa = math.cos(rot), math.sin(rot)
    loops = []
    for h, rx, ry, oy in rings:
        pts = [(rx * math.cos(k * 2 * math.pi / n), ry * math.sin(k * 2 * math.pi / n) + oy) for k in range(n)]
        loops.append([b.bm.verts.new((base[0] + x * ca - y * sa, base[1] + x * sa + y * ca, base[2] + h)) for x, y in pts])
    faces = [b.bm.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k])) for lo, hi in zip(loops, loops[1:]) for k in range(n)]
    faces.append(b.bm.faces.new(loops[-1]))
    for f in faces:
        f.material_index, f.smooth = idx, True
        b.tint(f, color)


def person(b, x, y, z, seated=True):
    shirt = int(rng.choice([RED, BLUE, GOLD, WHITE, GREEN, PURPLE, ORANGE, DARK, WHITE, LIGHT]))
    skin = int(rng.choice([SKIN1, SKIN2, SKIN3]))
    trousers = int(rng.choice([DARK, SLATE, STEEL]))
    r, k = rng.uniform(-.4, .4), rng.uniform(.9, 1.08)
    hip = z + (.1 if seated else .8)
    pill(b, (x, y, hip), [(0, .15, .11, 0), (.3 * k, .18, .12, 0), (.46 * k, .21, .11, 0), (.54 * k, .08, .07, 0)], shirt, r)
    head = hip + .55 * k
    pill(b, (x, y - .02, head), [(0, .05, .05, 0), (.07, .09, .1, 0), (.17, .095, .11, 0), (.25, .05, .06, 0)], skin, r)
    pill(b, (x, y, head), [(.15, .105, .115, 0), (.24, .08, .09, 0), (.275, .02, .03, 0)], int(rng.choice([DARK, SKIN3, RED, BLUE, SKIN3, GOLD])), r)
    if seated:
        for s in (-1, 1):
            b.beam((x + s * .08, y, hip + .08), (x + s * .1, y - .42, hip + .1), .07, trousers, 7)
    else:
        for s in (-1, 1):
            b.beam((x + s * .08, y, hip + .05), (x + s * .09, y, hip - .8), .07, trousers, 7)
    up = not seated and rng.random() < .7
    for s in (-1, 1):
        b.beam((x + s * .19, y, hip + .46 * k), (x + s * .33, y - .08, hip + .95 * k) if up else (x + s * .2, y - .22, hip + .14), .045, skin if up else shirt, 7)


for var, seat in enumerate((RED, BLUE, GOLD)):   # 28 m wide module, rows climb away from the track
    b = Builder(f'Grandstand_{var}')
    rows, w = 11, 28.0
    for r in range(rows):
        y, z = r * .95 - 5, 1.6 + r * .55
        b.box((0, y + .475, z - .2), (w, .95, .4), material='Concrete')
        b.box((0, y + .62, z + .3), (w - 2.4, .42, .06), seat)
        b.box((0, y + .84, z + .52), (w - 2.4, .05, .4), seat)
        for x in np.arange(-w / 2 + 1.6, w / 2 - 1.4, .62):
            if rng.random() < .74 and abs(x) > .7:
                person(b, x + rng.uniform(-.06, .06), y + .6 - (0.25 if (st := rng.random() < .25) else 0), z + (.33 if not st else 0), not st)
    b.box((0, -5.1, .8), (w, .3, 1.6), material='Concrete')
    b.quad([(-w / 2, -5.27, .25), (w / 2, -5.27, .25), (w / 2, -5.27, 1.55), (-w / 2, -5.27, 1.55)], f'Board{var * 2}', uvs=[(0, 0), (5.4, 0), (5.4, 1), (0, 1)])
    top = 1.6 + rows * .55
    for x in (-w / 2 + .4, 0, w / 2 - .4):
        b.beam((x, 5.9, -2), (x, 5.9, top + 6), .16, SLATE)
        b.beam((x, 5.9, top + 5.9), (x, -5.5, top + 4.6), .12, SLATE)
        b.beam((x, 5.9, top + 2.4), (x, -.5, top + 5.0), .09, SLATE)
        b.box((x, 5, 0), (.4, .4, top * 2 - 4), DARK)
    b.quad([(-w / 2, -5.8, top + 4.75), (w / 2, -5.8, top + 4.75), (w / 2, 6.3, top + 6.1), (-w / 2, 6.3, top + 6.1)], color=LIGHT)
    b.quad([(-w / 2, 6.3, top + 6.0), (w / 2, 6.3, top + 6.0), (w / 2, -5.8, top + 4.65), (-w / 2, -5.8, top + 4.65)], color=GREY)
    b.box((0, -5.85, top + 4.55), (w, .12, .6), seat)
    b.quad([(w / 2, 6.0, -2), (-w / 2, 6.0, -2), (-w / 2, 6.0, top + 1), (w / 2, 6.0, top + 1)], color=SLATE)
    for s in (-1, 1):
        q = [(s * w / 2, -5, -2), (s * w / 2, 6, -2), (s * w / 2, 6, top), (s * w / 2, -5, 1.6)]
        b.quad(q if s > 0 else q[::-1], color=SLATE)
    b.done()

b = Builder('Gantry')   # spans 30 m; scaled per track
for s in (-1, 1):
    truss(b, (s * 15, 0, -1), (s * 15, 0, 8.6), .9, 9)
truss(b, (-15, 0, 7.9), (15, 0, 7.9), .9, 26)
for y, flip in ((-.62, 1), (.62, -1)):
    q = [(-11 * flip, y, 6.7), (11 * flip, y, 6.7), (11 * flip, y, 9.4), (-11 * flip, y, 9.4)]
    b.quad(q, 'Banner', uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
b.box((0, 0, 8.05), (22, 1.2, 2.66), DARK)
for x in range(5):
    b.box((x * 1.2 - 2.4, .9, 6.3), (.7, .3, .7), DARK)
b.done()

b = Builder('LightTower')
b.beam((0, 0, -1), (0, 0, 22), .22, GREY, 24)
for h in (6, 13, 20):
    b.beam((0, 0, h), (0, 0, h + .3), .28, SLATE, 24)
b.box((0, -.2, 22.4), (5.2, .5, 3), SLATE)
for i in range(5):
    for j in range(3):
        c = (i * 1.0 - 2, -.5, 21.45 + j * .95)
        b.box(c, (.8, .12, .75), WHITE, 'Lamp')
b.done()

b = Builder('BigScreen')
for x in (-4.5, 4.5):
    truss(b, (x, .6, -1), (x, .6, 7), .7, 9)
b.box((0, .3, 9), (13, .8, 7.2), DARK)
b.quad([(-6.1, -.12, 5.8), (6.1, -.12, 5.8), (6.1, -.12, 12.2), (-6.1, -.12, 12.2)], 'Screen', uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
b.done()

for v in range(6):
    b = Builder(f'Billboard_{v}')
    for x in (-2.8, 2.8):
        b.box((x, .15, .4), (.18, .18, 3.6), SLATE)
    b.box((0, .1, 2.1), (8.2, .14, 2.16), DARK)
    for x in (-2.8, 2.8):
        b.beam((x, .22, 2.6), (x, 1.5, -1), .05, SLATE)
    for z0 in (1.02, 3.18):
        b.beam((-4.1, 0, z0), (4.1, 0, z0), .05, STEEL)
    for x in (-4.1, 4.1):
        b.beam((x, 0, 1.02), (x, 0, 3.18), .05, STEEL)
    for x in (-2.6, 0, 2.6):
        b.beam((x, .1, 3.2), (x, -.6, 3.55), .025, STEEL)
        b.box((x, -.62, 3.52), (.5, .16, .1), DARK)
    b.quad([(-4, .02, 1.1), (4, .02, 1.1), (4, .02, 3.1), (-4, .02, 3.1)], f'Board{v}', uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
    b.done()

for v, s in enumerate((-1, 1)):   # 0 points left, 1 points right as the driver sees it
    b = Builder(f'Chevron_{v}')
    b.box((0, .06, .4), (.1, .1, 2), SLATE)
    b.box((0, 0, 1.55), (1.3, .06, 1.3), DARK)
    for k in (-.3, .14):
        d = .2 * s
        for z0, z1, x0, x1 in ((1.05, 1.55, 0, d), (1.55, 2.05, d, 0)):
            q = [(k - .1 + x0, -.04, z0), (k + .14 + x0, -.04, z0), (k + .14 + x1, -.04, z1), (k - .1 + x1, -.04, z1)]
            b.quad(q, color=GOLD)
    b.done()

b = Builder('PitGarage')
b.box((0, 4, 2.6), (34, 8, 7.2), material='Concrete')
b.box((0, 3.4, 6.5), (34.6, 9.6, .5), LIGHT)
b.box((0, 5, 8.2), (30, 5, 3), SLATE)
b.box((0, 2.45, 8.3), (29, .12, 1.8), BLUE, 'GlassDark')
for i in range(6):
    b.box((i * 5.6 - 14, -.03, 1.9), (4.6, .12, 3.8), [RED, BLUE, GOLD, GREEN, PURPLE, ORANGE][i])
    for k in range(14):      # roller door slats
        b.box((i * 5.6 - 14, -.12, .1 + k * .215), (4.2, .1, .2), DARK if k else STEEL)
    b.beam((i * 5.6 - 14, -.5, 3.95), (i * 5.6 - 14, 0, 4.1), .03, STEEL)
    b.box((i * 5.6 - 14, -.55, 3.9), (.7, .2, .12), WHITE, 'Lamp')
    b.box((i * 5.6 - 14, 4.5, 9.95), (1.6, 1.4, .6), GREY)
    b.beam((i * 5.6 - 11.2, -.12, -.9), (i * 5.6 - 11.2, -.12, 6.1), .07, STEEL)
for x in np.arange(-14.4, 14.5, 1.8):
    b.box((x, 2.36, 8.3), (.09, .12, 1.8), SLATE)
b.quad([(-14, -.1, 4.35), (14, -.1, 4.35), (14, -.1, 5.95), (-14, -.1, 5.95)], 'Board2', uvs=[(0, 0), (4.4, 0), (4.4, 1), (0, 1)])
b.done()

b = Builder('Ramp')   # approach from +Y, launch towards -Y
w, l, h = 3.4, 6.5, 1.25
prof = [(l * (1 - t) - l / 2, h * t ** 1.5) for t in np.linspace(0, 1, 33)]
for k in range(32):
    (y0, z0), (y1, z1) = prof[k], prof[k + 1]
    b.quad([(w, y0, z0), (-w, y0, z0), (-w, y1, z1), (w, y1, z1)], 'RampTop', uvs=[(1, k / 32), (0, k / 32), (0, (k + 1) / 32), (1, (k + 1) / 32)])
    b.quad([(w, y0, -.3), (w, y0, z0), (w, y1, z1), (w, y1, -.3)], color=GOLD)
    b.quad([(-w, y0, z0), (-w, y0, -.3), (-w, y1, -.3), (-w, y1, z1)], color=GOLD)
for x in (-w, w):
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        b.beam((x, y0, z0), (x, y1, z1), .07, STEEL, 12)
b.quad([(-w, -l / 2, -.3), (w, -l / 2, -.3), (w, -l / 2, h), (-w, -l / 2, h)], color=DARK)
b.done()

for v in range(2):   # rock-shed gallery segment, 4.1 m of road each
    b = Builder(f'Gallery_{v}')
    b.box((-11.6, 0, 3.0), (.8, 4.3, 8), material='Concrete')
    b.box((0, 0, 7.3), (24.2, 4.3, .8), material='Concrete')
    b.box((0, 0, 6.65), (23, .5, .6), material='Concrete')
    if v == 0:
        b.box((11.4, 0, 3.0), (.8, .9, 8), material='Concrete')
        b.box((0, 0, 6.3), (1.6, .35, .12), WHITE, 'Lamp')
    b.done()

# Photoscanned rocks: Poly Haven "Rock Moss Set 01", CC0.
with bpy.data.libraries.load(f'{ROOT}/BlenderSource/raw/rocks.blend') as (src, dst):
    dst.objects = [n for n in src.objects if '_rock0' in n]
for v, o in enumerate(sorted(dst.objects, key=lambda o: o.name)):
    m = o.data.materials[0]
    for n in m.node_tree.nodes:
        tag = n.type == 'TEX_IMAGE' and ('baseColor' if '_diff' in n.image.name else 'normal' if '_nor' in n.image.name else None)
        if tag and v == 0:
            n.image.filepath_raw, n.image.file_format = f'{OUT}/RockScan_{tag}.png', 'PNG'
            n.image.save()
    for lod, ratio in enumerate((1, .3)):
        me = o.data.copy()
        co = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        me.transform(Matrix.Translation((-(co[:, 0].min() + co[:, 0].max()) / 2, -(co[:, 1].min() + co[:, 1].max()) / 2, -co[:, 2].min())))
        me.materials.clear()
        me.materials.append(bpy.data.materials.get('RockScan') or bpy.data.materials.new('RockScan'))
        r = bpy.data.objects.new(f'Rock_{v}_LOD{lod}', me); me.name = r.name
        scene.collection.objects.link(r)
        if lod:
            bpy.context.view_layer.objects.active = r
            r.modifiers.new('d', 'DECIMATE').ratio = ratio
            bpy.ops.object.modifier_apply(modifier='d')
for o in dst.objects:
    bpy.data.objects.remove(o)

b = Builder('ItemBox')
s = .55
for ax in range(3):
    for a in (-s, s):
        for c in (-s, s):
            p = [0, 0, 0]; p[(ax + 1) % 3], p[(ax + 2) % 3] = a, c
            q = list(p); p[ax], q[ax] = -s, s
            b.beam(p, q, .06, GOLD, 18)
for x in (-s, s):
    for y in (-s, s):
        for z in (-s, s):
            b.ball((x, y, z), .1, GOLD)
b.box((0, 0, 0), (.86, .86, .86), GOLD, 'ItemGlow')
b.done()

props = list(scene.collection.objects)
for o in props:
    if o.name.startswith('Rock'):
        continue
    bpy.context.view_layer.objects.active = o
    o.modifiers.new('n', 'WEIGHTED_NORMAL').keep_sharp = True      # flat faces stay flat, bevels catch the light
    bpy.ops.object.modifier_apply(modifier='n')
for o in [o for o in props if o.name.startswith('Grandstand')]:   # far version for the other side of the circuit
    low = o.copy(); low.data = o.data.copy(); low.name = low.data.name = o.name + '_LOD1'
    scene.collection.objects.link(low); props.append(low)
    bpy.context.view_layer.objects.active = low
    mod = low.modifiers.new('d', 'DECIMATE'); mod.ratio = .13
    bpy.ops.object.modifier_apply(modifier='d')
with bpy.data.libraries.load(f'{ROOT}/BlenderSource/raw/pines.blend') as (src, dst):
    dst.objects = src.objects
for o in dst.objects:
    scene.collection.objects.link(o)
bpy.context.view_layer.update()
trees = []
for v, name in enumerate(('Pine_large_1', 'Pine_large_2', 'Pine_large_3', 'Pine_big_1', 'Pine_big_2', 'Pine_medium_1')):
    lods = {}
    for lod, tag in enumerate(('LOD1', 'LOD2', 'Billboard_LOD3')):
        parts = [o for o in bpy.data.objects[f'{name}_{tag}'].children_recursive if o.type == 'MESH']
        bm = bmesh.new(); mats = []
        for p in parts:
            me = p.data.copy(); me.transform(p.matrix_world)
            for poly in me.polygons:
                poly.material_index = 0
            m = p.material_slots[0].material
            idx = len(mats); mats.append(m)
            for poly in me.polygons:
                poly.material_index = idx
            bm.from_mesh(me)
        me = bpy.data.meshes.new(f'Tree_{v}_LOD{lod}'); bm.to_mesh(me); bm.free()
        for m in mats:
            me.materials.append(m)
        lods[lod] = me
    for lod, me in lods.items():
        co = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        low = co[co[:, 2] < co[:, 2].min() + .3]
        base = Vector((float(low[:, 0].mean()), float(low[:, 1].mean()), float(co[:, 2].min()))) if lod < 2 else \
            Vector((float(co[:, 0].min() + co[:, 0].max()) / 2, float(co[:, 1].min() + co[:, 1].max()) / 2, float(co[:, 2].min())))
        me.transform(Matrix.Translation(-base))
        o = bpy.data.objects.new(me.name, me); scene.collection.objects.link(o); trees.append(o)
        print('TREE', me.name, len(me.polygons), [round(x, 2) for x in o.dimensions], [m.name for m in me.materials])
for o in dst.objects:
    bpy.data.objects.remove(o)
for m in {m for o in trees for m in o.data.materials}:
    for n in m.node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image and ('baseColor' in n.image.name or 'normal' in n.image.name):
            img = n.image
            path = f'{OUT}/{img.name.split(".")[0]}.png'
            img.filepath_raw, img.file_format = path, 'PNG'
            img.save()
for o in props:
    print('PROP', o.name, sum(len(f.vertices) - 2 for f in o.data.polygons))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.fbx(filepath=f'{OUT}/props.fbx', use_selection=True, object_types={'MESH'}, bake_space_transform=True, mesh_smooth_type='OFF', path_mode='STRIP', bake_anim=False)
bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/BlenderSource/props.blend', compress=True)
print('DONE props')
