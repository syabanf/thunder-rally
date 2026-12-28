"""Builds the five themed karts (boat, chariot, hot rod, sarcophagus, coffin) from scanned parts, one donor race kart and turned metalwork.
Writes raw/kart_spirits.blend for process_kart.py. Metres, facing -Y, wheels on z = 0.
Run: Blender -b --factory-startup -P make_karts.py"""
import bpy, bmesh, math, os, random, sys
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from kartlib import *

PAINT = (.62, .02, .02)                        # CarPaint recolours red areas
DONOR = Matrix.Translation((0, 0, .13)) @ Matrix.Scale(1.28, 4) @ Matrix.Translation((0, -1.2, 0))
FRONT, REAR = -.86, .96                        # axles
STEERING, SEAT, FLOOR = 'defaultMaterial.094', 'defaultMaterial.110', 'defaultMaterial.108'
WHEEL_PARTS, POD, NOSE, BUMPER = 'defaultMaterial.101', 'defaultMaterial.103', ('defaultMaterial.109', 'defaultMaterial.100'), 'defaultMaterial.102'
SKIP = (WHEEL_PARTS, POD, *NOSE, BUMPER, 'defaultMaterial.104')

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
source = {o.name: o for f in ('kart_parts.blend', 'spirits.blend') for o in append(f)}
kart = None


def material(name, color, metallic, roughness):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        for key, v in (('Base Color', (*color, 1)), ('Metallic', metallic), ('Roughness', roughness)):
            bsdf(m).inputs[key].default_value = v
    return m


paint = lambda: material('Paint', PAINT, 0, .3)
gold = lambda: material('Gold', (.95, .58, .16), 1, .27)
bronze = lambda: material('Bronze', (.52, .30, .11), 1, .36)
iron = lambda: material('Iron', (.055, .05, .052), 1, .42)
steel = lambda: material('Steel', (.5, .5, .52), 1, .28)
rubber = lambda: material('Rubber', (.018, .018, .02), 0, .85)
wood = lambda: material('Wood', (.30, .19, .115), 0, .62)
linen = lambda: material('Linen', (.80, .77, .68), 0, .85)
bone = lambda: material('Bone', (.72, .66, .53), 0, .55)
horn = lambda: material('Horn', (.07, .055, .045), 0, .35)


def add(o, name, mat=None):
    """Puts a part under the current kart."""
    o.name = name
    if mat:
        o.data.materials.clear()
        o.data.materials.append(mat)
        o.data.polygons.foreach_set('material_index', np.zeros(len(o.data.polygons), 'i'))
    for uv in o.data.uv_layers[1:]:
        o.data.uv_layers.remove(uv)
    if not o.data.uv_layers:
        o.data.uv_layers.new()
    o.data.uv_layers[0].name = 'UVMap'
    select([o])
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
    o.parent = kart
    return o


def mesh(verts, faces, name, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    select([o])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return add(o, name, mat)


def lathe(profile, name, mat, at=Matrix(), seg=48):
    """Turns (radius, height) points about Z."""
    n = len(profile)
    verts = [at @ Vector((r * math.cos(a), r * math.sin(a), h)) for a in (math.tau * i / seg for i in range(seg)) for r, h in profile]
    faces = [(i * n + j, (i + 1) % seg * n + j, (i + 1) % seg * n + j + 1, i * n + j + 1) for i in range(seg) for j in range(n - 1)]
    return mesh(verts, faces, name, mat)


def tube(points, radius, name, mat, seg=14, closed=False):
    """A round bar along points; radius is a number or a function of 0..1."""
    p = [Vector(q) for q in points]
    size = radius if callable(radius) else lambda t: radius
    verts, side, n = [], None, len(p)
    for i, q in enumerate(p):
        d = ((p[(i + 1) % n] - p[i - 1]) if closed else (p[min(i + 1, n - 1)] - p[max(i - 1, 0)])).normalized()
        side = (side - d * side.dot(d)).normalized() if side else d.orthogonal().normalized()
        up, r = d.cross(side), size(i / (n - 1))
        verts += [q + (side * math.cos(a) + up * math.sin(a)) * r for a in (math.tau * k / seg for k in range(seg))]
    faces = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) % n * seg + (k + 1) % seg, (i + 1) % n * seg + k) for i in range(n if closed else n - 1) for k in range(seg)]
    if not closed:
        faces += [tuple(range(seg)), tuple(range((n - 1) * seg, n * seg))]
    return mesh(verts, faces, name, mat)


def curve(points, n=24):
    """Smooth line through points (Catmull-Rom)."""
    p = [Vector(q) for q in points]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for t in (k / n for k in range(n)):
            a, b, c, d = p[i - 1:i + 3]
            out.append((b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t ** 3) / 2)
    return out + [p[-2]]


def spike(at, direction, length, radius, mat):
    turn = Vector(direction).to_track_quat('Z', 'Y').to_matrix().to_4x4()
    return lathe([(radius * 1.35, 0), (radius * 1.35, .012), (radius, .02), (radius * .62, length * .5), (radius * .25, length * .85), (0, length)], 'Spike', mat, Matrix.Translation(at) @ turn, 20)


def chain(points, link, mat):
    """Interlocked links along a line."""
    line = curve(points, 60)
    step, last, count = link * 1.45, line[0], 0
    for i, q in enumerate(line):
        if (q - last).length < step and i:
            continue
        d = (line[min(i + 1, len(line) - 1)] - line[max(i - 1, 0)]).normalized()
        turn = d.to_track_quat('X', 'Z').to_matrix().to_4x4() @ Matrix.Rotation(math.pi / 2 * (count % 2) + .5, 4, 'X')
        ring = [Matrix.Translation(q) @ turn @ Vector((math.cos(a) * link, math.sin(a) * link * .6, 0)) for a in (math.tau * k / 16 for k in range(16))]
        tube(ring, link * .2, 'Link', mat, 8, True)
        last, count = q, count + 1


def take(names, where, name, mat=None, limit=None, cut=None):
    """Copies scanned parts into the kart. cut: function of a face centre; true removes the face."""
    o = join(flatten([source[n] for n in ([names] if isinstance(names, str) else names)], Vector()), name)
    o.data.transform(where)
    if limit:                                  # scans arrive with split edges, which would tear when reduced
        select([o])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.remove_doubles(threshold=2e-4)
        bpy.ops.object.mode_set(mode='OBJECT')
        reduce(o, limit)
    if cut:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if cut(f.calc_center_median())], context='FACES')
        bm.to_mesh(o.data)
        bm.free()
    return add(o, name, mat)


def lift(o, gain):
    """Brightens the colour maps of a scanned part: old wood arrives near black."""
    for m in o.data.materials:
        tree, color = m.node_tree, bsdf(m).inputs['Base Color']
        if color.links and color.links[0].from_node.type != 'HUE_SAT':
            node = tree.nodes.new('ShaderNodeHueSaturation')
            node.inputs['Value'].default_value = gain
            tree.links.new(color.links[0].from_socket, node.inputs['Color'])
            tree.links.new(node.outputs[0], color)


def base(name):
    return Matrix.Translation(-source[name].matrix_world.translation)


def children(name):
    return [c.name for c in source[name].children_recursive if c.type == 'MESH']


def slice_y(o, *at):
    """Edge loops across the body, so a cut runs straight."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for y in at:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, y, 0), plane_no=(0, 1, 0))
    bm.to_mesh(o.data)
    bm.free()


def wheel(x, y, r, width, rim, spokes, hub=None, spoked=True):
    """Grooved tyre on a spoked or dished rim, axle along X."""
    side = math.copysign(1, x)
    at = Matrix.Translation((x, y, r)) @ Matrix.Rotation(math.pi / 2 * side, 4, 'Y')
    w, inner = width / 2, r * .70
    tread = [(r * .985, -w * .8)]
    for g in (-.45, 0, .45):
        tread += [(r, (g - .10) * width), (r * .955, (g - .07) * width), (r * .955, (g + .07) * width), (r, (g + .10) * width)]
    tyre = [(inner, -w * .8), (r * .80, -w), (r * .93, -w * .98)] + sorted(tread, key=lambda p: p[1]) + [(r * .985, w * .8), (r * .93, w * .98), (r * .80, w), (inner, w * .8)]
    lathe(tyre, 'Wheel_tyre', rubber(), at, 56)
    lathe([(inner * 1.01, -w * .8), (inner * .93, -w * .82), (inner * .88, -w * .5), (inner * .88, w * .5), (inner * .93, w * .82), (inner * 1.01, w * .86)], 'Wheel_rim', rim, at, 48)
    lathe([(0, -w * .5), (r * .17, -w * .5), (r * .17, w * .55), (r * .13, w * .75), (r * .15, w * .85), (r * .10, w * 1.05), (0, w * 1.1)], 'Wheel_hub', hub or rim, at, 28)
    if not spoked:
        lathe([(r * .15, w * .3), (inner * .5, w * .55), (inner * .9, w * .45)], 'Wheel_dish', rim, at, 40)
    for i in range(spokes):
        a = math.tau * i / spokes
        p = lambda q, h=0: at @ Vector((math.cos(a) * q, math.sin(a) * q, h))
        if spoked:
            tube([p(r * .14 + (inner * .90 - r * .14) * t) for t in (k / 10 for k in range(11))], lambda t: r * (.030 + .022 * math.sin(math.pi * t) ** 2 + .016 * (abs(t - .5) < .07)), 'Wheel_spoke', rim, 10)
        else:
            spike(p(inner * .68, w * .48), at.to_3x3() @ Vector((0, 0, 1)), .07, .018, steel())


def wheels(rim, spokes, hub=None, spoked=True, front=.30, rear=.37, track=.86):
    for x in (track, -track):
        wheel(x, FRONT, front, .24, rim, spokes, hub, spoked)
        wheel(x * 1.03, REAR, rear, .33, rim, spokes, hub, spoked)
    for y, r in ((FRONT, front), (REAR, rear)):
        tube([(-track, y, r), (track, y, r)], .028, 'Axle', steel())


def start(name, seat):
    """Chassis, engine, seat and steering wheel from the donor race kart."""
    global kart
    kart = bpy.data.objects.new('KART_' + name, None)
    scene.collection.objects.link(kart)
    where = DONOR @ base('K_racekart')
    for n in children('K_racekart'):
        if n in SKIP or n == SEAT:
            continue
        take(n, where, 'Steer' if n == STEERING else 'Chassis')
    take(SEAT, where, 'Seat', seat)


def fan(center, r0, r1, a0, a1, count, thick, mat, name='Ray', shape=.8):
    """Petals or sun rays standing in the XZ plane, spread between two angles."""
    c = Vector(center)
    for i in range(count):
        a = a0 + (a1 - a0) * i / (count - 1)
        d, s = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
        half = (r0 + r1) / 2 * abs(a1 - a0) / (count - 1) / 2 * .96
        petal(c + d * r0, d * (r1 - r0), s * half, Vector((0, thick, 0)), mat, name, shape)


def petal(root, along, side, lift, mat, name='Petal', shape=.8, rows=9, cols=6):
    """A pointed, cupped leaf with thickness."""
    verts, faces = [], []
    for face in (1, -1):
        for i in range(rows + 1):
            t = i / rows
            w = math.sin(math.pi * min(t * .62 + .32, 1)) ** shape
            for j in range(cols + 1):
                u = j / cols * 2 - 1
                verts.append(Vector(root) + along * t + side * u * w + lift * (face * .35 * (1 - u * u) * (1 - t * .7) + .6 * math.sin(math.pi * t) * (1 - u * u)))
    n = (rows + 1) * (cols + 1)
    for f in (0, n):
        faces += [(f + i * (cols + 1) + j, f + i * (cols + 1) + j + 1, f + (i + 1) * (cols + 1) + j + 1, f + (i + 1) * (cols + 1) + j) for i in range(rows) for j in range(cols)]
    return mesh(verts, faces, name, mat)


def tub(sections, thick, name, mat):
    """An open hull. sections: (y, half width, bottom z, rim z, bulge)."""
    seg, verts = 24, []
    for y, w, low, top, bulge in sections:
        for k in range(seg + 1):
            a = math.pi * k / seg
            c, s = -math.cos(a), math.sin(a)
            verts.append((math.copysign(abs(c) ** bulge, c) * w, y, top - (top - low) * s ** bulge))
    faces = [(i * (seg + 1) + k, i * (seg + 1) + k + 1, (i + 1) * (seg + 1) + k + 1, (i + 1) * (seg + 1) + k) for i in range(len(sections) - 1) for k in range(seg)]
    o = mesh(verts, faces, name, mat)
    apply_modifier(o, 'SUBSURF', levels=1)
    apply_modifier(o, 'SOLIDIFY', thickness=thick, offset=0)
    return o


def cloth(corner, along, down, name, mat, waves=3, depth=.03, rows=16, cols=26):
    """Hanging cloth with folds."""
    a, d = Vector(along), Vector(down)
    out = a.cross(d).normalized()
    verts = [Vector(corner) + a * (i / cols) + d * (j / rows) + out * math.sin(i / cols * math.tau * waves + j * .12) * depth * (.35 + j / rows) for j in range(rows + 1) for i in range(cols + 1)]
    faces = [(j * (cols + 1) + i, j * (cols + 1) + i + 1, (j + 1) * (cols + 1) + i + 1, (j + 1) * (cols + 1) + i) for j in range(rows) for i in range(cols)]
    o = mesh(verts, faces, name, mat)
    apply_modifier(o, 'SOLIDIFY', thickness=.012)
    return o


def boat():
    start('jesus', linen())
    where = Matrix.Translation((0, .02, .27)) @ Matrix.Diagonal((1.12, 1.12, 1.22, 1)) @ base('K_boat')
    keep = [n for n in children('K_boat') if not n.startswith(('Bench', 'Paddle'))]
    hull = take(keep, where, 'Hull')
    lift(hull, 1.8)
    tree, rim = BVHTree.FromObject(hull, bpy.context.evaluated_depsgraph_get()), []
    for y in np.linspace(-1.50, 1.56, 26):                                    # the painted rail follows the top edge
        hits = [h for z in np.arange(.95, .5, -.01) if (h := tree.ray_cast(Vector((2, y, z)), Vector((-1, 0, 0)))[0])]
        rim.append((hits[0].x + .012, y, hits[0].z - .035))
    for s in (1, -1):
        tube(curve([(x * s, y, z) for x, y, z in rim], 3), .034, 'Rail', paint(), 12)
        tube(curve([(x * s * .985, y, z - .10) for x, y, z in rim], 3), .016, 'Rope', linen(), 8)
        lift(lay_along('PaddleL_PBR_0', Matrix.Translation((s * .70, .12, .82)) @ Matrix.Rotation(math.radians(86), 4, 'X') @ Matrix.Rotation(math.pi / 2, 4, 'Z'), 1.9, 'Oar'), 1.8)
        for y in (-.45, .55):
            tube([(s * .70 + .05 * math.cos(a), y, .80 + .05 * math.sin(a)) for a in (math.tau * k / 18 for k in range(18))], .014, 'Oarlock', gold(), 8, True)
    cloth((-.50, 1.18, .82), (1.0, 0, 0), (0, .46, -.14), 'Cloth', linen(), 4, .02)
    cloth((-.50, 1.64, .66), (1.0, 0, 0), (0, .03, -.24), 'Cloth', paint(), 4, .02)
    # Furled sail on its yard, laid along the stern
    tube([(-.72, 1.30, .98), (.72, 1.30, .98)], .026, 'Yard', wood())
    tube([(-.62 + 1.24 * t, 1.30, .955 - .02 * math.sin(math.pi * t)) for t in (k / 60 for k in range(61))], lambda t: .052 + .020 * math.sin(math.pi * t) + .008 * math.sin(t * 60), 'Sail', linen(), 18)
    for x in (-.45, -.15, .15, .45):
        tube([(x, 1.30 + .085 * math.cos(a), .965 + .085 * math.sin(a)) for a in (math.tau * k / 20 for k in range(20))], .010, 'Lashing', wood(), 8, True)
    for x in (-.5, .5):
        tube([(x, 1.34, .55), (x, 1.31, .98)], .024, 'Post', wood())
    bow = [h for z in np.arange(.36, 1.1, .02) if (h := tree.ray_cast(Vector((0, -3, z)), Vector((0, 1, 0)))[0]) and h.y < 0]
    tube([*((0, h.y - .01, h.z) for h in bow), *((0, bow[-1].y - .01 - .012 * k + .005 * k * k, bow[-1].z + .05 * k) for k in (1, 2, 3, 4))], lambda t: .045 - .012 * t, 'Stem', wood())
    wheels(wood(), 10, gold())


def chariot():
    start('hanoman', paint())
    hull = [(-1.42, .16, .42, .66, .75), (-1.15, .40, .30, .74, .7), (-.70, .56, .25, .76, .62), (0, .62, .24, .74, .6), (.60, .64, .26, .82, .6), (1.10, .56, .34, .98, .65), (1.34, .44, .46, 1.02, .75)]
    tub(hull, .035, 'Hull', gold())
    line = curve([(w, y, top) for y, w, _, top, _ in hull], 10)
    for s in (1, -1):
        tube([(p.x * s, p.y, p.z) for p in line], .034, 'Rail', paint(), 12)
        tube([(p.x * s * 1.03, p.y, p.z - .075) for p in line], .016, 'Bead', gold(), 10)
        for i in range(4, len(line) - 5, 3):                                  # two rows of lotus petals
            p, d = line[i], (line[i + 1] - line[i - 1]).normalized()
            out = Vector((d.y, -d.x, 0)).normalized()
            q = Vector((p.x * s * 1.015, p.y, p.z - .12))
            o = Vector((out.x * s, out.y, 0)) * .055
            petal(q, Vector((-.015 * s, 0, -.23)), Vector((d.x * s, d.y, d.z)) * .066, o, gold())
            petal(q + Vector((-.004 * s, 0, -.13)), Vector((-.05 * s, 0, -.20)), Vector((d.x * s, d.y, d.z)) * .066, o * .8, bronze())
        g = Matrix.Translation((s * .80, .10, .60)) @ Matrix.Rotation(math.radians(-6), 4, 'X') @ Matrix.Rotation(math.pi / 2, 4, 'X')
        lay_along(next(k for k in source if k.startswith('Gada_Low')), g, 1.25, 'Gada')
    fan((0, 1.36, .92), .16, .60, math.radians(-12), math.radians(192), 17, .05, gold())
    fan((0, 1.33, .92), .10, .34, math.radians(-12), math.radians(192), 13, .05, paint())
    lathe([(0, .05), (.07, .045), (.13, .02), (.17, .03), (.19, 0), (.17, -.03), (0, -.03)], 'Sun', gold(), Matrix.Translation((0, 1.31, .92)) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
    lathe([(0, .30), (.02, .28), (.035, .22), (.075, .17), (.095, .10), (.08, .04), (.11, 0), (.09, -.03), (0, -.03)], 'Finial', gold(), Matrix.Translation((0, -1.40, .67)) @ Matrix.Rotation(math.radians(24), 4, 'X'))
    tube([(.42, 1.30, .8), (.42, 1.42, 2.05)], .016, 'Pole', gold())
    lathe([(0, .10), (.03, .05), (.022, .02), (.03, 0), (0, -.01)], 'Tip', gold(), Matrix.Translation((.42, 1.42, 2.05)), 20)
    flag = [(.42, 1.42 + .55 * u, 2.0 - v * .34 * (1 - u) - .17 * u) for v in (j / 8 for j in range(9)) for u in (i / 18 for i in range(19))]
    flag = [(x + .05 * math.sin((y - 1.42) * 14) * (y - 1.42) * 1.8, y, z) for x, y, z in flag]
    o = mesh(flag, [(j * 19 + i, j * 19 + i + 1, (j + 1) * 19 + i + 1, (j + 1) * 19 + i) for j in range(8) for i in range(18)], 'Pennant', paint())
    apply_modifier(o, 'SOLIDIFY', thickness=.008)
    wheels(gold(), 12, paint())


def lay_along(name, where, length, part):
    """A long scanned part turned so its blade or head points down Z, scaled to a length."""
    o = flatten([source[name]], Vector())[0]
    v = coords(o)
    center = v.mean(0)
    axis = Vector(np.linalg.svd(v[::max(1, len(v) // 2000)] - center, full_matrices=False)[2][0].tolist())
    span = (v - center) @ np.array(axis)
    axis *= 1 if span.max() > -span.min() else -1                             # the thin handle reaches further from the mean
    middle = center + np.array(axis) * float(span.max() + span.min()) / 2 * (1 if span.max() > -span.min() else -1)
    turn = axis.to_track_quat('-Z', 'Y').to_matrix().to_4x4().inverted()
    o.data.transform(where @ Matrix.Scale(length / float(np.ptp(span)), 4) @ turn @ Matrix.Translation(-Vector(middle.tolist())))
    add(o, part)
    return o


def hotrod():
    start('baphomet', material('Leather', (.05, .012, .012), 0, .5))
    where = DONOR @ base('K_racekart')
    for n, m in ((POD, paint()), (NOSE[0], iron()), (NOSE[1], paint()), (BUMPER, iron())):
        o = take(n, where, 'Panel', m)
    skull = Matrix.Translation((0, -1.46, .50)) @ Matrix.Rotation(math.radians(10), 4, 'X') @ Matrix.Scale(1.25, 4) @ Matrix.Translation((0, .15, -.30)) @ base('K_goatskull')
    take(children('K_goatskull'), skull, 'Skull', bone(), 26000)
    for s in (1, -1):
        path = curve([(s * .10, -1.26, .88), (s * .26, -1.18, 1.00), (s * .48, -1.08, .99), (s * .66, -1.10, .84), (s * .70, -1.26, .68), (s * .60, -1.42, .62), (s * .50, -1.42, .72)], 16)
        tube(path, lambda t: (.085 * (1 - t) ** .8 + .006) * (1 + .09 * math.sin(t * 150)), 'Horn', horn(), 18)
        for k in range(4):                                                    # stacks behind the seat
            y = .42 + k * .17
            tube(curve([(s * .42, y, .52), (s * .62, y + .02, .60), (s * .70, y + .06, .86), (s * .76, y + .16, 1.12)], 10), lambda t: .050 + .012 * (t > .9), 'Stack', iron(), 18)
            lathe([(.062, -.03), (.070, 0), (.056, .012), (.052, -.03)], 'Lip', steel(), Matrix.Translation((s * .765, y + .17, 1.13)) @ Vector((s * .06, .10, .26)).to_track_quat('Z', 'Y').to_matrix().to_4x4(), 24)
        for y in (-.36, -.20, -.04, .12, .28):
            spike((s * .97, y, .48), (s, -.25, .55), .17, .034, steel())
        for y, z in ((1.05, .95), (.90, 1.05)):
            spike((s * .30, y, z), (s * .4, .8, 1), .20, .036, steel())
        chain([(s * .40, -1.34, .40), (s * .78, -.98, .66), (s * .92, -.40, .62), (s * .98, .15, .50)], .040, iron())
    for x in (-.45, -.15, .15, .45):
        spike((x, 1.47, .42), (x * .4, 1, .15), .18, .036, steel())
    back = [(-.34, .86, .50), (-.36, .95, .85), (-.22, 1.02, 1.12), (0, 1.05, 1.20), (.22, 1.02, 1.12), (.36, .95, .85), (.34, .86, .50)]
    tube(curve(back, 10), .040, 'Hoop', iron(), 16)
    wheels(iron(), 8, paint(), False, rear=.40)


def sarcophagus():
    start('anubis', paint())
    where = Matrix.Translation((0, -.05, .24)) @ Matrix.Diagonal((1.30, 1.22, 1.05, 1)) @ Matrix.Rotation(-math.pi / 2, 4, 'Z') @ Matrix.Translation((0, 1.10, 0)) @ base('K_sarcophagus')
    take('Ankh-Khonsu_Bottom_LD_Material #25_0', where, 'Case', None, 30000)
    lid = take('Ankh-Khonsu_Top_LD_Material #26_0', where, 'Lid')
    slice_y(lid, -.42, .92)
    bm = bmesh.new()
    bm.from_mesh(lid.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if -.42 < f.calc_center_median().y < .92], context='FACES')
    bm.to_mesh(lid.data)
    bm.free()
    apply_modifier(lid, 'SOLIDIFY', thickness=.035, offset=-1)
    edge = coords(lid)
    for y in (-.42, .92):                                                     # gold hoops hide the cut
        ring = edge[np.abs(edge[:, 1] - y) < .012]
        half = float(np.abs(ring[:, 0]).max()) - .01
        low, top = float(ring[:, 2].min()), float(ring[:, 2].max())
        tube([(half * -math.cos(a), y, low + (top - low) * math.sin(a) ** .8) for a in (math.pi * k / 32 for k in range(33))], .030, 'Hoop', gold(), 14)
    for s in (1, -1):
        case = [(s * .56, -.45, .66), (s * .56, 0, .64), (s * .54, .5, .64), (s * .48, .95, .66)]
        tube(curve(case, 10), .030, 'Rail', gold(), 12)
        tube([(s * .30, 1.12, .60), (s * .34, 1.36, 1.32)], .026, 'Strut', gold())
        petal((s * .60, -.62, .42), Vector((s * .06, 1.05, .04)), Vector((0, 0, .15)), Vector((s * .05, 0, 0)), paint(), 'Fin', .7, 16, 8)
        tube([(s * .60, -.62, .42), (s * .66, .43, .46)], .022, 'Trim', gold(), 10)
    wing = Matrix.Translation((0, 1.40, 1.42)) @ Matrix.Rotation(math.radians(-22), 4, 'X') @ Matrix.Scale(1.02, 4) @ Matrix.Translation((.11, 0, .02)) @ base('K_scarab')
    take(children('K_scarab'), wing, 'Scarab', None, 16000)
    wheels(bronze(), 6, paint(), front=.32, rear=.40, track=.88)


def coffin():
    start('reaper', paint())
    n = 'low_rope_coffin2_0'
    b = [base('K_coffins') @ source[n].matrix_world @ Vector(c) for c in source[n].bound_box]
    lo, hi = (Vector([f(q[k] for q in b) for k in range(3)]) for f in (min, max))
    size, mid = hi - lo, (lo + hi) / 2
    lay = Matrix.Translation((0, 0, .50)) @ Matrix.Diagonal((1.28 / size.x, 2.95 / size.z, .56 / size.y, 1)) @ Matrix.Rotation(-math.pi / 2, 4, 'X') @ Matrix.Translation(-mid) @ base('K_coffins')
    box = take(n, lay, 'Coffin')
    lift(box, 1.5)
    slice_y(box, -.42, .98)
    inside = lambda p: -.42 < p.y < .98 and abs(p.x) < .45 and p.z > .60
    bm = bmesh.new()
    bm.from_mesh(box.data)
    for x in (-.45, .45):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, 0, 0), plane_no=(1, 0, 0))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if inside(f.calc_center_median())], context='FACES')
    bm.to_mesh(box.data)
    bm.free()
    apply_modifier(box, 'SOLIDIFY', thickness=.03, offset=-1)
    tube(rounded(.46, -.43, .99, .775), .034, 'Trim', paint(), 14, True)
    tube(rounded(.42, -.39, .95, .745), .045, 'Lining', paint(), 14, True)
    blade = 'Scythe__0'
    for s in (1, -1):                                                         # crossed scythes make the rear wing
        at = Matrix.Translation((s * .10, 1.18 + .05 * s, 1.08)) @ Matrix.Rotation(math.radians(s * 222), 4, 'Y') @ Matrix.Diagonal((.86, .86 * s, .86, 1)) @ Matrix.Rotation(math.pi / 2 * (1 - s) + 0, 4, 'Z')
        take(blade, at @ Matrix.Translation((-.10, 0, -.42)) @ base('K_scythe'), 'Scythe', None, 9000)
        lantern((s * .24, -1.26, .775))
        tube(curve([(s * .40, .95, .45), (s * .62, 1.10, .48), (s * .66, 1.40, .55), (s * .66, 1.62, .66)], 10), lambda t: .046 + .010 * (t > .92), 'Pipe', iron(), 16)
        chain([(s * .30, -1.40, .72), (s * .56, -.86, .64), (s * .66, -.2, .68), (s * .66, .5, .68)], .034, iron())
    wheels(iron(), 12, paint(), front=.31, rear=.39)


def rounded(w, y0, y1, z, r=.10):
    """Rounded rectangle in a flat plane."""
    out = []
    for cx, cy, a0 in ((w - r, y1 - r, 0), (r - w, y1 - r, 90), (r - w, y0 + r, 180), (w - r, y0 + r, 270)):
        out += [(cx + r * math.cos(math.radians(a0 + 15 * k)), cy + r * math.sin(math.radians(a0 + 15 * k)), z) for k in range(7)]
    return out


def lantern(at):
    move = Matrix.Translation(at)
    lathe([(0, 0), (.075, 0), (.08, .02), (.06, .035), (.06, .04)], 'Lamp', iron(), move, 24)
    lathe([(.052, .04), (.062, .10), (.052, .17)], 'Flame', material('Amber', (1, .72, .30), 0, .12), move, 24)
    lathe([(.075, .17), (.08, .185), (.05, .22), (.018, .24), (.022, .26), (0, .27)], 'Lamp', iron(), move, 24)
    for a in (math.tau * k / 6 for k in range(6)):
        tube([(at[0] + math.cos(a) * .066, at[1] + math.sin(a) * .066, at[2] + z) for z in (.03, .10, .18)], .006, 'Bar', iron(), 8)


for build in (boat, chariot, hotrod, sarcophagus, coffin):
    build()
    parts = kart.children_recursive
    print('KART', kart.name, len(parts), sum(triangles(o) for o in parts))
ours = {o for o in scene.objects if o.name.startswith('KART_')}
ours |= {c for o in ours for c in o.children_recursive}
bpy.data.libraries.write(RAW + 'kart_spirits.blend', ours, compress=True)
if '--shots' in sys.argv:
    out = sys.argv[-1]
    for k in ('jesus', 'hanoman', 'baphomet', 'anubis', 'reaper'):
        preview(scene.objects[f'KART_{k}'].children_recursive, f'{out}/{k}', (('a', (3.4, -4.6, 2.5), (0, 0, .6), 50), ('b', (-3.4, 4.4, 2.8), (0, 0, .6), 50)), (760, 600))
