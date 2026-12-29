"""Tools that turn imported models into game props: cleaned up, scaled, merged and given detail levels.
A script named make_<set>.py reads BlenderSource/raw/<set>.blend and ends with export(), which writes Track/<Set>/<set>.fbx.
Front of each prop faces -Y (Unity +Z).
Material slots are named after their texture, with _cut (alpha clipped), _soft (blended) or _glow (bright parts shine) at the end."""
import bpy, bmesh, math, os, re, sys
import numpy as np
from mathutils import Matrix, Vector, noise

ROOT = '/Users/syabanf/Documents/works/3d-cart'
SET = re.findall(r'make_(\w+)\.py', ' '.join(sys.argv))[-1]
OUT = f'{ROOT}/ThunderRally/Assets/Art/Track/{SET.title()}'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=f'{ROOT}/BlenderSource/raw/{SET}.blend')
scene = bpy.context.scene
rng = np.random.default_rng(5)
sources = {c.name: [o for o in c.objects if o.type == 'MESH'] for c in scene.collection.children}
textures, exports = {}, []


# Textures ----------------------------------------------------------------------------------------------------------

def pixels(img, size):
    c = img.copy()
    w, h = c.size
    k = min(1, size / max(w, h))
    if k < 1:
        c.scale(max(1, int(w * k)), max(1, int(h * k)))
    a = np.empty(c.size[0] * c.size[1] * 4, 'f')
    c.pixels.foreach_get(a)
    w, h = c.size
    bpy.data.images.remove(c)
    return a.reshape(h, w, 4)


def write(name, a, data=False):
    h, w = a.shape[:2]
    alpha = bool(a[..., 3].min() < .99)
    img = bpy.data.images.new(name, w, h, alpha=alpha)
    img.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    img.pixels.foreach_set(a.astype('f').ravel())
    ext, fmt = ('png', 'PNG') if alpha or data else ('jpg', 'JPEG')
    img.filepath_raw, img.file_format = f'{OUT}/{name}.{ext}', fmt
    img.save(quality=92)
    bpy.data.images.remove(img)


def images(m):
    """Base colour and normal images wired into a material."""
    if not m or not m.use_nodes:
        return None, None
    found = [n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
    base = next((i for i in found if re.search('basecolor|diff', i.name, re.I)), None)
    return base, next((i for i in found if re.search('(?<!coat_)normal|_nor_', i.name, re.I)), None)


def name_pictures():
    """Several downloads in the Beyond set call their picture "Material.001", so each gets the name of its collection."""
    for name, objs in sources.items():
        for m in {m for o in objs for m in o.data.materials if m and m.use_nodes}:
            for n in m.node_tree.nodes:
                if n.type == 'TEX_IMAGE' and n.image and not n.image.name.startswith(name.title() + '_'):
                    n.image.name = f'{name.title()}_{n.image.name}'


def relief(a):
    """Normal map worked out from the light and dark of a colour texture, for models that came without one."""
    g = a[..., :3] @ np.array([.3, .59, .11], 'f')
    dx, dy = np.roll(g, -1, 1) - np.roll(g, 1, 1), np.roll(g, -1, 0) - np.roll(g, 1, 0)
    n = np.dstack((-dx * 1.6, -dy * 1.6, np.ones_like(g)))
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return np.dstack((n * .5 + .5, np.ones_like(g)))


def factor(p, socket):
    """Number that a model multiplies its roughness or metal map by."""
    link = p and p.inputs[socket].links
    n = link and link[0].from_node
    return next(i.default_value for i in n.inputs if not i.is_linked) if n and n.type == 'MATH' and n.operation == 'MULTIPLY' else 1


def surface(m, a, size):
    """Metal in RGB and smoothness in A, as URP wants them. A model without a roughness map gets its own value, varied by the colour."""
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    found = [n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
    both = next((i for i in found if 'metallicRoughness' in i.name), None)
    rough = both or next((i for i in found if '_rough' in i.name), None)
    metal = both or next((i for i in found if '_metal' in i.name), None)
    value = p.inputs['Roughness'].default_value if p else .8
    if rough:
        smooth = 1 - factor(p, 'Roughness') * pixels(rough, size)[..., 1]
        value = 1 - smooth.mean()
    if not rough or smooth.std() < .01:              # one flat value: let the colour vary it
        g = pixels_of(a, size)[..., :3] @ np.array([.3, .59, .11], 'f')
        smooth = np.clip(1 - np.clip(value, .45, .9) + (g - g.mean()) * .35, .04, .8)
    shine = factor(p, 'Metallic') * pixels(metal, size)[..., 2] if metal else np.zeros_like(smooth)
    if metal and shine.std() < .01 and not re.search('metal|chrome|glass|window|steel', m.name + metal.name.replace('metallicRoughness', ''), re.I):
        shine = np.zeros_like(smooth)                # downloads often mark brick, wood and stone as solid metal
    if shine.shape != smooth.shape:
        shine = np.full_like(smooth, shine.mean())
    return np.dstack((shine, shine, shine, smooth))


def pixels_of(a, size):
    step = max(1, math.ceil(max(a.shape[:2]) / size))
    return a[::step, ::step]


def bright(g):
    return np.clip((g[..., :3] @ np.array([.3, .59, .11]) - .42) / .25, 0, 1)


def slot_name(base, flag):
    stem = re.sub(r'_(baseColor|diffuse|diff)|\.(png|jpe?g)|-min', '', base.name)
    return re.sub(r'[^A-Za-z0-9]+', '', stem.title()) + (f'_{flag}' if flag else '')


SHINE = {}                                           # material name: finds the lit parts of a texture; the default is by brightness


def slot(m, size, flag, plain):
    """Exports a material's textures once and returns its slot name."""
    base, normal = images(m)
    if flag == 'bulb':
        return 'LampGlass'
    if not base:
        return plain if isinstance(plain, str) else next(s for rx, s in plain.items() if re.search(rx, m.name))
    name = slot_name(base, flag)
    if name not in textures:
        a = pixels(base, size)
        mask = next((n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and '_alpha' in n.image.name), None)
        if mask:
            a[..., 3] = pixels(mask, size)[..., 0]
        if flag not in ('cut', 'soft'):
            a[..., 3] = 1
        textures[name] = a.shape[:2]
        write(name + '_baseColor', a)
        if flag not in ('cut', 'soft'):
            write(name + '_normal', pixels(normal, size) if normal else relief(a), True)
            write(name + '_metallicRoughness', surface(m, a, size // 2), True)
        if flag == 'glow':
            own = next((n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and 'emissive' in n.image.name), None)
            g = pixels(own or base, size // 2)
            if not own:
                g[..., :3] *= SHINE.get(m.name, bright)(g)[..., None]
            g[..., 3] = 1
            write(name + '_emission', g)
    return name


# Meshes ------------------------------------------------------------------------------------------------------------

def reduce(o, target):
    n = tris(o.data)
    if target and n > target:
        bpy.context.view_layer.objects.active = o
        o.modifiers.new('d', 'DECIMATE').ratio = target / n
        bpy.ops.object.modifier_apply(modifier='d')


def gather(objs, M=Matrix(), keep=1.0, size=1024, flags=(), plain='Concrete', wood=None):
    """Merges objects into one bmesh. flags: [(regex on material name, flag)]. wood: triangle limit for each opaque part."""
    out, slots = bmesh.new(), []
    layer = out.loops.layers.uv.new('UVMap')
    for o in objs:
        kinds = [next((f for rx, f in flags if re.search(rx, m.name)), '') for m in o.data.materials]
        flag = kinds[0]
        me = o.data.copy()
        me.transform(M @ o.matrix_world)
        if (M @ o.matrix_world).determinant() < 0:
            me.flip_normals()
        uv = next((l.name for l in me.uv_layers if l.active_render), None)
        for l in [l.name for l in me.uv_layers if l.name != uv]:
            me.uv_layers.remove(me.uv_layers[l])
        if uv:
            me.uv_layers[0].name = 'UVMap'
        for k in [a.name for a in me.color_attributes]:
            me.color_attributes.remove(me.color_attributes[k])
        t = bmesh.new()
        if wood and flag != 'cut':
            q = bpy.data.objects.new('wood', me)
            scene.collection.objects.link(q)
            reduce(q, wood)
            me = q.data
            bpy.data.objects.remove(q)
        t.from_mesh(me)
        if flag == 'cut' and keep < 1:
            thin(t, keep)
        elif flag != 'cut':
            bmesh.ops.remove_doubles(t, verts=t.verts, dist=.0004)
        names = [slot(m, size, k, plain) for m, k in zip(o.data.materials, kinds)]
        for n in names:
            if n not in slots:
                slots.append(n)
        for f in t.faces:
            f.material_index = slots.index(names[min(f.material_index, len(names) - 1)])
            f.smooth = True
        t.to_mesh(me)
        t.free()
        out.from_mesh(me)
        bpy.data.meshes.remove(me)
    return out, slots


def attach(b, slots, part, more):
    """Adds a second bmesh and its slots to the first."""
    for f in part.faces:
        f.material_index += len(slots)
    me = bpy.data.meshes.new('part')
    part.to_mesh(me)
    part.free()
    b.from_mesh(me)
    bpy.data.meshes.remove(me)
    slots += more


def islands_of(b):
    """Vertex lists of the loose parts."""
    seen, islands = set(), []
    for v in b.verts:
        if v in seen:
            continue
        stack, isle = [v], []
        seen.add(v)
        while stack:
            q = stack.pop()
            isle.append(q)
            for e in q.link_edges:
                w = e.other_vert(q)
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        islands.append(isle)
    return islands


def thin(b, keep):
    """Keeps a random share of the leaf cards and enlarges them, so the crown stays as full."""
    drop = []
    grow = min(2.2, (1 / keep) ** .5)
    for isle in islands_of(b):
        if rng.random() > keep:
            drop += isle
            continue
        c = sum((v.co for v in isle), Vector()) / len(isle)
        for v in isle:
            v.co = c + (v.co - c) * grow
    bmesh.ops.delete(b, geom=drop, context='VERTS')


def flatten(b):
    bmesh.ops.dissolve_limit(b, angle_limit=math.radians(3), verts=b.verts[:], edges=b.edges[:], delimit={'MATERIAL', 'UV'})


def largest(b, target):
    """Joins flat faces, then drops the smallest loose parts until the triangle count fits. Suits models made of many small boxes."""
    def span(isle):
        co = np.array([v.co[:] for v in isle])
        return np.ptp(co, axis=0).max()
    flatten(b)
    left, drop = target, []
    for i, isle in enumerate(sorted(islands_of(b), key=span, reverse=True)):
        cost = sum(len(f.verts) - 2 for f in {f for v in isle for f in v.link_faces})
        if i and cost > left:
            drop += isle
        else:
            left -= cost
    bmesh.ops.delete(b, geom=drop, context='VERTS')


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def emit(name, b, slots, target=None):
    """Bmesh to object, reduced to the target triangle count, with creases kept sharp."""
    if name in bpy.data.objects:                     # a source object may already use the name
        bpy.data.objects[name].name += '_source'
    me = bpy.data.meshes.new(name)
    b.to_mesh(me)
    for s in slots:
        me.materials.append(bpy.data.materials.get('::' + s) or bpy.data.materials.new('::' + s))
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    n = tris(me)
    reduce(o, target)
    o.data.set_sharp_from_angle(angle=math.radians(42))
    leaves = {i for i, s in enumerate(slots) if s.endswith('_cut')}
    if leaves:
        round_normals(o.data, leaves)
    exports.append(o)
    print('PROP', name, n, '->', tris(o.data), [round(x, 1) for x in o.dimensions], slots)
    return o


def round_normals(me, leaves):
    """Points leaf normals away from the middle of the crown, so it is shaded as one soft volume."""
    faces = [p for p in me.polygons if p.material_index in leaves]
    co = np.array([me.vertices[v].co[:] for p in faces for v in p.vertices])
    middle = (co.min(0) + co.max(0)) / 2 - [0, 0, np.ptp(co[:, 2]) * .3]
    normals = [l.normal.copy() for l in me.corner_normals] if hasattr(me.corner_normals[0], 'normal') else [n.vector.copy() for n in me.corner_normals]
    for p in faces:
        for l in p.loop_indices:
            normals[l] = (me.vertices[me.loops[l].vertex_index].co - Vector(middle)).normalized()
    me.normals_split_custom_set([n[:] for n in normals])


def bounds(b):
    co = np.array([v.co[:] for v in b.verts])
    return co.min(0), co.max(0)


def settle(b, height=None, width=None, turn=0.0, sink=0.0, base=None):
    """Turns, scales, centres on x and y, and stands the prop on z = 0."""
    bmesh.ops.transform(b, matrix=Matrix.Rotation(math.radians(turn), 4, 'Z'), verts=b.verts)
    lo, hi = bounds(b)
    k = height / (hi[2] - lo[2]) if height else width / (hi[0] - lo[0]) if width else 1
    if base:                                         # centre on the trunk instead of the crown
        co = np.array([v.co[:] for v in b.verts])
        low = co[co[:, 2] < lo[2] + base * (hi[2] - lo[2])]
        c = low.mean(0)
    else:
        c = (lo + hi) / 2
    bmesh.ops.transform(b, matrix=Matrix.Scale(k, 4) @ Matrix.Translation((-c[0], -c[1], -lo[2] - sink / k)), verts=b.verts)


def hero(name, objs, target, low=None, **kw):
    """One building, vehicle or similar, plus a far version."""
    fit = {k: kw.pop(k) for k in ('height', 'width', 'turn', 'sink') if k in kw}
    extra, boxy = kw.pop('extra', None), kw.pop('boxy', False)
    b, slots = gather(objs, **kw)
    settle(b, **fit)
    if extra:
        extra(b, slots)
    emit(name, b, slots, target)
    if boxy:
        largest(b, low)
        emit(name + '_LOD1', b, slots)
    else:
        emit(name + '_LOD1', b, slots, low or max(400, target // 6))
    b.free()


def box(b, slots, lo, hi, material):
    if material not in slots:
        slots.append(material)
    layer = b.loops.layers.uv['UVMap']
    r = bmesh.ops.create_cube(b, size=1)
    for v in r['verts']:
        v.co = Vector([lo[i] if v.co[i] < 0 else hi[i] for i in range(3)])
    for f in {f for v in r['verts'] for f in v.link_faces}:
        f.normal_update()
        f.material_index, f.smooth = slots.index(material), True
        n = [abs(x) for x in f.normal]
        i, j = [(1, 2), (0, 2), (0, 1)][n.index(max(n))]
        for l in f.loops:
            l[layer].uv = (l.vert.co[i] * .25, l.vert.co[j] * .25)


# Plants ------------------------------------------------------------------------------------------------------------

def photograph(o, eye, turn, side, px):
    """Flat-lit orthographic picture of one object as an RGBA array. turn: camera rotation."""
    for q in bpy.data.objects:
        q.hide_render = q is not o
    if not bpy.data.worlds.get('flat'):
        w = bpy.data.worlds.new('flat')
        w.use_nodes = True
        next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND').inputs[0].default_value = (1, 1, 1, 1)
        scene.world = w
        for e in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
            try:
                scene.render.engine = e
                break
            except TypeError:
                pass
        scene.render.film_transparent = True
        scene.view_settings.view_transform = 'Standard'
        scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGBA'
        scene.eevee.taa_render_samples = 16
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        scene.collection.objects.link(cam)
        scene.camera, cam.data.type, cam.data.clip_end = cam, 'ORTHO', 500
    scene.camera.hide_render = False
    scene.render.resolution_x = scene.render.resolution_y = px
    scene.camera.data.ortho_scale = side
    scene.camera.location, scene.camera.rotation_euler = eye, turn
    scene.render.filepath = f'{bpy.app.tempdir}card.png'
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(scene.render.filepath, check_existing=False)
    a = pixels(img, px)
    bpy.data.images.remove(img)
    return a


def write_cards(name, shots):
    """Joins pictures side by side and saves them as one cut-out texture."""
    a = np.concatenate(shots, 1)
    solid = a[..., 3] > .5                            # spread colour under the cut edge, so mips do not turn dark
    a[~solid, :3] = a[solid, :3].mean(0)
    a[..., 3] = np.clip(a[..., 3] * 1.4, 0, 1)
    write(f'{name}_baseColor', a)


def billboard(name, o, px=512):
    """Photographs a plant from two sides and returns crossed cards for the far distance."""
    lo, hi = np.array(o.bound_box).min(0), np.array(o.bound_box).max(0)
    half = max(abs(lo[0]), hi[0], abs(lo[1]), hi[1])
    side = max(2 * half, hi[2])
    for m in o.data.materials:                       # the slot materials are empty, so show the exported textures
        paint(m)
    write_cards(f'{name}Card_cut', [photograph(o, (math.sin(a) * 200, -math.cos(a) * 200, side / 2), (math.pi / 2, 0, a), side, px) for a in (0, math.pi / 2)])
    b = bmesh.new()
    layer = b.loops.layers.uv.new('UVMap')
    s = side / 2
    for k, (x, y) in enumerate(((1, 0), (0, 1))):
        f = b.faces.new([b.verts.new((x * u * s, y * u * s, v * side)) for u, v in ((-1, 0), (1, 0), (1, 1), (-1, 1))])
        for l, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            l[layer].uv = ((k + u) / 2, v)
    emit(f'{name}_LOD2', b, [f'{name}Card_cut'])
    b.free()


def paint(m):
    name = m.name[2:]
    m.use_nodes = True
    if any(n.type == 'TEX_IMAGE' for n in m.node_tree.nodes):
        return
    path = next((p for e in ('png', 'jpg') if os.path.exists(p := f'{OUT}/{name}_baseColor.{e}')), None)
    if not path:
        return
    t, p = m.node_tree.nodes.new('ShaderNodeTexImage'), next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    t.image = bpy.data.images.load(path)
    m.node_tree.links.new(t.outputs[0], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 1
    if name.endswith('_cut'):
        m.node_tree.links.new(t.outputs[1], p.inputs['Alpha'])


def plant(name, objs, near, far, flags, card=True, **kw):
    """near and far: (triangle limit or None, share of leaf cards kept, limit for each trunk part)."""
    fit = {k: kw.pop(k) for k in ('height', 'turn', 'sink', 'base') if k in kw}
    for lod, (count, keep, wood) in enumerate((near, far)):
        b, slots = gather(objs, keep=keep, wood=wood, flags=flags, **kw)
        settle(b, **fit)
        o = emit(f'{name}_LOD{lod}', b, slots, count)
        b.free()
        if lod == 0:
            first = o
    if card:
        billboard(name, first)


# Buildings ----------------------------------------------------------------------------------------------------------

def light_windows(b, slots, share=.27):
    """Lights a random part of the panes, more on some floors than on others."""
    first = len(slots)
    slots += ['GlassDark', 'WindowWarm', 'WindowCool']
    bmesh.ops.join_triangles(b, faces=b.faces[:], angle_face_threshold=.1, angle_shape_threshold=3.2)
    floors, rooms = {}, {}
    for f in b.faces:
        c = f.calc_center_median()
        floor = round(c.z / 3.6)
        busy = floors.setdefault(floor, share * rng.uniform(.2, 1.8))
        room = (floor, round(c.x / 4), round(c.y / 4))
        if room not in rooms:
            rooms[room] = first + (0 if rng.random() > busy else 1 if rng.random() < .72 else 2)
        f.material_index = rooms[room]


def building(name, objs, walls, panes, height, budgets, core=0.0, boxy=False, lit=True, **kw):
    """Walls thinned to each triangle budget (the second is the far version), panes kept whole, and an optional dark core so
    the building is never see-through. boxy: made of many small boxes."""
    def pick(rx):
        return [o for o in objs if re.search(rx, f'{o.data.materials[0].name} {o.name}')]
    for suffix, budget in zip(('', '_LOD1'), budgets):
        b, slots = gather(pick(walls), **kw)
        if boxy:
            largest(b, budget)
        else:
            flatten(b)
            b = decimated(b, budget)
            sheets = [f for f in b.faces if re.search('Brick|Block|Roof', slots[f.material_index])]
            back = bmesh.ops.duplicate(b, geom=sheets)          # some walls and roofs are single sheets that face inwards
            bmesh.ops.reverse_faces(b, faces=[g for g in back['geom'] if isinstance(g, bmesh.types.BMFace)])
        if panes:
            part, more = gather(pick(panes), **kw)
            if lit:
                light_windows(part, more)
            attach(b, slots, part, more)
        settle(b, height=height)
        if core:
            lo, hi = bounds(b)
            box(b, slots, (lo[0] * core, lo[1] * core, height * .12), (hi[0] * core, hi[1] * core, height * .93), 'GlassDark')
        emit(name + suffix, b, slots)
        b.free()


def decimated(b, target):
    me = bpy.data.meshes.new('thin')
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new('thin', me)
    scene.collection.objects.link(o)
    reduce(o, target)
    b = bmesh.new()
    b.from_mesh(o.data)
    bpy.data.objects.remove(o)
    return b


# Export -------------------------------------------------------------------------------------------------------------

def export():
    for o in list(bpy.data.objects):
        if o not in exports:
            bpy.data.objects.remove(o)
    used = {m for o in exports for m in o.data.materials}
    for m in list(bpy.data.materials):
        if m not in used:
            bpy.data.materials.remove(m)
    for m in used:
        m.name = m.name[2:]
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.fbx(filepath=f'{OUT}/{SET}.fbx', use_selection=True, object_types={'MESH'}, bake_space_transform=True, mesh_smooth_type='OFF', path_mode='STRIP', bake_anim=False)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/BlenderSource/{SET}.blend', compress=True)
    print('DONE', SET, len(exports), sum(tris(o.data) for o in exports), sorted({m.name for m in used}))
