"""One racer's kart: cuts loose wheels and the steering wheel, writes FBX, PBR maps and JSON (seat, grips, exhausts).
Run: Blender -b --factory-startup -P process_kart.py -- <racer id> <preview prefix>"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from kartlib import *

RED = (.62, .02, .02)                          # CarPaint recolours red areas
# turn: degrees about Z that make the kart face -Y. scale: source units to metres. seat, exhausts: source units after the turn.
# move: shift of the steering wheel in metres, on a longer shaft, so the driver's hands reach it. steer_scale: its size.
# look: material name to (colour, metallic, roughness) for sources without textures.
KARTS = {
    'panda': dict(file='karts.blend', root='KART', turn=0, scale=(1.42,) * 3, seat=(0, .27, .40), move=(0, .26, .11), steer=('Steering_Wheel',), borrow=dict(at=(0, -.30, .69), tilt=-18, scale=2.7),
                  wheels=('root.2_', 'root.3_', 'root.4_', 'root.5_'), exhausts=((.22, 1.1, .35), (-.22, 1.1, .35))),
    'rabbit': dict(file='kart_rabbit.blend', turn=90, scale=(4.2, 4.2, 4.2), seat=(0, .055, -.085), steer=('Cylinder.016', 'Cylinder.015', 'Cube.019', 'Cube.020', 'Cube.021'),
                   wheels=('Cylinder.001', 'Cylinder.002', 'Cylinder.003', 'Cylinder.005'), exhausts=((.12, .24, -.02),),
                   look={'Material.001': (RED, 0, .3), 'Material.003': (RED, 0, .3), 'Material.017': ((.02, .02, .022), 0, .85), 'Material.018': ((.6, .6, .63), 1, .3),
                         'Material.015': ((.42, .43, .46), 1, .35), 'Material.008': ((.5, .5, .52), 1, .42), 'Material.006': ((.55, .55, .57), 1, .35), 'Material.011': ((.5, .5, .5), 1, .3),
                         'Material.025': ((.6, .6, .62), 1, .3), 'Material.007': ((.025, .025, .027), 0, .7), 'Material.002': ((.03, .03, .033), 0, .55), 'Material.019': ((.5, .5, .42), 0, .45)}),
    'bull': dict(file='kart_bull.blend', turn=90, scale=(1.95, 1.75, 1.75), seat=(0, .10, .0), steer_scale=1.35, exhausts=((.12, .98, -.13), (-.12, .98, -.13)),
                 wheels=(), steer=(), cut=dict(front=(-.691, -.184, .213), rear=(.604, -.184, .219), inner=.355, steer=((-.11, -.162, .155), .108))),
    'hippo': dict(file='kart_raccoon.blend', root='KART_raccoon', turn=0, scale=(1.9, 1.65, 1.65), seat=(0, .30, .42), move=(0, 0, .14), steer_scale=1.15, steer=('Volant',), wheels=('Pneu', 'Centre', 'Barre'),
                    exhausts=((.27, .55, .24), (-.27, .55, .24))),
    'croc': dict(file='kart_croc.blend', turn=0, scale=(1.62,) * 3, seat=(0, .12, .40), move=(0, .12, .05), steer_scale=1.2, steer=('pTorus3', 'pCylinder25'),
                 wheels=tuple(f'polySurface{n}_' for n in (1, 11, 16, 21, 3, 13, 18, 19, 5, 12, 17, 20)), exhausts=((.24, .99, .76), (-.24, .99, .76)),
                 look={**{f'blinn{n}': (RED, 0, .3) for n in (20, 21)}, 'lambert12': (RED, 0, .5), 'lambert13': ((.02, .2, .19), 0, .5),
                       **{f'blinn{n}': ((.02, .2, .19), 0, .35) for n in (22, 23, 30)}, **{f'blinn{n}': ((.95, .62, .16), 1, .25) for n in (9, 19, 26, 27, 31, 32)},
                       'lambert10': ((1, .85, .5), 0, .15), 'lambert2': ((.02, .02, .022), 0, .85), **{f'blinn{n}': ((.2, .2, .22), 1, .4) for n in (28, 29, 33, 11, 12, 15)},
                       'lambert8': ((.13, .13, .15), 1, .35), 'lambert16': ((.5, .5, .53), 1, .35), 'lambert1': ((.6, .6, .63), 1, .3), 'lambert20': ((.04, .04, .045), 0, .4),
                       'lambert21': ((.04, .04, .045), 0, .4)}),
    # From make_karts.py, already in metres. They share the donor's seat and column, and have their own bodies.
    **{k: dict(file='kart_spirits.blend', root='KART_' + k, turn=0, scale=(1,) * 3, seat=(0, .32, .41), steer=('Steer',), wheels=('Wheel',), look={}, exhausts=e, move=(0, .04, .06), steer_scale=1.1)
       for k, e in (('jesus', ((-.30, 1.62, .34), (.30, 1.62, .34))), ('hanoman', ((-.25, 1.5, .5), (.25, 1.5, .5))), ('baphomet', ((-.78, .78, 1.16), (.78, .78, 1.16), (-.78, 1.12, 1.16), (.78, 1.12, 1.16))),
                    ('anubis', ((-.26, 1.62, .42), (.26, 1.62, .42))), ('reaper', ((-.66, 1.66, .68), (.66, 1.66, .68))))},
}
STEER, FIRST_WHEEL = 1, 2
WHEELS = ('FL', 'FR', 'RL', 'RR')


def surface(m, color, metallic, roughness):
    b = bsdf(m)
    for l in [l for s in ('Base Color', 'Metallic', 'Roughness') for l in b.inputs[s].links]:
        m.node_tree.links.remove(l)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Metallic'].default_value, b.inputs['Roughness'].default_value = metallic, roughness


def copy_maps(o, out, name):
    """The buggy already has a single glTF texture set: metal in blue, roughness in green."""
    find = lambda s: next(n.image for n in o.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and s in n.image.name)
    base, mr, normal = (find(s) for s in ('baseColor', 'metallicRoughness', 'normal'))
    for img in (base, mr, normal):
        img.scale(2048, 2048)
    m = pixels(mr)
    write_maps(name, out, pixels(base), m[:, 2], m[:, 1], pixels(normal), (2048, 2048))


def round_wheel(at, tilt, scale):
    """The rabbit kart's steering wheel, for the kart that came with a yoke."""
    src = KARTS['rabbit']
    parts = flatten([o for o in append(src['file']) if o.type == 'MESH' and o.name.startswith(src['steer'])], Vector())
    for m in {m for p in parts for m in p.data.materials}:
        if m.name in src['look']:
            surface(m, *src['look'][m.name])
    v = np.concatenate([coords(p) for p in parts])
    mid = Matrix.Translation(-Vector(((v.min(0) + v.max(0)) / 2).tolist()))
    for i, p in enumerate(parts):
        p.data.transform(Matrix.Translation(at) @ Matrix.Rotation(math.radians(tilt), 4, 'X') @ Matrix.Rotation(math.radians(src['turn']), 4, 'Z') @ Matrix.Scale(scale, 4) @ mid)
        p.name = f'Steering_Wheel_{i}'
    return parts


def add_column(o, normal, length):
    """A shaft from the wheel to the dash, coloured like the wheel."""
    uv = tuple(o.data.uv_layers.active.data[0].uv)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=.02, depth=length, location=-normal * (length / 2), rotation=normal.to_track_quat('Z', 'Y').to_euler())
    shaft = bpy.context.object
    bpy.ops.object.transform_apply()
    shaft.data.uv_layers.active.name = o.data.uv_layers.active.name
    shaft.data.uv_layers.active.data.foreach_set('uv', np.tile(np.array(uv, 'f'), len(shaft.data.loops)))
    shaft.data.materials.append(o.data.materials[0])
    join([o, shaft], o.name)


def tag_parts(parts):
    for p in parts:
        tag = STEER if p.name.startswith(cfg['steer'] or ('#',)) else FIRST_WHEEL if p.name.startswith(cfg['wheels'] or ('#',)) else 0
        p.data.attributes.new('part', 'INT', 'FACE').data.foreach_set('value', np.full(len(p.data.polygons), tag, 'i'))


def tag_cut(o, cut):
    """Finds wheels and steering wheel by position in a scan that is one lump. Source units, front at -X."""
    n = len(o.data.polygons)
    c = np.empty(n * 3, 'f')
    o.data.polygons.foreach_get('center', c)
    c = c.reshape(-1, 3)
    tag = np.zeros(n, 'i')
    for x, z, r in (cut['front'], cut['rear']):
        tag[(np.hypot(c[:, 0] - x, c[:, 2] - z) < r) & (np.abs(c[:, 1]) > cut['inner'])] = FIRST_WHEEL
    p, r = cut['steer']
    d = c - np.array(p)
    tag[(np.linalg.norm(d, axis=1) < r) & (c[:, 2] > .05)] = STEER
    o.data.attributes.new('part', 'INT', 'FACE').data.foreach_set('value', tag)


what, shot = sys.argv[-2:]
cfg = KARTS[what]
name = f'kart_{what}'
out = CARS + name
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
objs = append(cfg['file'])
root = next(o for o in objs if o.name == cfg.get('root', 'KART_' + what))
parts = flatten([o for o in root.children_recursive if o.type == 'MESH' and o.data.polygons], root.location if 'root' in cfg else Vector())
if 'borrow' in cfg:
    parts = [p for p in parts if not p.name.startswith(cfg['steer'])] + round_wheel(**cfg['borrow'])
for m in {m for p in parts for m in p.data.materials if m}:
    if m.name in cfg.get('look', {}):
        surface(m, *cfg['look'][m.name])
if 'cut' in cfg:
    whole = join(parts, 'Kart')
    select([whole])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=1e-5)
    bpy.ops.mesh.delete_loose()
    bpy.ops.object.mode_set(mode='OBJECT')
    reduce(whole, 90000)
    tag_cut(whole, cfg['cut'])
else:
    tag_parts(parts)
    whole = join(parts, 'Kart')

frame = Matrix.Diagonal((*cfg['scale'], 1)) @ Matrix.Rotation(math.radians(cfg['turn']), 4, 'Z')
whole.data.transform(frame)
if 'cut' in cfg:
    copy_maps(whole, out, name)
else:
    bake(whole, out, name, 'project' if 'look' in cfg else 'keep')
whole.data.materials.clear()
whole.data.materials.append(textured(name, f'{out}/{name}_baseColor.png'))
whole.data.polygons.foreach_set('material_index', np.zeros(len(whole.data.polygons), 'i'))

# Wheels by quadrant, then the kart moves so the wheels stand on the ground around the origin.
n = len(whole.data.polygons)
tag, c = np.empty(n, 'i'), np.empty(n * 3, 'f')
whole.data.attributes['part'].data.foreach_get('value', tag)
whole.data.polygons.foreach_get('center', c)
c = c.reshape(-1, 3)
wheel = tag == FIRST_WHEEL
mid = (c[wheel, 1].min() + c[wheel, 1].max()) / 2
tag[wheel] = FIRST_WHEEL + (c[wheel, 0] < 0) + 2 * (c[wheel, 1] > mid)
whole.data.attributes['part'].data.foreach_set('value', tag)
corners = np.concatenate([[v for i in p.vertices for v in whole.data.vertices[i].co[2:]] for p in whole.data.polygons if tag[p.index] >= FIRST_WHEEL])
shift = Vector((0, .15 - mid, -float(corners.min())))
whole.data.transform(Matrix.Translation(shift))
place = lambda p: list(Matrix.Translation(shift) @ Matrix.Diagonal((*cfg['scale'], 1)) @ Vector(p))

info = dict(name=name, wheels={}, seat=place(cfg['seat']), exhausts=[dict(at=place(p)) for p in cfg['exhausts']],
            materials=[dict(name=name, maps={k: f'{name}_{k}.png' for k in ('baseColor', 'metallicRoughness', 'normal')})])
done = []
for i, part in enumerate(('Body', 'Steering') + tuple('Wheel_' + w for w in WHEELS)):
    o = whole.copy()
    o.data = whole.data.copy()
    bpy.context.scene.collection.objects.link(o)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    layer = bm.faces.layers.int['part']
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[layer] != i], context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(o.data)
    bm.free()
    o.data.attributes.remove(o.data.attributes['part'])
    o.name = part
    v = coords(o)
    lo, hi = v.min(0), v.max(0)
    if i == 0:
        info['min'], info['max'] = lo.tolist(), hi.tolist()
    else:
        center = (lo + hi) / 2
        if i == STEER:
            if 'cut' in cfg:
                center[0] = float(np.median(v[:, 0]))
            normal = np.linalg.svd(v[::max(1, len(v) // 4000)] - v.mean(0), full_matrices=False)[2][2]
            normal *= np.sign(normal[1])
            normal = np.array((0, *(normal[1:] / np.linalg.norm(normal[1:]))))
            move, size = np.array(cfg.get('move', (0, 0, 0))), cfg.get('steer_scale', 1)
            info['steer'] = dict(center=[0, *(center + move)[1:].tolist()], normal=normal.tolist(), radius=float(hi[0] - lo[0]) / 2 * size)
        else:
            info['wheels'][part[-2:]] = dict(center=center.tolist(), radius=float(hi[2] - lo[2]) / 2)
        o.data.transform(Matrix.Translation(-Vector(center.tolist())))
        if i == STEER:
            o.data.transform(Matrix.Scale(size, 4))
            if 'move' in cfg:
                add_column(o, Vector(normal), float(np.linalg.norm(move)) + .12)
        o.location = info['steer']['center'] if i == STEER else center.tolist()
    done += lods(o, *((46000, 9000) if i == 0 else (3000, 700) if i == STEER else (4200, 900)))
bpy.data.objects.remove(whole)

json.dump(info, open(f'{out}/{name}.json', 'w'), indent=1)
export(done, f'{out}/{name}.fbx', object_types={'MESH'}, bake_space_transform=True)
preview([o for o in done if o.name.endswith('LOD0')], shot, (('a', (3.6, -5, 2.6), (0, 0, .5), 50), ('b', (-3.4, 4.4, 3.2), (0, 0, .5), 50)))
print('DONE', what, [(o.name, triangles(o)) for o in done], json.dumps({k: info[k] for k in ('wheels', 'seat', 'steer', 'min', 'max')}))
