"""Scenery for the five character tracks.
Run: Blender -b --factory-startup -P make_themes.py"""
import os, sys
sys.path.append(os.path.dirname(__file__))
import scenery
from scenery import *


def blinds(g):
    """Whitehall's pale window blinds, about half of them, without the limestone storeys in one corner of the sheet."""
    c = g[..., :3]
    mask = (c.min(-1) > .62) & (c.max(-1) - c.min(-1) < .16)
    n = len(g)
    v, u = np.mgrid[0:n, 0:n] / n
    some = np.random.default_rng(3).random((40, 40)) < .5
    return mask & some[(v * 40).astype(int), (u * 40).astype(int)] & ((u > .54) | (v < .8)) & ((u < .54) | (v < .5) | (v < .88) & (u < .89))


scenery.SHINE = {'Material.090': blinds}


# Slots for the saloon's untextured materials
PAINTS = {'glass|interior': 'GlassDark', 'iron|brass': 'Rail', 'oxblood': 'PaintRed', '.': 'PaintCream'}


# Lantern Hill ------------------------------------------------------------------------------------------------------
jp = {o.name: o for o in sources['jptown']}
PLAZA = Vector((-24, -27))


def facing(objs):
    """Angle that turns a house so the side nearest the plaza looks along -Y."""
    p = np.array([(o.matrix_world @ v.co)[:2] for o in objs for v in o.data.vertices])
    best = min(np.radians(np.arange(0, 90, 1)), key=lambda a: np.prod(np.ptp(p @ np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]), axis=0)))
    c = Vector((p.min(0) + p.max(0)) / 2)
    out = max((Vector((math.cos(best + k * math.pi / 2), math.sin(best + k * math.pi / 2))) for k in range(4)), key=lambda d: d.dot(PLAZA - c))
    return math.degrees(-math.pi / 2 - math.atan2(out.y, out.x))


for i, keys in enumerate(('YGJ_Front', 'IZK_Roof', 'BAL_Signs', 'KRK_Ground', 'KBN_Front', 'PCH_Ground', 'BKG_Front')):
    parts = [o for n, o in jp.items() if n.startswith(keys)]
    hero(f'JpHouse_{i}', parts, 26000, 6500, boxy=True, turn=facing(parts), height=max((o.matrix_world @ Vector(c)).z for o in parts for c in o.bound_box) * .62, flags=[('.', 'glow')])
hero('JpLamp', [jp['SLP_StreetLamp.001_SLP_M_OSWarm_0']], 4100, 1500, boxy=True, height=7.6, flags=[('.', 'glow')])
hero('JpPole', [jp['SLP_UtilityPole_SLP_M_OSWarm_0']], 5000, 2500, boxy=True, height=15, flags=[('.', 'glow')])
hero('JpSign_0', [jp['NSP_SnackPost_NSP_M_OSWarm_0']], 5000, 2000, boxy=True, height=8.5, flags=[('.', 'glow')])
hero('JpSign_1', [jp['NSP_ToriPole_NSP_M_OSWarm_0']], 5000, 2000, boxy=True, height=9.5, flags=[('.', 'glow')])
hero('Torii', sources['torii'], 9000, 2500, height=36, size=2048, M=Matrix.Diagonal((1.55, 1, 1, 1)))
hero('Pagoda', sources['pagoda'], 24000, 5000, height=46, size=2048, turn=0)
plant('MapleTree_0', sources['maple'], (None, 1, 5000), (None, .3, 900), [('Material_1', 'cut')], height=9.5, sink=.3, base=.06)

# Clover Run --------------------------------------------------------------------------------------------------------
b, slots = gather(sources['barn'])
settle(b, height=10, sink=.2)
emit('Barn', b, slots)
b.free()
mill = {o.data.materials[0].name: o for o in sources['windmill']}
SPOKES = mill.pop('MillSpokes')
b, slots = gather(list(mill.values()))
lo, hi = bounds(b)
b.free()
k, sink = 22 / (hi[2] - lo[2]), 4.2                                 # the lowest metres stood in a pond
turn = Matrix.Rotation(math.radians(90), 4, 'Z')
hero('Windmill', list(mill.values()), 7400, 1500, height=22, turn=90, sink=sink)
b, slots = gather([SPOKES])                                         # the sails turn on their own, about the hub
low, high = bounds(b)
hub = Vector((low + high) / 2)
bmesh.ops.transform(b, matrix=Matrix.Scale(k, 4) @ turn @ Matrix.Translation(-hub), verts=b.verts)
emit('Sails', b, slots)
b.free()
hub = turn @ (float(k) * (hub - Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))))
print('HUB', [round(x, 2) for x in hub - Vector((0, 0, sink))])
hero('HayBale', sources['hay'], 3000, 500, width=2.0)
hero('Tractor', sources['tractor'], 16000, 2500, height=3.6)
hero('Carrot', [o for o in sources['carrot'] if '009' not in o.name and not o.name.endswith('0.001')], 12000, 4500, height=8, sink=2.6, M=Matrix.Diagonal((1.8, 1.8, 1, 1)))
oaks = {o.name: o for o in sources['oaks']}
for v, k in enumerate(('', '.004', '.008')):
    plant(f'Oak_{v}', [oaks[f'trunk{k}_0'], oaks[f'treetop{k}_0']], (None, 1, None), (None, .32, 400), [('branch', 'cut')], height=(12, 10, 13.5)[v], sink=.3, base=.05)

# Redhorn Canyon ----------------------------------------------------------------------------------------------------
for v, n in enumerate(('cactus1', 'cactus2')):
    plant(f'Cactus_{v}', [o for o in sources[n] if 'spines' not in o.name], (3400, 1, None), (1200, 1, None), [], card=False, height=(6.5, 7.5)[v], sink=.15)
small = 'shingles|nail heads|soil|stones|joists|lamps|lantern|linen|Hitching|flue'
inn = [o for o in sources['saloon'] if not re.search(small, f'{o.parent.parent.name} {o.parent.name}')]
b, slots = gather(inn, plain=PAINTS)
bmesh.ops.remove_doubles(b, verts=b.verts, dist=.025)               # closes the bevels that every plank has
flatten(b)
settle(b, height=11)
emit('Saloon', b, slots)
b.free()
for v, (sx, sy, sz, turn) in enumerate(((1, 1, 1, 0), (1.35, .8, .75, 110), (.8, .95, 1.45, 215))):
    M = Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Diagonal((sx, sy, sz, 1))
    plant(f'Boulder_{v}', sources['namaqualand_boulder_04_LOD0'], (3200, 1, None), (900, 1, None), [], card=False, M=M, sink=.25)


def rock(name, shape, res, target, low):
    """Layered sandstone made here: shape(u, v) gives a closed tube, noise and strata carve it."""
    nu, nv = res
    b = bmesh.new()
    layer = b.loops.layers.uv.new('UVMap')
    grid = [[b.verts.new(shape(i / nu, j / (nv - 1))) for i in range(nu)] for j in range(nv)]
    for j in range(nv - 1):
        for i in range(nu):
            b.faces.new((grid[j][i], grid[j][(i + 1) % nu], grid[j + 1][(i + 1) % nu], grid[j + 1][i]))
    b.faces.new(grid[-1])
    b.faces.new(grid[0][::-1])
    b.normal_update()
    move = {}
    for v in b.verts:
        p = v.co
        strata = math.sin(p.z * 1.5 + 1.2 * noise.noise(p * .15)) * .45 + math.sin(p.z * 4.1) * .16
        big = noise.fractal(p * .11, 1, 2, 5) * 2.2
        flat = 1 - abs(v.normal.z)
        move[v] = v.normal * ((strata + big * .6) * flat + big * .4)
    for v, d in move.items():
        v.co += d
    for f in b.faces:
        f.smooth = True
        for l in f.loops:
            l[layer].uv = l.vert.co.xz / 4
    emit(name, b, ['Cliff'], target)
    emit(name + '_LOD1', b, ['Cliff'], low)
    b.free()


def arch(u, v):
    leg = .16                                        # straight foot below each end, long enough for sloping ground
    a = math.pi * min(max((v - leg) / (1 - 2 * leg), 0), 1)
    c = Vector((-23 * math.cos(a), 0, 17 * math.sin(a) - 1 - 13 * max(leg - v, v - 1 + leg, 0) / leg))
    out = Vector((-math.cos(a), 0, math.sin(a) * .8)).normalized()
    r = 4.6 + 3.2 * abs(math.cos(a)) ** 2
    q = u * 2 * math.pi
    return c + out * r * math.cos(q) + Vector((0, 1, 0)) * r * 1.15 * math.sin(q)


def spire(h, w, seed):
    def f(u, v):
        q = u * 2 * math.pi
        r = w * (1.25 - .75 * v + .28 * noise.noise(Vector((seed, v * 7, 0))) + .3 * math.exp(-((v - .86) / .09) ** 2)) * (1 if v < .985 else .5)
        return Vector((r * math.cos(q), r * .85 * math.sin(q), v * h - 2))
    return f


rock('Arch', arch, (56, 150), 15000, 3000)
for v, (h, w) in enumerate(((26, 5.5), (17, 4), (34, 9))):
    rock(f'Spire_{v}', spire(h, w, v * 9.7), (56, 90), 8000, 1500)

# Midnight Precinct -------------------------------------------------------------------------------------------------
for v, height in enumerate((22, 18, 25)):
    building(f'Block_{v}', sources['nyc'], '^(?!Glass)' if v == 0 else '^(?!Glass|Sign)', '^Glass', height, (13000, 5000), plain='GlassDark')
building('Block_3', sources['kinnaird'], '.', None, 23, (22000, 12000), size=2048, flags=[('.', 'glow')])
building('Block_4', sources['downtown'], '^(?!Transl)', '^Transl', 24, (24000,), .66, plain='PaintRed')
building('Block_5', sources['whitehall'], '.', None, 58, (16000,), flags=[('090', 'glow')])
for k in range(2):                                   # each skyscraper twice, at another height and with other rooms lit
    building(f'Tower_{k * 3}', sources['atlanta'], '^Material', '^Windows', (86, 64)[k], (5000,), .94, boxy=True)
    building(f'Tower_{k * 3 + 1}', sources['london'], r'^(Top_Piece|Concrete_Pillar)|Facade\.008', ' Glass_Generic_Glass', (112, 92)[k], (5000,), .5, boxy=True)
    building(f'Tower_{k * 3 + 2}', sources['singapore'], '^(GLASS_BUILDING|Trimsheet|temp)', '^Emmsive', (96, 72)[k], (9000,), .3, boxy=True, lit=False, flags=[('Emmsive', 'glow')])
hero('PoliceCar', sources['police'], 14000, 2200, height=1.9, flags=[('GlassLights', 'soft')])
hero('StreetLamp', sources['street_lamp_01'], 3400, 1300, height=7.4, size=512, flags=[('glass|bulb', 'bulb')])

# Captain's bayou ---------------------------------------------------------------------------------------------------
plant('Cypress_0', sources['cypress1'], (None, 1, None), (None, .35, 500), [('needles|mousse', 'cut')], height=24, sink=1.2, base=.05)
plant('Cypress_1', sources['cypress2'], (None, 1, None), (None, .35, 600), [('Leaves|Fronds', 'cut')], height=21, sink=1.6, base=.05)
hero('Shack', sources['swampshack'], 14000, 2500, height=9, turn=90)
hero('Cabin', sources['cabin'], 4400, 900, height=7, turn=0)
hero('Boat', sources['boat'], 6000, 900, height=1.25, sink=.35)

export()
