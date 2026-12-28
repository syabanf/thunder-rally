"""Paints the scanned statue of Jesus (raw/jesus_statue.blend) into a clothed character for process_driver.py.
Colours are worked out per texel from the point's place on the statue, so eyes, lips and hair stay sharp.
Run: Blender -b --factory-startup -P make_jesus.py -- [preview prefix]"""
import bpy, bmesh, math, os, sys
import numpy as np
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from kartlib import *

RAW = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/raw/'
SIZE = 4096
MID = -.0217                                   # x of the face, which is turned a little

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
high = join(flatten([o for o in append('jesus_statue.blend') if o.type == 'MESH'], Vector()), 'High')
bm = bmesh.new()
bm.from_mesh(high.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=(0, 0, .06), plane_no=(0, 0, 1), clear_inner=True)      # the plinth
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)              # bone heat needs a closed body
bm.to_mesh(high.data)
bm.free()
high.data.materials.clear()
high.data.polygons.foreach_set('use_smooth', np.ones(len(high.data.polygons), bool))

low = high.copy()
low.data, low.name = high.data.copy(), 'Body'
scene.collection.objects.link(low)
v = coords(low)
light = low.vertex_groups.new(name='Light')    # the head keeps four times the detail
for part, weight in ((v[:, 2] > 1.48, .2), (v[:, 2] <= 1.48, 1)):
    light.add(np.nonzero(part)[0].tolist(), weight, 'REPLACE')
apply_modifier(low, 'DECIMATE', ratio=100000 / triangles(low), vertex_group='Light')
low.vertex_groups.clear()
print('LOW', triangles(low))

# UVs: cut up by angle, with three times the texels on the head
me = low.data
layer = me.uv_layers.new(name='UVMap')
select([low])
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(80), island_margin=.0005)
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.average_islands_scale()
bpy.ops.object.mode_set(mode='OBJECT')
layer, uv = me.uv_layers.active, np.empty(len(me.loops) * 2, 'f')
layer.data.foreach_get('uv', uv)
uv = uv.reshape(-1, 2)
uv[[l for p in me.polygons if p.center.z > 1.47 for l in p.loop_indices]] *= 3
layer.data.foreach_set('uv', uv.ravel())
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.uv.select_all(action='SELECT')
bpy.ops.uv.pack_islands(rotate=True, margin=.0005)
bpy.ops.object.mode_set(mode='OBJECT')

# Position and noise per texel, relief from the full scan
m = bpy.data.materials.new('jesus_Paint')
m.use_nodes = True
nt = m.node_tree
me.materials.clear()
me.materials.append(m)
new = lambda kind, **set: [n := nt.nodes.new(kind), [setattr(n, k, x) for k, x in set.items()]][0]
emit, out, target = new('ShaderNodeEmission'), next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), new('ShaderNodeTexImage')
place = new('ShaderNodeNewGeometry').outputs['Position']
offset = new('ShaderNodeVectorMath', operation='ADD')
offset.inputs[1].default_value = (1, 1, 1)
nt.links.new(place, offset.inputs[0])


def noise(stretch, detail):
    scale = new('ShaderNodeVectorMath', operation='MULTIPLY')
    scale.inputs[1].default_value = stretch
    nt.links.new(place, scale.inputs[0])
    n = new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = 1, detail
    nt.links.new(scale.outputs[0], n.inputs['Vector'])
    return n.outputs[0]


mix = new('ShaderNodeCombineXYZ')
for i, src in enumerate((noise((520, 520, 70), 3), noise((45, 45, 45), 4), noise((900, 900, 900), 2))):
    nt.links.new(src, mix.inputs[i])
scene.render.engine = 'CYCLES'
scene.cycles.samples = 1
scene.render.bake.margin = 8


def baked(name, kind, **extra):
    img = bpy.data.images.new(name, SIZE, SIZE, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'
    target.image, nt.nodes.active = img, target
    bpy.ops.object.bake(type=kind, **extra)
    return pixels(img)


select([low])
high.hide_render = True
nt.links.new(emit.outputs[0], out.inputs[0])
nt.links.new(offset.outputs[0], emit.inputs[0])
p = baked('place', 'EMIT')[:, :3] - 1
nt.links.new(mix.outputs[0], emit.inputs[0])
strand, blotch, grain = baked('noise', 'EMIT')[:, :3].T
nt.links.new(bsdf(m).outputs[0], out.inputs[0])
high.hide_render = False
select([high, low])
bpy.context.view_layer.objects.active = low
relief = baked('relief', 'NORMAL', use_selected_to_active=True, cage_extrusion=.004, max_ray_distance=.01)

# Regions. Outlines are pixels of the measured front views: 3000 per metre for the head, 6857 for the eyes, 800 for the body.
used = np.nonzero(p[:, 2] > -.5)[0]
x, y, z = p[used].T
strand, blotch, grain = (n[used] for n in (strand, blotch, grain))
VIEWS = dict(head=(3000, 1.6), eye=(6857, 1.6), body=(800, 1.0))


def inside(view, points, soft, near=None):
    """1 inside the outline, 0 outside, fading over soft metres."""
    s, level = VIEWS[view]
    q = np.array([((a - 480) / s, level - (b - 480) / s) for a, b in points])
    out = np.zeros(len(x), 'f')
    pad = soft * 2
    on = (x > q[:, 0].min() - pad) & (x < q[:, 0].max() + pad) & (z > q[:, 1].min() - pad) & (z < q[:, 1].max() + pad)
    if near is not None:
        on &= near
    a, b = x[on], z[on]
    far, odd = np.full(len(a), 9., 'f'), np.zeros(len(a), bool)
    for (x0, z0), (x1, z1) in zip(q, np.roll(q, -1, 0)):
        t = np.clip(((a - x0) * (x1 - x0) + (b - z0) * (z1 - z0)) / ((x1 - x0) ** 2 + (z1 - z0) ** 2), 0, 1)
        far = np.minimum(far, np.hypot(a - x0 - t * (x1 - x0), b - z0 - t * (z1 - z0)))
        if z0 != z1:
            odd ^= ((z0 > b) != (z1 > b)) & (a < (x1 - x0) * (b - z0) / (z1 - z0) + x0)
    out[on] = smooth(np.where(odd, far, -far), -soft, soft)
    return out


color, gloss = np.empty((len(x), 3), 'f'), np.full(len(x), .16, 'f')


def paint(mask, rgb, shine):
    k = np.clip(mask, 0, 1)[:, None]
    color[:] = color * (1 - k) + np.array(rgb, 'f').reshape(-1, 3) / 255 * k
    gloss[:] = gloss * (1 - k[:, 0]) + shine * k[:, 0]


shade = lambda rgb, by: np.array(rgb, 'f') * by[:, None]
weave = .94 + .12 * grain
fray = (strand - .5) * .010
front = y < np.where(z > 1.6, -.018, .032)
paint(np.ones(len(x)), shade((142, 34, 36), weave * (.9 + .2 * blotch)), .20)                          # mantle
TUNIC = [(400, 100), (385, 180), (375, 260), (370, 340), (362, 420), (357, 480), (350, 530), (330, 570), (322, 610), (300, 700), (265, 730), (265, 1200),
         (628, 1200), (620, 640), (608, 580), (588, 520), (571, 460), (565, 380), (562, 300), (553, 200), (545, 100)]
linen = shade((226, 215, 194), weave * (.95 + .1 * blotch))
paint(inside('body', TUNIC, .002, y < .03), linen, .14)
paint((np.abs(x) > .2) * (z < 1.03) * smooth(-y, .197 - (1.03 - z) * .5, .201 - (1.03 - z) * .5), linen, .14)              # sleeves
paint(inside('body', [(362, 377), (440, 374), (520, 372), (568, 372), (568, 412), (520, 415), (440, 418), (360, 418)], .001, y < .02), shade((150, 112, 62), weave), .25)
skin = shade((190, 136, 102), .93 + .10 * blotch + .05 * grain)
paint((np.abs(x) > .2) * (z < 1.02) * smooth(-y, .231 - (1 - z) * .34, .234 - (1 - z) * .34), skin, .38)                  # hands
hair = shade((82, 52, 33), .55 + .9 * strand)
paint(smooth(z + fray * .4, *(np.interp(y, (.01, .043, .073, .10, .13, .15, .165, .2), (1.495, 1.49, 1.477, 1.465, 1.44, 1.40, 1.36, 1.34)) + d for d in (-.001, .001))), hair, .42)
FACE = [(257, 360), (258, 290), (264, 235), (292, 178), (332, 154), (420, 160), (430, 150), (440, 164), (545, 164), (572, 192), (584, 245), (592, 340), (606, 400), (617, 440), (613, 520), (609, 590),
        (612, 700), (650, 775), (694, 870), (690, 900), (610, 935), (480, 955), (330, 945), (230, 920), (183, 885), (205, 790), (243, 690), (245, 610), (226, 560), (224, 440), (240, 410)]
paint(inside('head', FACE, .0012, front), skin, .40)
for at, r, k in (((-.054, 1.622), .017, .28), ((.013, 1.622), .017, .28), ((MID, 1.612), .013, .30)):                    # warmth in cheeks and nose
    paint(front * k * np.exp(-((x - at[0]) ** 2 + (z - at[1]) ** 2) / (r * r)), (196, 112, 92), .42)
BEARD = [(222, 455), (268, 522), (318, 502), (372, 482), (412, 492), (455, 482), (512, 497), (560, 532), (618, 470), (616, 600), (548, 690), (482, 742), (400, 756), (345, 742), (262, 665), (222, 590)]
beard = shade((80, 50, 32), .5 + strand)
paint(inside('head', BEARD, .0035, front) * smooth(strand + 2.2 * inside('head', BEARD, .006, front) - 1.1, .1, .6), beard, .30)
paint(inside('head', [(362, 543), (385, 536), (415, 540), (445, 536), (470, 545), (445, 560), (415, 565), (385, 560)], .0014, front), (166, 98, 84), .5)
for brow in ([(279, 314), (303, 290), (340, 279), (390, 288), (391, 304), (340, 298), (305, 306)], [(437, 289), (490, 277), (530, 286), (558, 311), (528, 303), (490, 296), (437, 305)]):
    paint(.9 * inside('head', brow, .0016, front) * smooth(strand, .1, .35), (58, 37, 25), .3)
EYES = (((132, 157), [(70, 166), (100, 140), (140, 130), (180, 145), (216, 173), (190, 190), (140, 198), (95, 185)]),
        ((517, 150), [(439, 162), (470, 138), (515, 125), (560, 138), (594, 158), (560, 178), (515, 184), (470, 175)]))
for (a, b), rim in EYES:
    paint(.75 * inside('eye', [(c + (c - a) * .10, d + (d - b) * .16 - 3) for c, d in rim], .0009, front), (52, 32, 24), .4)    # lash line
    open_ = inside('eye', rim, .0003, front)
    paint(open_, (222, 211, 200), .8)
    d = np.hypot(x - (a - 480) / 6857, z - (1.6 - (b - 480) / 6857))
    paint(open_ * smooth(-d, -.0046, -.0041), (46, 28, 18), .85)
    paint(open_ * smooth(-d, -.0040, -.0030), shade((112, 72, 40), .75 + .5 * strand), .85)
    paint(open_ * smooth(-d, -.0019, -.0015), (10, 8, 8), .9)
    paint(open_ * smooth(-np.hypot(x - (a - 480) / 6857 + .0012, z - (1.6 - (b - 480) / 6857) - .0014), -.0009, -.0005), (250, 248, 244), .9)

base = np.ones((SIZE * SIZE, 4), 'f')
base[:, :3] = (.55, .12, .12)
base[used, :3] = np.clip(color, 0, 1)
rough = np.ones((SIZE * SIZE, 4), 'f')
rough[used, :3] = 1 - gloss[:, None]
b, folder = bsdf(m), RAW + 'jesus_paint/'
os.makedirs(folder, exist_ok=True)
b.inputs['Metallic'].default_value = 0
for name, px, socket in (('color', base, 'Base Color'), ('rough', rough, 'Roughness'), ('relief', relief, None)):
    save_png(px, SIZE, SIZE, f'{folder}{name}.png', socket != 'Base Color')
    t = new('ShaderNodeTexImage', image=bpy.data.images.load(f'{folder}{name}.png'))
    if socket:
        t.image.colorspace_settings.name = 'sRGB' if socket == 'Base Color' else 'Non-Color'
        nt.links.new(t.outputs[0], b.inputs[socket])
    else:
        t.image.colorspace_settings.name = 'Non-Color'
        n = new('ShaderNodeNormalMap')
        nt.links.new(t.outputs[0], n.inputs['Color'])
        nt.links.new(n.outputs[0], b.inputs['Normal'])
target.image = None

# The statue frowns: lift the inner brows and the corners of the mouth
v = coords(low)
ahead = v[:, 1] < -.03
for (ax, az), r, (dx, dz) in (((.012, 1.664), .013, (.0005, .0014)), ((.026, 1.563), .015, (.0022, .0050)), ((.030, 1.612), .018, (.0008, .0014))):
    for s in (1, -1):
        k = np.exp(-((v[:, 0] - MID - ax * s) ** 2 + (v[:, 2] - az) ** 2) / (r * r)) * ahead
        v[:, 0] += k * dx * s
        v[:, 2] += k * dz
set_coords(low, v)
root = bpy.data.objects.new('jesus', None)
scene.collection.objects.link(root)
low.parent = root
bpy.data.libraries.write(RAW + 'jesus.blend', {root, low}, compress=True)
print('DONE', len(used))
if sys.argv[-1] != '--':
    high.hide_render = True
    preview([low], sys.argv[-1], (('face', (.12, -1.1, 1.64), (MID, -.03, 1.6), 100), ('side', (.75, -.8, 1.66), (0, -.02, 1.59), 85), ('body', (.7, -3.2, 1.5), (0, 0, .95), 55)), (800, 800))
