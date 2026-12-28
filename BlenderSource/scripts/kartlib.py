"""Shared steps for process_kart.py and process_driver.py: loading, joining, LODs, textures, FBX export and previews."""
import bpy, json, math, os
import numpy as np
from mathutils import Matrix, Vector

ROOT = '/Users/syabanf/Documents/works/3d-cart'
RAW = f'{ROOT}/BlenderSource/raw/'
CARS = f'{ROOT}/ThunderRally/Assets/Art/Cars/'


def append(file):
    """Links every object of a raw .blend into the scene."""
    with bpy.data.libraries.load(RAW + file) as (src, dst):
        dst.objects = src.objects
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
    return dst.objects


def select(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def coords(o):
    v = np.empty(len(o.data.vertices) * 3, 'f')
    o.data.vertices.foreach_get('co', v)
    return v.reshape(-1, 3)


def set_coords(o, v):
    o.data.vertices.foreach_set('co', v.astype('f').ravel())
    o.data.update()


def flatten(objs, offset):
    """World-space copies with modifiers applied."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        me.transform(Matrix.Translation(-offset) @ o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        c = bpy.data.objects.new(o.name, me)
        bpy.context.scene.collection.objects.link(c)
        out.append(c)
    return out


def join(objs, name):
    select(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    return o


def triangles(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def apply_modifier(o, kind, **props):
    select([o])
    mod = o.modifiers.new('m', kind)
    for k, v in props.items():
        setattr(mod, k, v)
    bpy.ops.object.modifier_apply(modifier='m')


def reduce(o, target):
    n = triangles(o)
    if n > target:
        apply_modifier(o, 'DECIMATE', ratio=target / n, use_collapse_triangulate=True)


def lods(o, hi, lo):
    """Keeps o at up to hi triangles and adds a copy at up to lo."""
    base = o.name
    reduce(o, hi)
    low = o.copy()
    low.data = o.data.copy()
    bpy.context.scene.collection.objects.link(low)
    reduce(low, lo)
    for x, tag in ((o, '_LOD0'), (low, '_LOD1')):
        select([x])
        bpy.ops.object.shade_smooth()
        x.name = x.data.name = base + tag
    return [o, low]


def pixels(img):
    px = np.empty(img.size[0] * img.size[1] * 4, 'f')
    img.pixels.foreach_get(px)
    return px.reshape(-1, 4)


def save_png(px, w, h, path, data):
    img = bpy.data.images.new('tmp', w, h, alpha=True)
    img.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    img.pixels.foreach_set(px.astype('f').ravel())
    img.filepath_raw, img.file_format = path, 'PNG'
    img.save()


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def write_maps(name, out, base, metallic, roughness, normal, size):
    packed = np.repeat(metallic[:, None], 4, 1)
    packed[:, 3] = 1 - roughness
    base[:, 3] = normal[:, 3] = 1
    for kind, px in (('baseColor', base), ('metallicRoughness', packed), ('normal', normal)):
        save_png(px, *size, f'{out}/{name}_{kind}.png', kind != 'baseColor')


def bake(o, out, name, atlas, size=2048):
    """One UV layout and one texture set for the whole object, with ambient occlusion in the colour. atlas: 'project' unwraps afresh, 'keep' repacks, 'ready' leaves the UVs alone."""
    me, scene = o.data, bpy.context.scene
    if not me.uv_layers:
        me.uv_layers.new(name='Flat')
    me.uv_layers.new(name='Atlas')
    me.uv_layers.active = me.uv_layers['Atlas']
    select([o])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    if atlas == 'project':
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.002)
    if atlas != 'ready':
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=False, margin=.002)
    bpy.ops.object.mode_set(mode='OBJECT')
    for other in scene.objects:                # the source parts still lie in the same place and would shade it
        other.hide_render = other != o
    scene.render.engine = 'CYCLES'
    scene.render.bake.margin = 6
    result = {}
    for kind in ('baseColor', 'metallic', 'roughness', 'normal', 'ao'):
        img = bpy.data.images.new(kind, size, size, float_buffer=kind != 'baseColor')
        if kind != 'baseColor':
            img.colorspace_settings.name = 'Non-Color'
        for m in me.materials:
            nt, b = m.node_tree, bsdf(m)
            t = nt.nodes.get('BakeTarget') or nt.nodes.new('ShaderNodeTexImage')
            t.name, t.image, nt.nodes.active = 'BakeTarget', img, t
            surf = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
            if kind in ('normal', 'ao'):
                nt.links.new(b.outputs[0], surf.inputs[0])
                continue
            e = nt.nodes.get('BakeEmit') or nt.nodes.new('ShaderNodeEmission')
            e.name = 'BakeEmit'
            src = b.inputs[{'baseColor': 'Base Color', 'metallic': 'Metallic', 'roughness': 'Roughness'}[kind]]
            for l in list(e.inputs[0].links):
                nt.links.remove(l)
            if src.links:
                nt.links.new(src.links[0].from_socket, e.inputs[0])
            else:
                v = src.default_value
                e.inputs[0].default_value = v if kind == 'baseColor' else (v, v, v, 1)
            nt.links.new(e.outputs[0], surf.inputs[0])
        select([o])
        scene.cycles.samples = 24 if kind == 'ao' else 1
        bpy.ops.object.bake(type={'normal': 'NORMAL', 'ao': 'AO'}.get(kind, 'EMIT'))
        result[kind] = pixels(img)
    base = result['baseColor']
    base[:, :3] *= (.35 + .65 * result['ao'][:, :1])
    write_maps(name, out, base, result['metallic'][:, 0], result['roughness'][:, 0], result['normal'], (size, size))
    for l in [l for l in me.uv_layers if l.name != 'Atlas']:
        me.uv_layers.remove(l)


def textured(name, path):
    """A material that shows one base colour file, for previews and FBX material names."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tex = m.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(path)
    m.node_tree.links.new(tex.outputs[0], bsdf(m).inputs['Base Color'])
    return m


def export(objs, path, **extra):
    select(objs)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, mesh_smooth_type='OFF', use_tspace=False,
                             path_mode='STRIP', add_leaf_bones=False, bake_anim=False, **extra)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bend(v, weight, pivot, axis, angle):
    """Rotates points about an axis, each by its own share of the angle."""
    p, k, a = v - pivot, np.array(axis, 'f'), (weight * angle)[:, None]
    return pivot + p * np.cos(a) + np.cross(k, p) * np.sin(a) + k * (p @ k)[:, None] * (1 - np.cos(a))


def preview(show, path, views, size=(620, 520)):
    """views: (tag, camera position, look-at point, lens)."""
    scene = bpy.context.scene
    for o in scene.objects:
        o.hide_render = o not in show
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising = 10, True
    world = scene.world = bpy.data.worlds.new('w')
    world.use_nodes = True
    next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (.55, .6, .7, 1)
    sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN'))
    sun.data.energy, sun.rotation_euler = 2.5, (.7, .3, .6)
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    scene.collection.objects.link(sun)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = size
    for tag, pos, at, lens in views:
        cam.location, cam.data.lens = pos, lens
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = f'{path}_{tag}.png'
        bpy.ops.render.render(write_still=True)
