"""Turn one raw Sketchfab car into game-ready FBX: body + four separate wheels, two LODs, PBR maps, material JSON.
Run: Blender -b --factory-startup -P process_car.py -- <car>"""
import bpy, bmesh, json, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

car = sys.argv[-1]
ROOT = '/Users/syabanf/Documents/works/3d-cart'
OUT = f'{ROOT}/ThunderRally/Assets/Art/Cars/{car}'
os.makedirs(OUT, exist_ok=True)

# Fused cars list wheel centres as (y, z above ground, radius) for front and rear; the others name their wheel objects.
CFG = {
    'stock12': dict(cut=[(-1.392, .368, .368), (1.271, .365, .368)], cut_x=.56, body=(60000, 14000), wheel=(5000, 1200)),
    'apex':    dict(cut=[(-1.219, .352, .354), (1.455, .352, .356)], cut_x=.62, body=(60000, 14000), wheel=(6000, 1400)),
    'gtx':     dict(wheels=('Rim speedline',), body=(75000, 15000), wheel=(7000, 1400)),
    'redline': dict(wheels=('wheel_',), body=(65000, 14000), wheel=(4500, 1100)),
    'stockg2': dict(wheels=('Rim_F', 'Tire_F'), body=(60000, 14000), wheel=(6000, 1200)),
}[car]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
with bpy.data.libraries.load(f'{ROOT}/BlenderSource/raw/{car}.blend') as (src, dst):
    dst.objects = src.objects
for o in dst.objects:
    scene.collection.objects.link(o)
bpy.context.view_layer.update()


def select(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def join(objs, name):
    select(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    return o


def coords(o):
    v = np.empty(len(o.data.vertices) * 3, 'f')
    o.data.vertices.foreach_get('co', v)
    return v.reshape(-1, 3)


def tris(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def split_faces(o, mask, name):
    """Move the masked faces of o into a new object."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    other = o.copy()
    other.data = o.data.copy()
    scene.collection.objects.link(other)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if mask[f.index]], context='FACES')
    bm.to_mesh(o.data)
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(other.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not mask[f.index]], context='FACES')
    bm.to_mesh(other.data)
    bm.free()
    other.name = other.data.name = name
    return other


def face_centers(o):
    c = np.empty(len(o.data.polygons) * 3, 'f')
    o.data.polygons.foreach_get('center', c)
    return c.reshape(-1, 3)


# Collapse near-identical source materials so each car costs a handful of draw calls.
MERGE = {
    'gtx': {'Black_Iron': ('Procedural_stainless_steel',),
            'Metal_Black_001': ('Car_rubber_wheel_001', 'Car_rubber_Glanzwheel_002', 'Material_009', 'Brushed__Dark_Metal', 'Cromium_001',
                                'Carbon_Fiber_Procedural', 'Red_Rubber_mulch_mats'),
            'Logo1_001': ('Weis', 'Messing_001', 'Logo_rim_center_001', 'Dark_Steel'),
            'Glass': ('Glass_002',), 'Old_Metal': ('Rubber_Tile_CircularDesign',)},
    'stockg2': {'BlackPlastic': ('BlackRubber', 'Tire', 'Interior'), 'Aluminium': ('ChassisMain_Alumin', 'SuspensionMetal', 'Chrome', 'EngineMetal')},
}.get(car, {})
clean = lambda n: ''.join(ch if ch.isalnum() else '_' for ch in n)
by_name = {clean(m.name): m for m in bpy.data.materials}
swap = {by_name[s]: by_name[k] for k, v in MERGE.items() for s in v if s in by_name}

meshes = [o for o in dst.objects if o.type == 'MESH' and len(o.data.polygons)]
for o in meshes:
    mw = o.matrix_world.copy()
    o.parent = None
    if o.data.users > 1:
        o.data = o.data.copy()
    o.data.transform(mw)
    if mw.determinant() < 0:
        o.data.flip_normals()
    o.matrix_world = Matrix.Identity(4)
    o.modifiers.clear()
    for slot in o.material_slots:
        slot.material = swap.get(slot.material, slot.material)
for o in [o for o in dst.objects if o not in meshes]:
    bpy.data.objects.remove(o)

if 'cut' in CFG:
    body = join(meshes, 'Body')
    ground = coords(body)[:, 2].min()
    c = face_centers(body)
    mask = np.zeros(len(c), bool)
    for y, z, r in CFG['cut']:
        mask |= (np.abs(c[:, 0]) > CFG['cut_x']) & ((c[:, 1] - y) ** 2 + (c[:, 2] - ground - z) ** 2 < r * r)
    wheels = split_faces(body, mask, 'Wheels')
else:
    w = [o for o in meshes if o.name.startswith(CFG['wheels'])]
    body = join([o for o in meshes if o not in w], 'Body')
    wheels = join(w, 'Wheels')

# Split the wheels into corners. Front of every car faces -Y in Blender, which becomes +Z in Unity.
wc = coords(wheels)
mid = Vector((float((wc[:, 0].min() + wc[:, 0].max()) / 2), float((wc[:, 1].min() + wc[:, 1].max()) / 2), float(wc[:, 2].min())))
corner = {}
for name, sx, sy in (('FL', 1, -1), ('FR', -1, -1), ('RL', 1, 1), ('RR', -1, 1)):
    c = face_centers(wheels)
    m = ((c[:, 0] - mid.x) * sx > 0) & ((c[:, 1] - mid.y) * sy > 0)
    corner[name] = split_faces(wheels, m, f'Wheel_{name}')
bpy.data.objects.remove(wheels)

if car == 'gtx':  # The source model has its front wheels steered; the rears are the same wheel, so copy those.
    for side in 'LR':
        old, src_w = corner[f'F{side}'], corner[f'R{side}']
        a, b = coords(old), coords(src_w)
        shift = Vector([0, *(float(x) for x in ((a.min(0) + a.max(0)) / 2 - (b.min(0) + b.max(0)) / 2)[1:])])
        new = src_w.data.copy()
        new.transform(Matrix.Translation(shift))
        old.data = new

info = dict(name=car, wheels={}, materials=[])
for name, o in corner.items():
    v = coords(o)
    lo, hi = v.min(0), v.max(0)
    if 'cut' in CFG:
        y, z, r = CFG['cut'][0 if name[0] == 'F' else 1]
        ctr = Vector((float(lo[0] + hi[0]) / 2, y, float(ground) + z))
    else:
        r = float(hi[2] - lo[2]) / 2
        ctr = Vector([float(a) for a in (lo + hi) / 2])
    info['wheels'][name] = dict(center=ctr, radius=r, width=float(hi[0] - lo[0]))

axle_mid = sum((w['center'].y for w in info['wheels'].values())) / 4
ground = min(w['center'].z - w['radius'] for w in info['wheels'].values())
origin = Vector((mid.x, axle_mid, ground))
body.data.transform(Matrix.Translation(-origin))
for name, o in corner.items():
    w = info['wheels'][name]
    o.data.transform(Matrix.Translation(-w['center']))
    w['center'] = list(w['center'] - origin)
    o.location = w['center']


def decal(center, size, u_dir, v_dir, normal, rect):
    """Grid projected onto the body, textured with a rect of the livery atlas."""
    nx, ny = 28, 14
    c, u, v, n = Vector(center), Vector(u_dir), Vector(v_dir), Vector(normal)
    verts, uvs, faces = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            a, b = i / nx - .5, j / ny - .5
            hit, p, nrm, _ = body.ray_cast(c + u * a * size[0] + v * b * size[1] + n * 2, -n)
            verts.append(p + n * .006 if hit and nrm.dot(n) > .25 else None)
            uvs.append((rect[0] + (a + .5) * rect[2], rect[1] + (b + .5) * rect[3]))
    keep = {k: i for i, k in enumerate(k for k, p in enumerate(verts) if p is not None)}
    for j in range(ny):
        for i in range(nx):
            q = [j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i]
            pts = [verts[k] for k in q]
            if None in pts or max(p.dot(n) for p in pts) - min(p.dot(n) for p in pts) > .09:
                continue
            faces.append(q)
    me = bpy.data.meshes.new('Decal')
    me.from_pydata([p for p in verts if p is not None], [], [[keep[k] for k in f] for f in faces])
    layer = me.uv_layers.new(name=body.data.uv_layers[0].name if body.data.uv_layers else 'UVMap')
    for f, src_f in zip(me.polygons, faces):
        for li, k in zip(f.loop_indices, src_f):
            layer.data[li].uv = uvs[k]
    me.materials.append(decal_mat)
    o = bpy.data.objects.new('Decal', me)
    scene.collection.objects.link(o)
    return o


def reduce(o, target):
    n = tris(o)
    if n > target:
        select([o])
        mod = o.modifiers.new('dec', 'DECIMATE')
        mod.ratio = target / n
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier='dec')
    select([o])
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(45))
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


export = []
for o, budget in [(body, CFG['body'])] + [(c, CFG['wheel']) for c in corner.values()]:
    base = o.name
    if 'cut' in CFG:  # AI-style meshes arrive split at every UV seam; weld so decimation does not open cracks.
        select([o])
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.mesh.remove_doubles(threshold=1e-5)
        bpy.ops.object.mode_set(mode='OBJECT')
    reduce(o, budget[0])
    low = o.copy()
    low.data = o.data.copy()
    scene.collection.objects.link(low)
    reduce(low, budget[1])
    if car == 'stockg2' and o is body:
        decal_mat = bpy.data.materials.new('Livery')
        decal_mat.use_nodes = True
        num, sponsor = (0, 0, .5, 1), (.5, .5, .5, .5)
        X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
        for tgt in (o, low):
            bpy.context.view_layer.update()
            d = [decal((0, .12, .60), (1.0, .62), Y, Z, X, num), decal((0, .12, .60), (1.0, .62), -Y, Z, -X, num),
                 decal((0, .30, 0), (1.05, .72), -X, -Y, Z, num), decal((0, -1.52, 0), (1.05, .5), X, Y, Z, sponsor),
                 decal((0, 1.75, .72), (.95, .28), Y, Z, X, sponsor), decal((0, 1.75, .72), (.95, .28), -Y, Z, -X, sponsor),
                 decal((0, 0, .62), (1.0, .26), -X, Z, Y, sponsor)]
            join([tgt] + d, tgt.name)
    o.name = o.data.name = base + '_LOD0'
    low.name = low.data.name = base + '_LOD1'
    export += [o, low]

# Materials: glTF packs roughness in G and metal in B; URP wants metal in R and smoothness in A.
used = {s.material for o in export for s in o.material_slots if s.material}


def save_png(px, w, h, path, colorspace):
    img = bpy.data.images.new('tmp', w, h, alpha=True)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(px.astype('f').ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


for m in used:
    old = m.name
    m.name = f'{car}_{clean(old)}'
    bsdf = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    val = lambda k: bsdf.inputs[k].default_value
    e = dict(name=m.name, source=old, color=list(val('Base Color')), metallic=val('Metallic'), roughness=val('Roughness'),
             alpha=val('Alpha'), transmission=val('Transmission Weight'), emission=list(val('Emission Color'))[:3],
             emissionStrength=val('Emission Strength'), coat=val('Coat Weight'), maps={})
    for n in m.node_tree.nodes:
        if n.type != 'TEX_IMAGE' or not n.image:
            continue
        kind = next((k for k in ('baseColor', 'metallicRoughness', 'normal', 'emissive') if k in n.image.name), None)
        if not kind:
            continue
        w, h = n.image.size
        px = np.empty(w * h * 4, 'f')
        n.image.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        file = f'{m.name}_{kind}.png'
        if kind == 'metallicRoughness':
            px = np.stack([px[:, 2], px[:, 2], px[:, 2], 1 - px[:, 1]], 1)
        elif kind in ('normal', 'emissive'):
            if kind == 'emissive' and px[:, :3].max() < .02:
                continue
            px[:, 3] = 1
        save_png(px, w, h, f'{OUT}/{file}', 'Non-Color' if kind in ('metallicRoughness', 'normal') else 'sRGB')
        e['maps'][kind] = file
    info['materials'].append(e)

v = coords(export[0])
info['min'], info['max'] = v.min(0).tolist(), v.max(0).tolist()
for w in info['wheels'].values():
    w['center'] = list(w['center'])
json.dump(info, open(f'{OUT}/{car}.json', 'w'), indent=1)

select(export)
bpy.ops.export_scene.fbx(filepath=f'{OUT}/{car}.fbx', use_selection=True, object_types={'MESH'}, bake_space_transform=True,
                         mesh_smooth_type='OFF', use_tspace=False, path_mode='STRIP', add_leaf_bones=False, bake_anim=False)
bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/BlenderSource/{car}_game.blend', compress=True)

# Preview: front three-quarter and rear three-quarter of the finished model.
scene.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else scene.render.engine
world = bpy.data.worlds.new('w'); scene.world = world
world.use_nodes = True
next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.55, .6, .7, 1)
sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sun.data.energy = 3; sun.rotation_euler = (.7, .3, .6)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); cam.data.lens = 50
scene.collection.objects.link(sun); scene.collection.objects.link(cam); scene.camera = cam
scene.render.resolution_x, scene.render.resolution_y = 800, 450
for o in export:
    o.hide_render = o.name.endswith('LOD1')
for tag, p in (('front', Vector((4.6, -6, 2.2))), ('rear', Vector((-4.6, 6, 2.2)))):
    cam.location = p
    cam.rotation_euler = (Vector((0, 0, .5)) - p).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = f'/private/tmp/claude-501/s/276685958384/scratchpad/shots/{car}_{tag}.png'
    bpy.ops.render.render(write_still=True)
print('DONE', car, [(o.name, tris(o)) for o in export], json.dumps(info['wheels']))
