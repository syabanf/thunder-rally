"""Scenery for Senja Avenue and Frostpine Rally.
Run: Blender -b --factory-startup -P make_places.py"""
import os, sys
sys.path.append(os.path.dirname(__file__))
from scenery import *


def arrays(o):
    """Vertex positions, corner vertices, corner UVs, and the first corner, size and material of each face."""
    me = o.data
    co, vi = np.empty(len(me.vertices) * 3, 'f'), np.empty(len(me.loops), int)
    me.vertices.foreach_get('co', co)
    me.loops.foreach_get('vertex_index', vi)
    start, count, mat = (np.empty(len(me.polygons), int) for _ in range(3))
    for k, a in (('loop_start', start), ('loop_total', count), ('material_index', mat)):
        me.polygons.foreach_get(k, a)
    layer = me.attributes['UVMap']
    n, key = (3, 'vector') if layer.data_type == 'FLOAT_VECTOR' else (2, 'vector')
    uv = np.empty(len(me.loops) * n, 'f')
    layer.data.foreach_get(key, uv)
    return co.reshape(-1, 3), vi, uv.reshape(-1, n)[:, :2], start, count, mat


def loose_parts(o):
    """Label of the loose part each vertex belongs to."""
    e = np.empty(len(o.data.edges) * 2, int)
    o.data.edges.foreach_get('vertices', e)
    e, label = e.reshape(-1, 2), np.arange(len(o.data.vertices))
    while True:
        old, low = label.copy(), np.minimum(label[e[:, 0]], label[e[:, 1]])
        np.minimum.at(label, e[:, 0], low)
        np.minimum.at(label, e[:, 1], low)
        label = label[label]
        if (label == old).all():
            return label


def subset(name, o, data, faces, uv_kind='FLOAT2'):
    """New object with some of the faces of a big mesh."""
    co, vi, uv, start, count, mat = data
    corners = np.concatenate([np.arange(s, s + c) for s, c in zip(start[faces], count[faces])])
    verts, back = np.unique(vi[corners], return_inverse=True)
    me = bpy.data.meshes.new(name)
    ends = np.cumsum(count[faces])
    me.from_pydata(co[verts].tolist(), [], [back[e - c:e].tolist() for e, c in zip(ends, count[faces])])
    layer = me.attributes.new('UVMap', uv_kind, 'CORNER')
    flat = uv[corners] if uv_kind == 'FLOAT2' else np.pad(uv[corners], ((0, 0), (0, 1)))
    layer.data.foreach_set('vector', flat.astype('f').ravel())
    for m in o.data.materials:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', mat[faces])
    me.update()
    q = bpy.data.objects.new(name, me)
    scene.collection.objects.link(q)
    return q


def slim(o, target):
    reduce(o, target)
    return o


# Jacaranda ---------------------------------------------------------------------------------------------------------
tree = sources['jacaranda'][0]
data = arrays(tree)
co, vi, uv, start, count, mat = data
label = loose_parts(tree)
part = label[vi[start]]                              # loose part of each face


def leaf_cards(keep, grow):
    """Each scanned frond becomes one flat card with the same place, size and picture."""
    faces = np.repeat(mat == 2, count)
    corner_part, v, t = np.repeat(part, count)[faces], vi[faces], uv[faces]
    ids, k = np.unique(corner_part, return_inverse=True)
    A = np.column_stack([t, np.ones(len(t))]).astype(float)
    M, B = np.zeros((len(ids), 3, 3)), np.zeros((len(ids), 3, 3))
    np.add.at(M, k, A[:, :, None] * A[:, None, :])
    np.add.at(B, k, A[:, :, None] * co[v][:, None, :])
    X = np.linalg.solve(M + np.eye(3) * 1e-7, B)
    lo, hi = np.full((len(ids), 2), 9.0), np.full((len(ids), 2), -9.0)
    np.minimum.at(lo, k, t)
    np.maximum.at(hi, k, t)
    b = bmesh.new()
    layer = b.loops.layers.uv.new('UVMap')
    for i in rng.choice(len(ids), int(len(ids) * keep), replace=False):
        q = np.array([(lo[i, 0], lo[i, 1]), (hi[i, 0], lo[i, 1]), (hi[i, 0], hi[i, 1]), (lo[i, 0], hi[i, 1])])
        p = np.column_stack([q, np.ones(4)]) @ X[i]
        c = p.mean(0)
        f = b.faces.new([b.verts.new(c + (r - c) * grow) for r in p])
        f.smooth = True
        for l, w in zip(f.loops, q):
            l[layer].uv = w
    return b


thick = np.empty(len(co), 'f')                       # radius of the limb at each vertex
tree.data.attributes['radius'].data.foreach_get('value', thick)
thick = np.where(mat == 0, thick[vi[start]], -1)
wood = np.flatnonzero((mat == 1) & (part == part[mat == 1][0]))     # the scan holds the trunk twice
leaf_slot = slot(tree.data.materials[2], 1024, 'cut', 'Concrete')
for lod, (keep, grow, limbs, trunk_tris, limb_tris) in enumerate(((.11, 2.9, 24000, 2600, 5000), (.026, 5.4, 7000, 500, 1200))):
    limbs = np.sort(np.argsort(-thick)[:limbs])      # thin twigs hide behind the leaves
    b, slots = gather([slim(subset('t', tree, data, wood), trunk_tris), slim(subset('l', tree, data, limbs), limb_tris)])
    attach(b, slots, leaf_cards(keep, grow), [leaf_slot])
    settle(b, height=11.5, sink=.15, base=.05)
    slots.append('TrunkWhite')                       # city trees have a lime-washed foot
    bmesh.ops.bisect_plane(b, geom=list({g for f in b.faces if slots[f.material_index] != leaf_slot for g in (f, *f.edges, *f.verts)}), plane_co=(0, 0, 1.25), plane_no=(0, 0, 1))
    for f in b.faces:
        if slots[f.material_index] != leaf_slot and f.calc_center_median().z < 1.25:
            f.material_index = len(slots) - 1
    o = emit(f'Jacaranda_0_LOD{lod}', b, slots)
    b.free()
    if lod == 0:
        near = o
billboard('Jacaranda_0', near)

# Spruce ------------------------------------------------------------------------------------------------------------
fir = sources['firs'][[o.name for o in sources['firs']].index('fir_tree_01_a_LOD0')]
data = arrays(fir)
co, vi, uv, start, count, mat = data
centre = np.add.reduceat(co[vi], start, axis=0) / count[:, None]
axis = co[np.unique(vi[np.repeat(mat == 1, count)])][:, :2].mean(0)
centre[:, :2] -= axis
angle, reach = np.arctan2(centre[:, 1], centre[:, 0]), np.hypot(centre[:, 0], centre[:, 1])
LENGTH = 3.0
shots = []
for low, high in ((7.2, 8.5), (9.0, 10.2), (10.6, 12.0)):         # one tier of branches from each height, seen from above
    tier = (centre[:, 2] > low) & (centre[:, 2] < high) & (reach > .25) & (reach < LENGTH)
    hist = np.histogram(angle[tier], 72, (-np.pi, np.pi), weights=reach[tier] ** 2)[0]
    at = (np.convolve(np.r_[hist[-3:], hist, hist[:3]], np.ones(7), 'valid').argmax() + .5) / 72 * 2 * np.pi - np.pi
    fan = tier & (np.abs((angle - at + np.pi) % (2 * np.pi) - np.pi) < .52)
    q = subset('branch', fir, data, np.flatnonzero(fan), 'FLOAT_VECTOR')
    q.data.transform(Matrix.Rotation(-at, 4, 'Z') @ Matrix.Translation((-axis[0], -axis[1], 0)))
    shots.append(photograph(q, (LENGTH / 2, 0, 60), (0, 0, 0), LENGTH, 768))
    bpy.data.objects.remove(q)
write_cards('Spruce_cut', shots)


def spruce(height, spread, tiers, fans, rows, seed):
    """Bark stem with tiers of drooping branches, each a curved card that shows a scanned branch."""
    r = np.random.default_rng(seed)
    b = bmesh.new()
    layer = b.loops.layers.uv.new('UVMap')
    rings = []
    sides = 12 if rows > 3 else 6
    for k in range(9):
        h = k / 8
        w = .028 * height * (1 - h) ** .9 * (1 + .5 * math.exp(-h * 40)) * .55 + .01
        rings.append([b.verts.new((w * math.cos(a), w * math.sin(a), h * height - .3)) for a in np.linspace(0, 2 * math.pi, sides, endpoint=False)])
    for j in range(8):
        for i in range(sides):
            f = b.faces.new((rings[j][i], rings[j][(i + 1) % sides], rings[j + 1][(i + 1) % sides], rings[j + 1][i]))
            for l, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[layer].uv = (u / sides * 2, v * height / 12)
    turn = 0
    for t in range(tiers):
        h = .07 + .92 * (t / (tiers - 1)) ** .92
        length = spread * (1 - h) ** .82 * (.55 + .45 * min(1, h / .16)) + .28
        n = max(4, round(fans * (1 - h * .45)))
        turn += 2.4
        for k in range(n):
            a = turn + (k + r.uniform(-.25, .25)) * 2 * math.pi / n
            size = length * r.uniform(.78, 1.12)
            half = size * .5
            lift, sag = -.18 + .75 * h ** 2 + r.uniform(-.08, .08), .30 * (1 - h)
            z, pic = h * height + r.uniform(-.12, .12), r.integers(3)
            grid = []
            for i in range(rows + 1):
                x = i / rows
                out, up = size * x, size * (lift * x - sag * x * x + .10 * x ** 3)
                line = []
                for y in (-1, 0, 1):
                    q = Vector((out, y * half, up - abs(y) * half * .32))
                    q.rotate(Matrix.Rotation(a, 3, 'Z'))
                    line.append(b.verts.new(q + Vector((0, 0, z))))
                grid.append(line)
            for i in range(rows):
                for j in range(2):
                    f = b.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
                    f.material_index = 1
                    for l, (u, v) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                        l[layer].uv = ((pic + min(max(u / rows, .004), .996)) / 3, v / 2)
    for f in b.faces:
        f.smooth = True
    return b


bark = slot(bpy.data.materials['fir_tree_01_bark'], 512, '', 'Concrete')
for v, (height, spread, tiers) in enumerate(((13, 3.5, 44), (16.5, 3.8, 54), (9, 2.8, 32))):
    for lod, (share, fans, rows) in enumerate(((1, 10, 4), (.5, 8, 2))):
        b = spruce(height, spread * (1, 1.12)[lod], int(tiers * share), fans, rows, v)
        o = emit(f'Spruce_{v}_LOD{lod}', b, [bark, 'Spruce_cut'])
        b.free()
        if lod == 0:
            near = o
    billboard(f'Spruce_{v}', near)

# Flower hedge ------------------------------------------------------------------------------------------------------
def bed(count, length, depth, tall):
    """Celandines planted close together."""
    b = bmesh.new()
    b.loops.layers.uv.new('UVMap')
    for k in range(count):
        q, slots = gather([sources['celandine'][k % 5]], flags=[('.', 'cut')])
        lo, hi = bounds(q)
        grow = rng.uniform(.7, 1.05) * tall / (hi[2] - lo[2])
        M = Matrix.Translation((rng.uniform(-.5, .5) * length, rng.uniform(-.5, .5) * depth, 0)) @ Matrix.Rotation(rng.uniform(0, 6.3), 4, 'Z') @ Matrix.Scale(grow, 4)
        bmesh.ops.transform(q, matrix=M @ Matrix.Translation(-Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))), verts=q.verts)
        me = bpy.data.meshes.new('plant')
        q.to_mesh(me)
        q.free()
        b.from_mesh(me)
    return b, slots


b, flower = bed(90, 1.3, .9, .85)
sample = emit('bed', b, flower)
exports.remove(sample)
b.free()
paint(sample.data.materials[0])
write_cards('Hedge_cut', [photograph(sample, (0, -50, .5), (math.pi / 2, 0, 0), 1, 512), photograph(sample, (0, 0, 50), (0, 0, 0), 1, 512)])
for lod, plants in enumerate((5, 0)):
    b, slots = bed(plants, 2.6, .9, .95) if plants else (bmesh.new(), [])
    slots = slots + ['Hedge_cut']
    layer = b.loops.layers.uv.get('UVMap') or b.loops.layers.uv.new('UVMap')
    sheets = [((0, y), z, 0) for y, z in ((-.5, .82), (-.25, .95), (0, 1), (.25, .95), (.5, .82))] if lod == 0 else [((0, -.45), .85, 0), ((0, .45), .85, 0)]
    sheets += [((0, y), .74, 1) for y in ((-.27, .27) if lod == 0 else (0,))]
    for (x, y), z, flat in sheets:
        for k in range(3):
            if flat:
                w = .3 if lod == 0 else .5
                p = [(k - 1.5, y - w, z - .12), (k - .5, y - w, z - .12), (k - .5, y + w, z - .12 + .1), (k - 1.5, y + w, z - .02)]
            else:
                p = [(k - 1.5, y, 0), (k - .5, y, 0), (k - .5, y * .8, z), (k - 1.5, y * .8, z)]
            f = b.faces.new([b.verts.new(q) for q in p])
            f.material_index, f.smooth = len(slots) - 1, True
            for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                l[layer].uv = ((flat + (u if k % 2 else 1 - u)) / 2, v)
    emit(f'Hedge_0_LOD{lod}', b, slots)
    b.free()

# Street buildings and furniture ------------------------------------------------------------------------------------
hero('Halte', sources['halte'], None, 1200, height=3.6)
hero('Warung', sources['warung'], 26000, 5000, height=4.8, size=2048)
hero('Kios', sources['kios'], 30000, 7000, height=5.2, size=2048)
for image in {i for o in sources['crane'] for m in o.data.materials for i in images(m) if i}:
    image.name = 'Crane' + image.name            # its material is called Material001, like one of the theme towers
hero('Crane', sources['crane'], None, 7000, height=64)
hero('Flats', sources['flats'], None, 4000, height=30, plain='GlassDark')
hero('Offices', [o for o in sources['offices'] if not o.name.startswith(('Concrete_Floor', 'Antenna'))], None, 5000, height=78, flags=[('Glass', '')])


def road_sign(half):
    """Green board on a pipe frame that spans the road. half: which board of the sheet, bottom or top."""
    b, slots = bmesh.new(), ['RoadSign']
    layer = b.loops.layers.uv.new('UVMap')
    for x in (-11.4, 11.4):
        box(b, slots, (x - .16, -.16, -.5), (x + .16, .16, 7.9), 'Rail')
        box(b, slots, (x - .45, -.45, -.3), (x + .45, .45, .3), 'Concrete')
    for z in (6.3, 7.7):
        box(b, slots, (-11.4, -.1, z - .09), (11.4, .1, z + .09), 'Rail')
    for x in np.arange(-11.4, 11.3, 1.9):
        box(b, slots, (x - .05, -.06, 6.3), (x + .05, .06, 7.7), 'Rail')
    box(b, slots, (-5.6, -.3, 5.65), (5.6, -.12, 8.45), 'Rail')
    f = b.faces.new([b.verts.new((x, -.32, z)) for x, z in ((-5.6, 5.65), (5.6, 5.65), (5.6, 8.45), (-5.6, 8.45))])
    for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[layer].uv = (u, (v + half) / 2)
    return b, slots


for v in range(2):
    b, slots = road_sign(v)
    emit(f'RoadSign_{v}', b, slots)
    b.free()

b, slots = bmesh.new(), ['PaintOrange', 'PaintCream']  # marks the road edge in deep snow
b.loops.layers.uv.new('UVMap')
for k, (lo, hi) in enumerate(((-.6, 1.5), (1.5, 1.75), (1.75, 2.1))):
    ring = bmesh.ops.create_cone(b, cap_ends=True, segments=14, radius1=.045, radius2=.045, depth=hi - lo, matrix=Matrix.Translation((0, 0, (lo + hi) / 2)))
    for f in {f for v in ring['verts'] for f in v.link_faces}:
        f.material_index = k % 2
        f.smooth = True
emit('SnowPole_0_LOD0', b, slots)
emit('SnowPole_0_LOD1', b, slots)
b.free()

export()
