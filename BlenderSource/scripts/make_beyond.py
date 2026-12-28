"""Scenery for Heaven Above, Hellfire Pass and The Afterlife: scanned statues, graves, trees and rocks, and marble and iron work made here.
Run: Blender -b --factory-startup -P make_beyond.py"""
import os, sys
sys.path.append(os.path.dirname(__file__))
from scenery import *

with bpy.data.libraries.load(f'{ROOT}/BlenderSource/raw/kart_parts.blend') as (there, here):
    here.objects = list(there.objects)
skull = bpy.data.objects['K_goatskull']
sources['skull'] = [o for o in skull.children_recursive if o.type == 'MESH']
for o in [skull, *skull.children_recursive]:
    scene.collection.objects.link(o)
bpy.context.view_layer.update()
for name, objs in sources.items():                   # several downloads call their picture "Material.001"
    for m in {m for o in objs for m in o.data.materials if m and m.use_nodes}:
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and not n.image.name.startswith(name.title() + '_'):
                n.image.name = f'{name.title()}_{n.image.name}'


def blank():
    b = bmesh.new()
    b.loops.layers.uv.new('UVMap')
    return b, []


def pick(slots, material):
    if material not in slots:
        slots.append(material)
    return slots.index(material)


def lathe(b, slots, material, profile, sides, at=(0, 0, 0), flutes=0, start=0.0):
    """Turns a profile of (radius, height) round a vertical axis. Points marked with a third value True get flutes."""
    layer, index = b.loops.layers.uv['UVMap'], pick(slots, material)
    rings = []
    for p in profile:
        cut = .075 if flutes and len(p) > 2 and p[2] else 0
        ring = []
        for k in range(sides + 1):
            a = start + k / sides * 2 * math.pi
            r = p[0] * (1 - cut * abs(math.sin(a * flutes / 2)) ** .6)
            ring.append(b.verts.new((at[0] + r * math.cos(a), at[1] + r * math.sin(a), at[2] + p[1])))
        rings.append(ring)
    along = np.concatenate([[0], np.cumsum([math.dist(p[:2], q[:2]) for p, q in zip(profile, profile[1:])])])
    girth = max(p[0] for p in profile) * 2 * math.pi
    for j in range(len(rings) - 1):
        for k in range(sides):
            quad = (rings[j][k], rings[j][k + 1], rings[j + 1][k + 1], rings[j + 1][k])
            f = b.faces.new(quad)
            f.material_index, f.smooth = index, True
            for l, (u, v) in zip(f.loops, ((k, j), (k + 1, j), (k + 1, j + 1), (k, j + 1))):
                l[layer].uv = (u / sides * girth * .25, along[v] * .25)


def bead(r, z, h, n=7):
    """Round moulding between two heights."""
    return [(r + math.sin(t) * h * .5, z + (1 - math.cos(t)) * h * .5) for t in np.linspace(0, math.pi, n)]


def column(b, slots, height, r, sides, at=(0, 0, 0), flutes=20, detail=True, foot=0):
    """Fluted marble column with a swelling shaft, a gilded neck and a square cap. foot: depth of the base below z."""
    x, y, z = at
    box(b, slots, (x - r * 1.45, y - r * 1.45, z - foot), (x + r * 1.45, y + r * 1.45, z + r * .4), 'Marble')
    n = 7 if detail else 3
    lathe(b, slots, 'Marble', bead(r * 1.16, r * .4, r * .42, n) + bead(r * 1.02, r * .86, r * .26, n), sides, at)
    low, top = r * 1.12, height - r * 1.15
    shaft = [(r * (1 - .16 * t ** 1.8), low + (top - low) * t, .015 < t < .985) for t in np.linspace(0, 1, 11 if detail else 3)]
    lathe(b, slots, 'Marble', shaft, sides, at, flutes if detail else 0)
    lathe(b, slots, 'Gold', bead(r * .86, top, r * .16, n), sides, at)
    lathe(b, slots, 'Marble', [(r * .86, top + r * .16), (r * .95, top + r * .3), (r * 1.2, top + r * .52), (r * 1.3, top + r * .7)], sides, at)
    box(b, slots, (x - r * 1.45, y - r * 1.45, z + top + r * .7), (x + r * 1.45, y + r * 1.45, z + height), 'Marble')


def gable(b, slots, lo, hi, rise, material):
    """Triangular roof between two corners, with the ridge along y."""
    layer, index = b.loops.layers.uv['UVMap'], pick(slots, material)
    (x0, y0, z), (x1, y1) = lo, hi
    mid = (x0 + x1) / 2
    for pts in (((x0, y0, z), (x1, y0, z), (mid, y0, z + rise)), ((x1, y1, z), (x0, y1, z), (mid, y1, z + rise)),
                ((x0, y1, z), (x0, y0, z), (mid, y0, z + rise), (mid, y1, z + rise)), ((x1, y0, z), (x1, y1, z), (mid, y1, z + rise), (mid, y0, z + rise))):
        f = b.faces.new([b.verts.new(p) for p in pts])
        f.material_index = index
        side = abs(pts[0][0] - pts[1][0]) > .01
        for l, p in zip(f.loops, pts):
            l[layer].uv = ((p[0] if side else p[1]) * .25, p[2] * .25 if side else math.hypot(p[0] - mid, p[2] - z - rise) * .25)


def beam(b, slots, x, y, z, detail):
    """Entablature round a rectangle: three steps, a gold line, dentils and a cornice. x, y: half sizes. Returns its top."""
    for grow, a, c in ((0, 0, .34), (.07, .34, .68), (.14, .68, 1.0)):
        box(b, slots, (-x - grow, -y - grow, z + a), (x + grow, y + grow, z + c), 'Marble')
    box(b, slots, (-x - .22, -y - .22, z + 1.0), (x + .22, y + .22, z + 1.1), 'Gold')
    box(b, slots, (-x - .05, -y - .05, z + 1.1), (x + .05, y + .05, z + 1.9), 'Marble')
    if detail:
        for s in (-1, 1):
            for q in np.arange(-x, x, .44):
                box(b, slots, (q, s * (y + .19) - .15, z + 1.9), (q + .24, s * (y + .19) + .15, z + 2.12), 'Marble')
            for q in np.arange(-y, y, .44):
                box(b, slots, (s * (x + .19) - .15, q, z + 1.9), (s * (x + .19) + .15, q + .24, z + 2.12), 'Marble')
    box(b, slots, (-x - .3, -y - .3, z + 2.12), (x + .3, y + .3, z + 2.3), 'Marble')
    box(b, slots, (-x - .55, -y - .55, z + 2.3), (x + .55, y + .55, z + 2.55), 'Marble')
    return z + 2.55


def ray(b, slots, centre, angle, near, far, width):
    """One flat gold ray of a sunburst that faces -y, thick in the middle."""
    layer, index = b.loops.layers.uv['UVMap'], pick(slots, 'Gold')
    c, out, side = Vector(centre), Vector((math.cos(angle), 0, math.sin(angle))), Vector((-math.sin(angle), 0, math.cos(angle)))
    a = [c + out * near + side * width, c + out * near - side * width, c + out * far]
    for y in (-.14, .14):
        tip = c + out * (near + (far - near) * .2) + Vector((0, y, 0))
        for p, q in ((a[0], a[1]), (a[1], a[2]), (a[2], a[0])):
            f = b.faces.new([b.verts.new(v) for v in ((p, q, tip) if y < 0 else (q, p, tip))])
            f.material_index = index
            for l in f.loops:
                l[layer].uv = (l.vert.co.x * .25, l.vert.co.z * .25)


def finish(name, make, lods=2, suffix=('', '_LOD1')):
    """Emits the same made prop with and without its fine detail."""
    for k in range(lods):
        b, slots = blank()
        make(b, slots, k == 0)
        bmesh.ops.recalc_face_normals(b, faces=[f for f in b.faces if slots[f.material_index] != 'Flame'])
        emit(name + suffix[k], b, slots)
        b.free()


# Heaven ------------------------------------------------------------------------------------------------------------
def temple(b, slots, detail):
    x, y, high = 6.6, 9.6, 8.6
    for k in range(4):
        g = 1.5 - k * .4
        box(b, slots, (-x - g, -y - g, -3 if k == 0 else k * .34), (x + g, y + g, (k + 1) * .34), 'Marble')
    floor = 1.36
    spots = {(round(px, 2), s * y) for s in (-1, 1) for px in np.linspace(-x, x, 6)} | {(s * x, round(py, 2)) for s in (-1, 1) for py in np.linspace(-y, y, 8)}
    for px, py in sorted(spots):
        column(b, slots, high, .56, 40 if detail else 10, (px, py, floor), 20 if detail else 0, detail)
    box(b, slots, (-x + 2.2, -y + 3.2, floor), (x - 2.2, y - 2.2, floor + high), 'Marble')
    box(b, slots, (-1.5, -y + 3.0, floor), (1.5, -y + 3.25, floor + 5.6), 'Gold')
    for s in (-1, 1):
        box(b, slots, (s * 1.75 - .25, -y + 2.95, floor), (s * 1.75 + .25, -y + 3.3, floor + 6.1), 'Marble')
    box(b, slots, (-2.2, -y + 2.9, floor + 5.6), (2.2, -y + 3.3, floor + 6.3), 'Marble')
    top = beam(b, slots, x + .5, y + .5, floor + high, detail)
    gable(b, slots, (-x - 1.05, -y - 1.05, top), (x + 1.05, y + 1.05), 3.3, 'Marble')
    lathe(b, slots, 'Gold', [(0, 0), (.5, .1), (.62, .5), (.5, .9), (.14, 1.1), (.2, 1.35), (0, 2.0)], 20 if detail else 8, (0, -y - .6, top + 3.2))
    for k in range(16):
        ray(b, slots, (0, -y - 1.12, top + 1.25), k * math.pi / 8, .3, .95 if k % 2 else 1.3, .14)


def gate_leaf(objs, height, hinge, side, swing, material):
    """Half of a double gate, scaled and swung open round its hinge at x = hinge."""
    part, more = gather(objs, plain=material, size=1024)
    lo, hi = bounds(part)
    k, mid = height / (hi[2] - lo[2]), (lo[0] + hi[0]) / 2
    drop = [f for f in part.faces if (f.calc_center_median().x - mid) * side < 0]
    bmesh.ops.delete(part, geom=drop, context='FACES')
    edge = hi[0] if side > 0 else lo[0]
    M = Matrix.Translation((hinge * side, 0, 0)) @ Matrix.Rotation(swing * side, 4, 'Z') @ Matrix.Scale(k, 4) @ Matrix.Translation((-edge, -(lo[1] + hi[1]) / 2, -lo[2]))
    bmesh.ops.transform(part, matrix=M, verts=part.verts)
    return part, more


def heaven_gate(b, slots, detail):
    """Two pairs of columns that carry a beam over the road, with golden gates standing open."""
    for s in (-1, 1):
        box(b, slots, (s * 15.6 - 3.2, -2.1, -4), (s * 15.6 + 3.2, 2.1, 1.5), 'Marble')
        box(b, slots, (s * 15.6 - 3.4, -2.3, 1.5), (s * 15.6 + 3.4, 2.3, 1.8), 'Marble')
        for x in (13.9, 17.3):
            column(b, slots, 11.2, .92, 80 if detail else 14, (s * x, 0, 1.8), 20 if detail else 0, detail)
    top = beam(b, slots, 18.6, 1.15, 13, detail)
    gable(b, slots, (-8.6, -1.6, top), (8.6, 1.6), 3.4, 'Marble')
    for s in (-1, 1):
        lathe(b, slots, 'Gold', [(0, 0), (.62, .1), (.8, .6), (.62, 1.1), (.2, 1.35), (.28, 1.7), (0, 2.5)], 24 if detail else 8, (s * 17.4, 0, top))
    for k in range(32):
        ray(b, slots, (0, -1.75, top + 1.3), k * math.pi / 16, .75, (4.4, 2.2, 3.2, 2.2)[k % 4], .17)
    lathe(b, slots, 'Gold', [(0, 0), (.9, .02), (.9, .3), (0, .32)], 32 if detail else 10, (0, -1.9, top + 1.15))
    for s in (-1, 1):
        part, more = gate_leaf(sources['gate'], 9.6, 12.4, s, math.radians(-78), 'Gold')
        attach(b, slots, decimated(part, 30000 if detail else 4000), more)


def plinth(width, height, material):
    def add(b, slots):
        bmesh.ops.translate(b, vec=(0, 0, height), verts=b.verts)
        w = width / 2
        for g, a, c in ((.28, -5, .3), (.12, .3, .5), (0, .5, height - .3), (.16, height - .3, height + .03)):
            box(b, slots, (-w - g, -w - g, a), (w + g, w + g, c), material)
    return add


finish('Temple', temple)
finish('Column_0', lambda b, s, d: column(b, s, 8.4, .62, 80 if d else 14, (0, 0, -.6), 20 if d else 0, d, 4), suffix=('_LOD0', '_LOD1'))
baluster = [(.13, 0), (.13, .07), (.085, .1), (.07, .15), (.11, .24), (.125, .33), (.1, .43), (.06, .54), (.055, .6), (.085, .64), (.085, .68), (.12, .71), (.12, .76)]
finish('Baluster_0', lambda b, s, d: lathe(b, s, 'Marble', baluster if d else baluster[::2] + baluster[-1:], 16 if d else 7), suffix=('_LOD0', '_LOD1'))
finish('HeavenGate', heaven_gate)
hero('Angel', sources['angel'], 16000, 2600, height=7.5, extra=plinth(1.9, .2, 'Marble'))
hero('Guardian', sources['engel'], 16000, 2600, height=5.4, turn=90, extra=plinth(2.4, 2.0, 'Marble'))
hero('Gilded', sources['gilded'], 18000, 2600, height=5.6, turn=70, extra=plinth(2.6, 2.4, 'Marble'))
hero('Fountain', sources['fountain'], 20000, 3000, width=8.5)


# Hell --------------------------------------------------------------------------------------------------------------
def flame(b, slots, at, height, sheets=3):
    layer, index = b.loops.layers.uv['UVMap'], pick(slots, 'Flame')
    for k in range(sheets):
        a = k * math.pi / sheets
        d = Vector((math.cos(a), math.sin(a), 0)) * height * .36
        c = Vector(at)
        f = b.faces.new([b.verts.new(p) for p in (c - d, c + d, c + d + Vector((0, 0, height)), c - d + Vector((0, 0, height)))])
        f.material_index = index
        for l, w in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l[layer].uv = (w[0] + k, w[1])


def brazier(b, slots, detail):
    n = 28 if detail else 9
    lathe(b, slots, 'Iron', [(.62, -.8), (.62, .1), (.5, .2), (.2, .34), (.13, .5), (.12, 1.2), (.2, 1.28), (.2, 1.4), (.12, 1.48), (.13, 1.85), (.34, 2.0), (.72, 2.22), (.86, 2.55), (.92, 2.6), (.84, 2.62), (.66, 2.36), (0, 2.3)], n)
    for k in range(8 if detail else 0):              # spikes round the bowl
        a = k * math.pi / 4
        lathe(b, slots, 'Iron', [(.07, 2.45), (.05, 2.75), (0, 3.15)], 8, (.88 * math.cos(a), .88 * math.sin(a), 0))
    flame(b, slots, (0, 0, 2.2), 3.4)


def horn(b, slots, path, radius, rings, sides):
    """Ridged horn along a smooth curve through the given points."""
    layer, index = b.loops.layers.uv['UVMap'], pick(slots, 'Horn')
    q = [Vector(p) for p in path]
    q = [q[0] * 2 - q[1], *q, q[-1] * 2 - q[-2]]
    spine = []
    for t in np.linspace(0, len(path) - 1 - 1e-6, rings):
        i, f = int(t), t % 1
        a, m, n, z = q[i:i + 4]
        spine.append(.5 * (2 * m + (n - a) * f + (2 * a - 5 * m + 4 * n - z) * f * f + (3 * m - a - 3 * n + z) * f ** 3))
    grid = []
    for i, c in enumerate(spine):
        t = i / (rings - 1)
        way = (spine[min(i + 1, rings - 1)] - spine[max(i - 1, 0)]).normalized()
        side = way.cross(Vector((0, 1, 0))).normalized()
        r = radius * ((1 - t) ** .8 + .03) * (1 + .1 * math.sin(t * 150))
        grid.append([b.verts.new(c + side * r * math.cos(k / sides * 2 * math.pi) + way.cross(side) * r * math.sin(k / sides * 2 * math.pi)) for k in range(sides)])
    for i in range(rings - 1):
        for k in range(sides):
            f = b.faces.new((grid[i][k], grid[i][(k + 1) % sides], grid[i + 1][(k + 1) % sides], grid[i + 1][k]))
            f.material_index, f.smooth = index, True
            for l, (u, v) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                l[layer].uv = (u / sides, v / rings * 4)


def ram_skull(height, detail):
    """The scanned goat skull with a pair of curled horns, snout at z = 0, middle at x = y = 0."""
    b, slots = gather(sources['skull'], plain='Bone')
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=.0005)
    b = decimated(b, 14000 if detail else 2400)
    settle(b, height=height)
    lo, hi = bounds(b)
    y = lo[1] + (hi[1] - lo[1]) * .45
    h = height
    for s in (-1, 1):
        path = [(s * .12 * h, y, .84 * h), (s * .40 * h, y + .04 * h, 1.08 * h), (s * .78 * h, y, 1.10 * h), (s * 1.02 * h, y - .06 * h, .86 * h), (s * 1.02 * h, y - .20 * h, .56 * h), (s * .84 * h, y - .30 * h, .42 * h), (s * .70 * h, y - .28 * h, .56 * h)]
        horn(b, slots, path, .135 * h, 150 if detail else 40, 22 if detail else 8)
    bmesh.ops.recalc_face_normals(b, faces=[f for f in b.faces if slots[f.material_index] == 'Horn'])
    return b, slots


def iron_gate(detail):
    """Rusted gates standing open on their stone posts, with a giant goat skull on a spiked iron beam over the road."""
    b, slots = blank()
    for s in (-1, 1):
        part, more = gate_leaf(sources['irongate'], 11, 12.6, s, math.radians(-74), 'Iron')
        attach(b, slots, part if detail else decimated(part, 2600), more)
    n = 16 if detail else 6
    for s in (-1, 1):
        lathe(b, slots, 'Iron', [(.55, 9), (.55, 12.6), (.75, 12.8), (.75, 13.2), (.3, 13.5), (0, 16)], n, (s * 13, 0, 0))
    box(b, slots, (-13, -.45, 11.2), (13, .45, 11.6), 'Iron')
    box(b, slots, (-13, -.3, 11.6), (13, .3, 12.4), 'Iron')
    for x in np.arange(-11.7, 12, 1.3):
        lathe(b, slots, 'Iron', [(.13, 12.4), (.1, 13.2), (0, 14.4)], 8 if detail else 4, (x, 0, 0))
    part, more = ram_skull(11, detail)
    bmesh.ops.translate(part, vec=(0, -5.6, 8.6), verts=part.verts)
    attach(b, slots, part, more)
    return b, slots


finish('Brazier_0', brazier, suffix=('_LOD0', '_LOD1'))
for suffix, detail in (('', True), ('_LOD1', False)):
    for name, make in (('HellGate', lambda: iron_gate(detail)), ('GoatSkull', lambda: ram_skull(8, detail))):
        b, slots = make()
        emit(name + suffix, b, slots)
        b.free()
hero('Demon', sources['demon'], 18000, 3000, height=9, extra=plinth(4.2, 3.0, 'Obsidian'))
for v, tilt in enumerate((0, 100)):
    M = Matrix.Rotation(math.radians(tilt), 4, 'X') @ Matrix.Rotation(math.radians(tilt * 1.7), 4, 'Y')
    for lod, count in enumerate((6500, 900)):
        b, slots = gather(sources['lavarock'], M=M, flags=[('.', 'glow')])
        settle(b, height=2.2, sink=.4)
        emit(f'LavaRock_{v}_LOD{lod}', b, slots, count)
        b.free()

# The Afterlife -----------------------------------------------------------------------------------------------------
bark = next(m for o in sources['baretree'] for m in o.data.materials if m.name.startswith('leafless'))
wood = sources['deadtree'][0]
wood.data.materials.clear()
wood.data.materials.append(bark)
for l in list(wood.data.uv_layers):
    wood.data.uv_layers.remove(l)
uv = wood.data.uv_layers.new(name='UVMap')
size = max(wood.dimensions)
for l in wood.data.loops:                            # the sculpture came without a texture: wrap the bark round it
    p = wood.matrix_world @ wood.data.vertices[l.vertex_index].co
    uv.data[l.index].uv = ((p.x + p.y) / size * 5, p.z / size * 5)
uv.active_render = True
bare = [o for o in sources['baretree'] if any(m.name.startswith('leafless') for m in o.data.materials)]
plant('BareTree_0', bare, (9000, 1, None), (2200, 1, None), [], height=9.5, sink=.2, base=.05)
plant('BareTree_1', [wood], (8000, 1, None), (2000, 1, None), [], height=12, sink=.3, base=.05)
for v, stone in enumerate(sorted(sources['graves'], key=lambda o: o.name)):
    for lod, count in enumerate((2400, 420)):
        b, slots = gather([stone], size=1024)
        settle(b, height=(1.7, 1.5, 3.0, 1.9, 2.4)[v], sink=.12)
        emit(f'Grave_{v}_LOD{lod}', b, slots, count)
        b.free()


hero('Sphinx', sources['sphinx'], 20000, 3000, height=9)


def soul_lamp(b, slots, detail):
    n = 20 if detail else 7
    lathe(b, slots, 'Iron', [(.3, -.6), (.3, .15), (.22, .3), (.1, .42), (.065, .7), (.06, 2.2), (.1, 2.25), (.1, 2.35), (.055, 2.42), (.05, 3.5), (.12, 3.56), (.3, 3.64), (.33, 3.72), (.26, 3.76)], n)
    lathe(b, slots, 'SoulGlass', [(.18, 3.76), (.25, 4.0), (.25, 4.3), (.2, 4.48)], 6)
    for k in range(6):
        a = k * math.pi / 3
        lathe(b, slots, 'Iron', [(.022, 3.74), (.022, 4.5)], 6 if detail else 3, (.265 * math.cos(a), .265 * math.sin(a), 0))
    lathe(b, slots, 'Iron', [(.36, 4.46), (.34, 4.54), (.2, 4.68), (.08, 4.86), (.05, 4.95), (.09, 5.03), (0, 5.2)], 6 if detail else 6)


finish('SoulLamp_0', soul_lamp, suffix=('_LOD0', '_LOD1'))
export()
